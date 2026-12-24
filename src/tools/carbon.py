import json
import math
from typing import Any

from langchain.messages import ToolMessage
from langchain.tools import ToolRuntime, tool
from langgraph.types import Command

from .location_tools import _geocode_impl
from .travel_tools import _get_ground_route_impl

# kg CO2e per passenger-km, UK government GHG conversion factors 2026 (DESNZ)
# https://www.gov.uk/government/collections/government-conversion-factors-for-company-reporting
# Car is per vehicle-km (average car, unknown fuel), so it assumes one person drives alone.
# Transit uses "average local bus"; flights use "average passenger, with RF" (radiative forcing).
# shortcut: UK fleet averages applied everywhere; swap in regional factors if users are mostly elsewhere
GROUND_KG_PER_KM = {"driving": 0.16591, "transit": 0.10151, "bicycling": 0.0}
GROUND_MODES = list(GROUND_KG_PER_KM)

# (upper bound of great-circle km, factor). The flight factors already include
# DESNZ's 8% uplift for routing detours, so the distance is used as-is.
FLIGHT_KG_PER_KM = [(500, 0.22928), (3700, 0.12786), (math.inf, 0.15282)]
MIN_FLIGHT_KM = 100  # below this nobody flies, so no flight row

EARTH_RADIUS_KM = 6371.0


def great_circle_km(a: dict[str, float], b: dict[str, float]) -> float:
    """Haversine distance between two {"lat", "lng"} points."""
    lat1, lat2 = math.radians(a["lat"]), math.radians(b["lat"])
    dlat, dlng = lat2 - lat1, math.radians(b["lng"] - a["lng"])
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlng / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(h))


def emission_kg(mode: str, km: float) -> float:
    if mode == "flight":
        factor = next(f for limit, f in FLIGHT_KG_PER_KM if km < limit)
    else:
        factor = GROUND_KG_PER_KM[mode]
    return round(km * factor, 1)


def _compare_impl(origin: str, destination: str) -> dict[str, Any]:
    a, b = _geocode_impl(origin), _geocode_impl(destination)
    for place, coords in ((origin, a), (destination, b)):
        if "error" in coords:
            return {"error": f"Could not locate '{place}': {coords['error']}"}

    options = []
    for mode in GROUND_MODES:
        route = _get_ground_route_impl(a, b, mode, with_polyline=True)
        if route.get("no_route"):
            continue  # e.g. no transit between these places
        if "error" in route:
            # Leaving the mode out would make the remaining ones look greener than they are
            return {"error": "Could not compare routes: the route lookup failed. Please try again later."}
        km = route["distance_km"]
        options.append({
            "mode": mode, "distance_km": km, "duration_minutes": route["duration_minutes"],
            "co2_kg": emission_kg(mode, km), "polyline": route["polyline"],
        })

    flight_km = round(great_circle_km(a, b), 1)
    if flight_km >= MIN_FLIGHT_KM:
        # No polyline: the map draws a flight as a straight line between the two points
        options.append({"mode": "flight", "distance_km": flight_km, "duration_minutes": None, "co2_kg": emission_kg("flight", flight_km), "polyline": None})

    if not options:
        return {"error": f"No routes found between '{origin}' and '{destination}'."}

    driving = next((o["co2_kg"] for o in options if o["mode"] == "driving"), None)
    for o in options:
        o["saving_vs_driving_kg"] = None if driving is None else round(driving - o["co2_kg"], 1)

    return {
        "origin": origin, "destination": destination, "options": sorted(options, key=lambda o: o["co2_kg"]),
        "origin_point": {"lat": a["lat"], "lng": a["lng"]}, "destination_point": {"lat": b["lat"], "lng": b["lng"]},
    }


@tool
def compare_travel_modes(origin: str, destination: str, runtime: ToolRuntime) -> Command | dict[str, Any]:
    """Compare driving, public transit, cycling and flying between two places by distance, time and CO2.

    Use this for any A-to-B trip before recommending a travel mode. The CO2 figures are calculated
    here, so quote them instead of estimating your own. Saves the comparison to the active trip.

    Args:
        origin (str): Starting place name or address (e.g., 'Saskatoon').
        destination (str): Destination place name or address (e.g., 'Regina').
    """
    result = _compare_impl(origin, destination)
    if "error" in result:
        return result

    # The map needs the points and polylines; the model doesn't, and polylines cost many tokens
    for_model = {
        "origin": origin, "destination": destination,
        "options": [{k: v for k, v in o.items() if k != "polyline"} for o in result["options"]],
    }
    a, b = result["origin_point"], result["destination_point"]
    return Command(
        update={
            "messages": [ToolMessage(json.dumps(for_model), tool_call_id=runtime.tool_call_id)],
            # A new comparison replaces the old trip, so clear the country and the chosen-mode total
            "active_trip": {
                "origin": {"city": origin, "country": None, "lat": a["lat"], "lng": a["lng"]},
                "destination": {"city": destination, "country": None, "lat": b["lat"], "lng": b["lng"]},
                "options": result["options"],
                "comparison_id": runtime.tool_call_id,
                "chosen_mode": None,
                "total_carbon_emission_kg": None,
            },
        }
    )
