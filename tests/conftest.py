import os

import pytest
import requests
from langchain_core.messages import AIMessage
from langgraph.graph import START, StateGraph
from langgraph.prebuilt import ToolNode

# Set before any src module runs load_dotenv(), which never overrides existing vars:
# no traces are sent and the real keys in .env are never used
os.environ.update(
    LANGSMITH_TRACING="false",
    LANGCHAIN_TRACING_V2="false",
    GOOGLE_API_KEY="test-google-key",
    GOOGLE_MAPS_SERVER_KEY="test-maps-key",
    DUFFEL_API_KEY="test-duffel-key",
    TAVILY_API_KEY="test-tavily-key",
)


class FakeResponse:
    def __init__(self, payload, status=200):
        self.payload, self.status_code = payload, status

    def json(self):
        return self.payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} error")


@pytest.fixture(autouse=True)
def isolate(monkeypatch):
    """Empty the geocode cache and make any unmocked HTTP call fail the test."""
    from src.tools import location_tools  # imported late so the env above is set first

    location_tools._geocode_cache.clear()

    def no_network(*args, **kwargs):
        raise AssertionError(f"unexpected HTTP call: {args[:1]}")

    monkeypatch.setattr(requests, "get", no_network)
    monkeypatch.setattr(requests, "post", no_network)


@pytest.fixture
def http(monkeypatch):
    """http("get", payload, ...) makes requests.get return each payload in turn; returns the recorded calls."""

    def install(method, *payloads):
        calls, queue = [], list(payloads)

        def fake(*args, **kwargs):
            calls.append((args, kwargs))
            payload = queue.pop(0) if len(queue) > 1 else queue[0]
            if isinstance(payload, Exception):
                raise payload
            return payload if isinstance(payload, FakeResponse) else FakeResponse(payload)

        monkeypatch.setattr(requests, method, fake)
        return calls

    return install


@pytest.fixture
def run_tools():
    """Run tool calls through a real ToolNode graph, the way the agent runs them in parallel."""

    def run(tools, tool_calls, state=None, store=None, context=None):
        from src.state import AgentContext, AgentState

        graph = StateGraph(AgentState, context_schema=AgentContext)
        graph.add_node("tools", ToolNode(tools))
        graph.add_edge(START, "tools")
        app = graph.compile(store=store)
        calls = [{"name": n, "args": a, "id": f"call_{i}"} for i, (n, a) in enumerate(tool_calls)]
        return app.invoke(
            {**(state or {}), "messages": [AIMessage("", tool_calls=calls)]},
            context=context or {},
        )

    return run
