from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


def merge_dicts(old: dict | None, new: dict | None) -> dict:
    """Merge partial updates so parallel tool calls combine instead of colliding."""
    merged = {**(old or {})}
    for key, value in (new or {}).items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            # Recursively merge nested dictionaries
            value = merge_dicts(merged[key], value)
        merged[key] = value
    return merged


def _same_place(a: str, b: str) -> bool:
    """'Regina' and 'Regina, SK' match; 'Portland, OR' and 'Portland, ME' don't."""
    a, b = a.strip().casefold(), b.strip().casefold()
    return a == b or a.startswith(f"{b},") or b.startswith(f"{a},")


def merge_trip(old: dict | None, new: dict | None) -> dict:
    """merge_dicts, but a changed city drops the coordinates and comparison made for the old one.

    Done here, not in the tool, so it also holds when tools update the trip in parallel.
    """
    merged = merge_dicts(old, new)
    for end in ("origin", "destination"):
        before, after = (old or {}).get(end) or {}, (new or {}).get(end) or {}
        if "lat" in after or not (before.get("city") and after.get("city")):
            continue  # a new comparison brings its own coordinates
        if not _same_place(before["city"], after["city"]):
            merged[end] = after
            merged.update(options=None, chosen_mode=None, total_carbon_emission_kg=None)
    return merged


# User Location Schema
class UserLocation(TypedDict, total=False):
    lat: float
    lng: float
    city: str | None
    country: str


# Travel Preferences Schema
class TravelPreferences(TypedDict, total=False):
    home_airport: str | None
    preferred_mode: str | None
    cabin_class: str | None
    currency: str
    max_budget: float | None
    prioritize_eco: bool


# Trip State Schema
class TripState(TypedDict, total=False):
    origin: UserLocation | None
    destination: UserLocation | None
    travel_preferences: TravelPreferences | None
    options: list[dict] | None              # rows from compare_travel_modes; a list, so the reducer replaces it
    comparison_id: str | None               # new for every comparison, so the map also follows a repeated one
    chosen_mode: str | None
    total_carbon_emission_kg: float | None  # set from the chosen mode's row, never by the model


# Weather Context Schema
class WeatherContext(TypedDict, total=False):
    location_name: str | None
    temperature: float | None
    condition: str | None
    precipitation_mm: float | None
    humidity: float | None
    wind_speed: float | None
    is_outdoor_friendly: bool | None        # Helper flag for biking/walking suitability
    

# Per-run context (not saved in state): identifies whose long-term facts to use
class AgentContext(TypedDict, total=False):
    user_id: str


# Agent State Schema
class AgentState(TypedDict, total=False):
    """Custom State schema for Greenway AI Agent.
    
    Tracks conversation history along with contextual user data (location, units, user profile).
    """
    messages: Annotated[list[AnyMessage], add_messages]
    user_location: UserLocation | None
    units: str
    user_id: str | None
    user_name: str | None
    language: str | None
    preferences: Annotated[TravelPreferences | None, merge_dicts]
    active_trip: Annotated[TripState | None, merge_trip]
    weather_context: Annotated[WeatherContext | None, merge_dicts]
