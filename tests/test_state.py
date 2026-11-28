from src.state import merge_dicts
from src.tools.state_tools import (
    update_active_trip,
    update_current_weather,
    update_travel_preferences,
    update_user_profile,
)


def test_merge_dicts_nested():
    old = {"origin": {"city": "Saskatoon", "country": "CA"}, "kg": 1}
    new = {"origin": {"city": "Regina"}, "destination": {"city": "Toronto"}}
    assert merge_dicts(old, new) == {
        "origin": {"city": "Regina", "country": "CA"},
        "destination": {"city": "Toronto"},
        "kg": 1,
    }
    assert old["origin"]["city"] == "Saskatoon"  # input not mutated


def test_merge_dicts_none_inputs():
    assert merge_dicts(None, None) == {}
    assert merge_dicts(None, {"a": 1}) == {"a": 1}
    assert merge_dicts({"a": 1}, None) == {"a": 1}


def test_parallel_preference_updates_combine(run_tools):
    result = run_tools(
        [update_travel_preferences],
        [
            ("update_travel_preferences", {"currency": "CAD"}),
            ("update_travel_preferences", {"prioritize_eco": True, "max_budget": 500}),
        ],
        state={"preferences": {"home_airport": "YXE"}},
    )
    assert result["preferences"] == {
        "home_airport": "YXE",
        "currency": "CAD",
        "prioritize_eco": True,
        "max_budget": 500,
    }


def test_parallel_updates_to_different_fields(run_tools):
    result = run_tools(
        [update_active_trip, update_current_weather, update_user_profile],
        [
            ("update_active_trip", {"origin_city": "Saskatoon", "destination_city": "Toronto"}),
            ("update_active_trip", {"origin_country": "CA"}),
            ("update_current_weather", {"temperature": -12.5, "is_outdoor_friendly": False}),
            ("update_user_profile", {"username": "Ann", "language": None}),
        ],
    )
    assert result["active_trip"] == {
        "origin": {"city": "Saskatoon", "country": "CA"},
        "destination": {"city": "Toronto"},
    }
    assert result["weather_context"] == {"temperature": -12.5, "is_outdoor_friendly": False}
    assert result["user_name"] == "Ann"
    assert "language" not in result
    assert len(result["messages"]) == 5  # the AI message plus one reply per tool call


def test_empty_update_keeps_saved_state(run_tools):
    result = run_tools(
        [update_travel_preferences],
        [("update_travel_preferences", {})],
        state={"preferences": {"currency": "CAD"}},
    )
    assert result["preferences"] == {"currency": "CAD"}
    assert "No travel preferences" in result["messages"][-1].content
