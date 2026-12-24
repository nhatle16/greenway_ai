import json

import pytest
import requests

from src.tools.carbon import compare_travel_modes, emission_kg, great_circle_km
from src.tools.state_tools import update_active_trip

SASKATOON = {"status": "OK", "results": [{"geometry": {"location": {"lat": 52.0, "lng": -106.0}}}]}
REGINA = {"status": "OK", "results": [{"geometry": {"location": {"lat": 50.0, "lng": -106.0}}}]}
NEARBY = {"status": "OK", "results": [{"geometry": {"location": {"lat": 52.1, "lng": -106.0}}}]}


def route(meters, seconds, polyline=None):
    r = {"distanceMeters": meters, "duration": f"{seconds}s"}
    if polyline:
        r["polyline"] = {"encodedPolyline": polyline}
    return {"routes": [r]}


def test_great_circle_one_degree_of_latitude():
    # 2 * pi * 6371 / 360 = 111.19 km
    assert great_circle_km({"lat": 0, "lng": 0}, {"lat": 1, "lng": 0}) == pytest.approx(111.19, abs=0.01)


@pytest.mark.parametrize("mode, km, expected", [
    ("driving", 100, 16.6),     # 100 * 0.16591
    ("transit", 100, 10.2),     # 100 * 0.10151
    ("bicycling", 100, 0.0),
    ("flight", 222.4, 51.0),    # domestic band: 222.4 * 0.22928 = 50.99
    ("flight", 1000, 127.9),    # short-haul band: 1000 * 0.12786
    ("flight", 5000, 764.1),    # long-haul band: 5000 * 0.15282
])
def test_emission_kg(mode, km, expected):
    assert emission_kg(mode, km) == expected


def test_compare_builds_rows_and_saves_trip(http, run_tools):
    http("get", SASKATOON, REGINA)
    # driving, transit (no route: skipped), bicycling
    calls = http("post", route(240_000, 9000, "drive_line"), {}, route(250_000, 54000, "bike_line"))
    result = run_tools(
        [compare_travel_modes],
        [("compare_travel_modes", {"origin": "Saskatoon", "destination": "Regina"})],
        state={"active_trip": {"origin": {"city": "Old", "country": "FR"}, "total_carbon_emission_kg": 9.9}},
    )
    assert [c[1]["json"]["travelMode"] for c in calls] == ["DRIVE", "TRANSIT", "BICYCLE"]

    rows = json.loads(result["messages"][-1].content)["options"]
    # 2 degrees of latitude = 222.4 km great circle, domestic flight band
    assert rows == [
        {"mode": "bicycling", "distance_km": 250.0, "duration_minutes": 900, "co2_kg": 0.0, "saving_vs_driving_kg": 39.8},
        {"mode": "driving", "distance_km": 240.0, "duration_minutes": 150, "co2_kg": 39.8, "saving_vs_driving_kg": 0.0},
        {"mode": "flight", "distance_km": 222.4, "duration_minutes": None, "co2_kg": 51.0, "saving_vs_driving_kg": -11.2},
    ]
    trip = result["active_trip"]
    assert trip["comparison_id"] == "call_0"
    assert all("polyline" in c[1]["headers"]["X-Goog-FieldMask"] for c in calls)
    # The model gets no polylines; the saved trip keeps them, and the points, for the map
    assert trip["origin"] == {"city": "Saskatoon", "country": None, "lat": 52.0, "lng": -106.0}
    assert trip["destination"]["lat"] == 50.0
    assert [o.pop("polyline") for o in trip["options"]] == ["bike_line", "drive_line", None]
    assert trip["options"] == rows
    assert trip["total_carbon_emission_kg"] is None  # the old trip's total is cleared


def test_compare_skips_flight_for_short_trips(http):
    from src.tools.carbon import _compare_impl

    http("get", SASKATOON, NEARBY)
    http("post", route(12_000, 900), {}, {})
    result = _compare_impl("Saskatoon", "Nearby")
    assert [o["mode"] for o in result["options"]] == ["driving"]


