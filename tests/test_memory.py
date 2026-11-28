import json

from langgraph.store.memory import InMemoryStore

from src.tools.state_tools import get_user_facts, save_user_fact

TOOLS = [save_user_fact, get_user_facts]


def facts(run_tools, store, user_id):
    result = run_tools(TOOLS, [("get_user_facts", {})], store=store, context={"user_id": user_id})
    return json.loads(result["messages"][-1].content)


def test_parallel_saves_all_kept(run_tools):
    store = InMemoryStore()
    run_tools(
        TOOLS,
        [("save_user_fact", {"key": f"fact_{i}", "value": str(i)}) for i in range(5)],
        store=store,
        context={"user_id": "alice"},
    )
    assert facts(run_tools, store, "alice") == {f"fact_{i}": str(i) for i in range(5)}


def test_facts_are_per_user(run_tools):
    store = InMemoryStore()
    run_tools(TOOLS, [("save_user_fact", {"key": "diet", "value": "vegan"})], store=store, context={"user_id": "alice"})
    run_tools(TOOLS, [("save_user_fact", {"key": "diet", "value": "none"})], store=store, context={"user_id": "bob"})
    assert facts(run_tools, store, "alice") == {"diet": "vegan"}
    assert facts(run_tools, store, "bob") == {"diet": "none"}
    assert facts(run_tools, store, "carol") == {}


def test_missing_user_id_uses_default_user(run_tools):
    store = InMemoryStore()
    run_tools(TOOLS, [("save_user_fact", {"key": "k", "value": "v"})], store=store)
    assert store.get(("users", "default_user"), "k").value == {"value": "v"}


def test_legacy_profile_item_skipped(run_tools):
    store = InMemoryStore()
    store.put(("users", "alice"), "profile", {"name": "Alice", "home": "YXE"})
    store.put(("users", "alice"), "home_city", {"value": "Saskatoon"})
    assert facts(run_tools, store, "alice") == {"home_city": "Saskatoon"}


def test_no_store_returns_message(run_tools):
    result = run_tools(TOOLS, [("save_user_fact", {"key": "k", "value": "v"})])
    assert "unavailable" in result["messages"][-1].content
