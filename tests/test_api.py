import json

import pytest
from fastapi.testclient import TestClient
from langchain.agents import create_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, AIMessageChunk
from langchain_core.outputs import ChatGenerationChunk
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore

import main
from src.state import AgentContext, AgentState
from src.tools.state_tools import save_user_fact, update_user_profile


class FakeModel(FakeMessagesListChatModel):
    """Replays scripted replies; streams each one as a single chunk, tool calls included."""

    def bind_tools(self, tools, **kwargs):
        return self

    def _stream(self, messages, stop=None, run_manager=None, **kwargs):
        msg = self._generate(messages).generations[0].message
        chunk = ChatGenerationChunk(message=AIMessageChunk(content=msg.content, tool_calls=msg.tool_calls))
        if run_manager:
            run_manager.on_llm_new_token(msg.content, chunk=chunk)
        yield chunk


class BrokenModel(FakeModel):
    def _generate(self, *args, **kwargs):
        raise RuntimeError("secret internal detail")


def use_model(monkeypatch, model):
    agent = create_agent(
        model=model,
        tools=[update_user_profile, save_user_fact],
        state_schema=AgentState,
        context_schema=AgentContext,
        checkpointer=InMemorySaver(),
        store=InMemoryStore(),
    )
    monkeypatch.setattr(main, "agent", agent)
    return agent


def tool_call(name, args, call_id="c1"):
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": call_id}])


def sse_events(response):
    return [json.loads(line.removeprefix("data: ")) for line in response.text.splitlines() if line.startswith("data: ")]


@pytest.fixture
def client():
    return TestClient(main.app)


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_sync_new_thread_and_memory(client, monkeypatch):
    agent = use_model(monkeypatch, FakeModel(responses=[AIMessage("first"), AIMessage("second")]))
    r1 = client.post("/api/chat/sync", json={"message": "hi"})
    assert r1.status_code == 200 and r1.json()["response"] == "first"
    thread_id = r1.json()["thread_id"]
    assert thread_id

    r2 = client.post("/api/chat/sync", json={"message": "again", "thread_id": thread_id})
    assert r2.json() == {"response": "second", "thread_id": thread_id}
    messages = agent.get_state({"configurable": {"thread_id": thread_id}}).values["messages"]
    assert [m.content for m in messages] == ["hi", "first", "again", "second"]


def test_sync_uses_user_id_for_facts(client, monkeypatch):
    agent = use_model(monkeypatch, FakeModel(responses=[
        tool_call("save_user_fact", {"key": "diet", "value": "vegan"}), AIMessage("saved"),
    ]))
    client.post("/api/chat/sync", json={"message": "I'm vegan", "user_id": "alice"})
    assert agent.store.get(("users", "alice"), "diet").value == {"value": "vegan"}
    assert agent.store.get(("users", "default_user"), "diet") is None


def test_sync_error_is_generic(client, monkeypatch):
    use_model(monkeypatch, BrokenModel(responses=[AIMessage("unused")]))
    r = client.post("/api/chat/sync", json={"message": "hi"})
    assert r.status_code == 500
    assert r.json() == {"detail": "Something went wrong. Please try again."}


@pytest.mark.parametrize("body", [{"message": ""}, {"message": "hi", "user_id": "x" * 65}, {}])
def test_sync_rejects_bad_input(client, body):
    assert client.post("/api/chat/sync", json=body).status_code == 422


def test_stream_event_order_and_run_ids(client, monkeypatch):
    use_model(monkeypatch, FakeModel(responses=[
        tool_call("update_user_profile", {"username": "Ann", "language": None}), AIMessage("Hello Ann"),
    ]))
    events = sse_events(client.post("/api/chat/stream", json={"message": "I'm Ann", "thread_id": "t1"}))
    types = [e["type"] for e in events]
    assert types == ["meta", "tool_start", "tool_end", "stream", "done"]
    assert events[0]["thread_id"] == events[-1]["thread_id"] == "t1"
    start, end = events[1], events[2]
    assert start["tool"] == end["tool"] == "update_user_profile"
    assert start["run_id"] and start["run_id"] == end["run_id"]
    assert events[3]["content"] == "Hello Ann"
    # The tool returns a Command; only its message may reach the client
    assert end["output"] == "Successfully updated user profile: user_name"


def test_stream_error_is_generic(client, monkeypatch):
    use_model(monkeypatch, BrokenModel(responses=[AIMessage("unused")]))
    events = sse_events(client.post("/api/chat/stream", json={"message": "hi"}))
    assert [e["type"] for e in events] == ["meta", "error"]
    assert "secret" not in json.dumps(events)


@pytest.mark.parametrize("origin, allowed", [
    ("http://localhost:5173", True),
    ("http://127.0.0.1:5173", True),
    ("http://evil.example", False),
])
def test_cors(client, origin, allowed):
    r = client.options("/api/chat/sync", headers={"Origin": origin, "Access-Control-Request-Method": "POST"})
    assert (r.headers.get("access-control-allow-origin") == origin) is allowed
    assert "access-control-allow-credentials" not in r.headers


def test_thread_state_returns_trip_context_and_facts(client, monkeypatch):
    use_model(monkeypatch, FakeModel(responses=[
        tool_call("save_user_fact", {"key": "diet", "value": "vegan"}), AIMessage("saved"),
    ]))
    thread_id = client.post("/api/chat/sync", json={"message": "I'm vegan", "user_id": "alice"}).json()["thread_id"]

    body = client.get(f"/api/threads/{thread_id}/state", params={"user_id": "alice"}).json()
    assert body["facts"] == {"diet": "vegan"}
    assert body["active_trip"] is None

    assert client.get("/api/threads/unknown/state").json()["facts"] == {}


def test_compare_routes_returns_lines_and_points(client, http):
    city = {"status": "OK", "results": [{"geometry": {"location": {"lat": 52.0, "lng": -106.0}}}]}
    other = {"status": "OK", "results": [{"geometry": {"location": {"lat": 50.0, "lng": -106.0}}}]}
    http("get", city, other)
    drive = {"routes": [{"distanceMeters": 240_000, "duration": "9000s", "polyline": {"encodedPolyline": "abc"}}]}
    http("post", drive, {}, {})

    body = client.get("/api/routes/compare", params={"origin": "A", "destination": "B"}).json()
    assert body["origin_point"] == {"lat": 52.0, "lng": -106.0}
    assert {o["mode"]: o["polyline"] for o in body["options"]} == {"driving": "abc", "flight": None}


def test_compare_routes_errors(client, http):
    http("get", {"status": "ZERO_RESULTS", "results": []})
    r = client.get("/api/routes/compare", params={"origin": "Nowhere", "destination": "B"})
    assert r.status_code == 404 and "Nowhere" in r.json()["detail"]
    assert client.get("/api/routes/compare", params={"origin": "", "destination": "B"}).status_code == 422
