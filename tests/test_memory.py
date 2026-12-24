import asyncio

from langgraph.store.memory import InMemoryStore

from src.tools.state_tools import forget_user_fact, load_facts, save_user_fact

TOOLS = [save_user_fact, forget_user_fact]


def facts(store, user_id):
    return asyncio.run(load_facts(store, user_id))


def test_parallel_saves_all_kept(run_tools):
    store = InMemoryStore()
    run_tools(
        TOOLS,
        [("save_user_fact", {"key": f"fact_{i}", "value": str(i)}) for i in range(5)],
        store=store,
        context={"user_id": "alice"},
    )
    assert facts(store, "alice") == {f"fact_{i}": str(i) for i in range(5)}


def test_facts_are_per_user(run_tools):
    store = InMemoryStore()
    run_tools(TOOLS, [("save_user_fact", {"key": "diet", "value": "vegan"})], store=store, context={"user_id": "alice"})
    run_tools(TOOLS, [("save_user_fact", {"key": "diet", "value": "none"})], store=store, context={"user_id": "bob"})
    assert facts(store, "alice") == {"diet": "vegan"}
    assert facts(store, "bob") == {"diet": "none"}
    assert facts(store, "carol") == {}


def test_missing_user_id_uses_default_user(run_tools):
    store = InMemoryStore()
    run_tools(TOOLS, [("save_user_fact", {"key": "k", "value": "v"})], store=store)
    assert store.get(("users", "default_user"), "k").value == {"value": "v"}


def test_legacy_profile_item_skipped():
    store = InMemoryStore()
    store.put(("users", "alice"), "profile", {"name": "Alice", "home": "YXE"})
    store.put(("users", "alice"), "home_city", {"value": "Saskatoon"})
    assert facts(store, "alice") == {"home_city": "Saskatoon"}


def test_no_store_returns_message(run_tools):
    result = run_tools(TOOLS, [("save_user_fact", {"key": "k", "value": "v"})])
    assert "unavailable" in result["messages"][-1].content


def test_forget_only_removes_that_users_fact(run_tools):
    store = InMemoryStore()
    for user in ("alice", "bob"):
        store.put(("users", user), "diet", {"value": "vegan"})
    result = run_tools(
        TOOLS,
        [("forget_user_fact", {"key": "diet"}), ("forget_user_fact", {"key": "nope"})],
        store=store,
        context={"user_id": "alice"},
    )
    assert "No saved fact" in result["messages"][-1].content
    assert facts(store, "alice") == {}
    assert facts(store, "bob") == {"diet": "vegan"}