def test_compare_without_driving_has_no_saving(http):
    from src.tools.carbon import _compare_impl

    http("get", SASKATOON, REGINA)
    http("post", {}, route(240_000, 9000), {})
    result = _compare_impl("Saskatoon", "Regina")
    assert {o["mode"] for o in result["options"]} == {"transit", "flight"}
    assert all(o["saving_vs_driving_kg"] is None for o in result["options"])


def test_compare_reports_geocode_failure(http):
    from src.tools.carbon import _compare_impl

    http("get", SASKATOON, {"status": "ZERO_RESULTS", "results": []})
    assert "Could not locate 'Atlantis'" in _compare_impl("Saskatoon", "Atlantis")["error"]


@pytest.mark.parametrize("responses", [
    [requests.ConnectionError("down")],                         # every lookup fails
    [route(240_000, 9000), requests.ConnectionError("down")],  # only some do
])
def test_compare_reports_route_lookup_failure(http, responses):
    from src.tools.carbon import _compare_impl

    http("get", SASKATOON, REGINA)
    http("post", *responses)
    result = _compare_impl("Saskatoon", "Regina")
    assert "options" not in result and "lookup failed" in result["error"]


def test_chosen_mode_takes_co2_from_comparison(run_tools):
    rows = [{"mode": "transit", "co2_kg": 24.4}, {"mode": "driving", "co2_kg": 39.8}]
    result = run_tools(
        [update_active_trip],
        [("update_active_trip", {"chosen_mode": "transit"})],
        state={"active_trip": {"options": rows}},
    )
    assert result["active_trip"]["chosen_mode"] == "transit"
    assert result["active_trip"]["total_carbon_emission_kg"] == 24.4


def test_chosen_mode_without_comparison_is_refused(run_tools):
    result = run_tools([update_active_trip], [("update_active_trip", {"chosen_mode": "flight"})])
    assert "total_carbon_emission_kg" not in (result.get("active_trip") or {})
    assert "compare_travel_modes" in result["messages"][-1].content


SAVED_TRIP = {
    "origin": {"city": "Saskatoon", "country": None, "lat": 52.0, "lng": -106.0},
    "destination": {"city": "Regina", "country": None, "lat": 50.0, "lng": -106.0},
    "options": [{"mode": "driving", "co2_kg": 39.8}], "chosen_mode": "driving", "total_carbon_emission_kg": 39.8,
}


def test_changing_a_city_drops_the_old_comparison(run_tools):
    result = run_tools(
        [update_active_trip],
        [("update_active_trip", {"destination_city": "Calgary", "chosen_mode": "driving"})],
        state={"active_trip": SAVED_TRIP},
    )
    trip = result["active_trip"]
    assert trip["origin"] == SAVED_TRIP["origin"]
    assert trip["destination"] == {"city": "Calgary"}
    assert trip["options"] is trip["chosen_mode"] is trip["total_carbon_emission_kg"] is None
    assert "compare_travel_modes" in result["messages"][-1].content


@pytest.mark.parametrize("city", ["Regina", "regina", "Regina, SK"])
def test_naming_the_same_city_keeps_the_comparison(run_tools, city):
    result = run_tools(
        [update_active_trip],
        [("update_active_trip", {"destination_city": city, "destination_country": "Canada"})],
        state={"active_trip": SAVED_TRIP},
    )
    assert result["active_trip"]["options"] == SAVED_TRIP["options"]
    assert result["active_trip"]["destination"]["lat"] == 50.0


@pytest.mark.parametrize("update_first", [True, False])
def test_parallel_update_keeps_the_new_comparison(http, run_tools, update_first):
    http("get", SASKATOON, REGINA)
    http("post", route(500_000, 18000), {}, {})
    calls = [
        ("update_active_trip", {"destination_city": "Calgary"}),
        ("compare_travel_modes", {"origin": "Saskatoon", "destination": "Calgary"}),
    ]
    result = run_tools([compare_travel_modes, update_active_trip], calls if update_first else calls[::-1], state={"active_trip": SAVED_TRIP})
    assert [o["distance_km"] for o in result["active_trip"]["options"] if o["mode"] == "driving"] == [500.0]
