import requests
from conftest import FakeResponse

from src.tools import location_tools, travel_tools, weather_tools
from src.tools.travel_tools import get_flight_options

GEOCODE_OK = {"status": "OK", "results": [{"geometry": {"location": {"lat": 52.13, "lng": -106.67}}}]}

PLACES = {
    "data": [
        {"type": "city", "name": "Saskatoon"},
        {"type": "airport", "name": "No code"},
        {"type": "airport", "name": "Saskatoon Intl", "iata_code": "YXE", "city_name": "Saskatoon", "time_zone": "America/Regina"},
        {"type": "airport", "name": "Regina Intl", "iata_code": "YQR", "city_name": "Regina", "time_zone": "America/Regina"},
        {"type": "airport", "name": "Prince Albert", "iata_code": "YPA", "city_name": "Prince Albert", "time_zone": "America/Regina"},
        {"type": "airport", "name": "Fourth", "iata_code": "YYN"},
    ]
}


def segment(carrier, number, origin, dest, dep, arr):
    return {
        "marketing_carrier": {"iata_code": carrier, "name": carrier},
        "operating_carrier": {"name": f"{carrier} Operated"},
        "marketing_carrier_flight_number": number,
        "origin": {"iata_code": origin, "iata_country_code": "CA"},
        "destination": {"iata_code": dest, "iata_country_code": "CA"},
        "departing_at": dep,
        "arriving_at": arr,
    }


def offer(amount, airline, segments):
    return {
        "total_amount": amount,
        "total_currency": "CAD",
        "owner": {"name": airline},
        "slices": [{"duration": "PT5H", "segments": segments}],
    }


OFFERS = {
    "data": {
        "offers": [
            offer("410.00", "WestJet", [segment("WS", "100", "YXE", "YYZ", "2026-12-20T08:00", "2026-12-20T13:00")]),
            offer("199.50", "Air Canada", [
                segment("AC", "201", "YXE", "YYC", "2026-12-20T06:00", "2026-12-20T07:00"),
                segment("AC", "202", "YYC", "YYZ", "2026-12-20T08:00", "2026-12-20T13:00"),
            ]),
            offer(None, "No price", [segment("XX", "1", "YXE", "YYZ", "a", "b")]),
            offer("150.00", "Broken", []),  # no segments: skipped
        ]
    }
}


# --- Google Routes ---

def test_ground_route_parsed(http):
    calls = http("post", {"routes": [{"distanceMeters": 12345, "duration": "930s", "description": "Hwy 11"}]})
    result = travel_tools._get_ground_route_impl({"lat": 1, "lng": 2}, {"lat": 3, "lng": 4}, "bicycling")
    assert result == {"mode": "bicycling", "distance_km": 12.35, "distance_miles": 7.67, "duration_minutes": 16, "summary": "Hwy 11"}
    body = calls[0][1]["json"]
    assert body["travelMode"] == "BICYCLE"
    assert body["routingPreference"] == "ROUTING_PREFERENCE_UNSPECIFIED"


def test_ground_route_driving_is_traffic_aware(http):
    calls = http("post", {"routes": [{"distanceMeters": 1000, "duration": "60s"}]})
    travel_tools._get_ground_route_impl({"lat": 1, "lng": 2}, {"lat": 3, "lng": 4})
    assert calls[0][1]["json"]["travelMode"] == "DRIVE"
    assert calls[0][1]["json"]["routingPreference"] == "TRAFFIC_AWARE"


def test_ground_route_no_routes(http):
    http("post", {})
    assert "error" in travel_tools._get_ground_route_impl({"lat": 1, "lng": 2}, {"lat": 3, "lng": 4}, "walking")


# --- Duffel places ---

def test_nearest_airport_parsed(http):
    calls = http("get", PLACES)
    result = travel_tools._get_nearest_airport_impl({"lat": 52.1, "lng": -106.6}, radius_km=100)
    assert result["nearest_airport"] == {"name": "Saskatoon Intl", "iata_code": "YXE", "city_name": "Saskatoon", "time_zone": "America/Regina"}
    assert [a["iata_code"] for a in result["alternative_airports"]] == ["YQR", "YPA"]  # top 3 only
    assert calls[0][1]["params"]["rad"] == "100000"


def test_nearest_airport_none_found(http):
    http("get", {"data": [{"type": "city"}]})
    assert "error" in travel_tools._get_nearest_airport_impl({"lat": 0, "lng": 0})


def test_nearest_airport_bad_location():
    assert "error" in travel_tools._get_nearest_airport_impl({"lat": 1})


# --- Duffel offers ---

def test_flights_sorted_cheapest_first(http):
    calls = http("post", OFFERS)
    result = travel_tools._get_flights_impl(" yxe ", "yyz", "2026-12-20", passengers=2)
    assert [f["airline"] for f in result["flights"]] == ["Air Canada", "WestJet", "No price"]
    cheapest = result["flights"][0]
    assert cheapest["stops"] == 1
    assert cheapest["origin"] == "YXE, CA" and cheapest["destination"] == "YYZ, CA"
    assert [s["flight_number"] for s in cheapest["segments"]] == ["AC201", "AC202"]
    assert cheapest["segments"][0]["carrier"] == "AC Operated"
    body = calls[0][1]["json"]["data"]
    assert body["slices"][0]["origin"] == "YXE"
    assert len(body["passengers"]) == 2


def test_flights_max_results_trims_after_sorting(http):
    http("post", OFFERS)
    result = travel_tools._get_flights_impl("YXE", "YYZ", "2026-12-20", max_results=1)
    assert [f["price"] for f in result["flights"]] == ["199.50"]


def test_flights_no_offers(http):
    http("post", {"data": {"offers": []}})
    assert "error" in travel_tools._get_flights_impl("YXE", "YYZ", "2026-12-20")


# --- IATA detection ---

def test_iata_code_used_without_lookup():
    # The autouse fixture fails any HTTP call, so this proves no geocoding happened
    assert travel_tools._resolve_to_iata("YXE") == {"iata": "YXE"}


def test_short_city_names_are_geocoded(http):
    for name in ["Rio", "Ufa", "yxe"]:
        location_tools._geocode_cache.clear()
        calls = http("get", GEOCODE_OK, PLACES)
        assert travel_tools._resolve_to_iata(name) == {"iata": "YXE"}
        assert calls[0][1]["params"]["address"] == name


def test_flight_options_resolves_city_names(http):
    http("get", GEOCODE_OK, PLACES)
    calls = http("post", OFFERS)
    result = get_flight_options.invoke({"origin": "Saskatoon", "destination": "YYZ", "departure_date": "2026-12-20"})
    assert result["origin"] == "YXE"
    assert calls[0][1]["json"]["data"]["slices"][0]["destination"] == "YYZ"


def test_flight_options_stops_on_lookup_error(http):
    http("get", {"status": "ZERO_RESULTS", "results": []})
    result = get_flight_options.invoke({"origin": "Nowhere", "destination": "YYZ", "departure_date": "2026-12-20"})
    assert "error" in result


# --- Geocoding ---

def test_geocode_success_is_cached(http):
    calls = http("get", GEOCODE_OK)
    assert location_tools._geocode_impl("Saskatoon") == {"lat": 52.13, "lng": -106.67}
    location_tools._geocode_impl("Saskatoon")["lat"] = 0  # mutating a result must not alter the cache
    assert location_tools._geocode_impl("Saskatoon") == {"lat": 52.13, "lng": -106.67}
    assert len(calls) == 1


def test_geocode_failure_not_cached(http):
    calls = http("get", {"status": "ZERO_RESULTS", "results": []}, GEOCODE_OK)
    assert "error" in location_tools._geocode_impl("Saskatoon")
    assert location_tools._geocode_impl("Saskatoon") == {"lat": 52.13, "lng": -106.67}
    assert len(calls) == 2


def test_geocode_error_hides_api_key(http):
    key = "test-maps-key"
    http("get", requests.HTTPError(f"403 for url: https://maps.googleapis.com/maps/api/geocode/json?address=x&key={key}"))
    result = location_tools._geocode_impl("x")
    assert "error" in result and key not in str(result)


def test_resolve_iata_error_hides_api_key(monkeypatch):
    key = "test-maps-key"

    class Boom:
        def invoke(self, _):
            raise RuntimeError(f"failed: https://maps.googleapis.com/?key={key}")

    monkeypatch.setattr(travel_tools, "geocode", Boom())
    result = travel_tools._resolve_to_iata("Saskatoon")
    assert "error" in result and key not in str(result)


def test_missing_key_reported(monkeypatch):
    monkeypatch.delenv("GOOGLE_MAPS_SERVER_KEY")
    assert location_tools._geocode_impl("x") == {"error": "Missing GOOGLE_MAPS_SERVER_KEY."}


# --- Open-Meteo ---

def test_weather_current_parsed(http):
    http("get", GEOCODE_OK, {
        "current": {"temperature_2m": -5.2, "apparent_temperature": -11, "relative_humidity_2m": 80,
                    "dew_point_2m": -8, "wind_speed_10m": 20, "weather_code": 71},
        "current_units": {"temperature_2m": "°C", "apparent_temperature": "°C", "dew_point_2m": "°C", "wind_speed_10m": "km/h"},
    })
    result = weather_tools.get_weather_current.invoke({"location": "Saskatoon"})
    assert result == {
        "temperature": "-5.2 °C", "feels_like": "-11 °C", "humidity": "80%",
        "condition": "Slight snow fall", "dew_point": "-8 °C", "wind_speed": "20 km/h", "location": "Saskatoon",
    }


def test_weather_daily_parsed(http):
    calls = http("get", GEOCODE_OK, {
        "daily": {"time": ["2026-12-01", "2026-12-02"], "temperature_2m_max": [1, 2], "temperature_2m_min": [-3, -4],
                  "apparent_temperature_mean": [-5, -6], "precipitation_probability_max": [10, 90],
                  "rain_sum": [0, 4.2], "weather_code": [0, 1234]},
        "daily_units": {"apparent_temperature_mean": "°F"},
    })
    result = weather_tools.get_weather_forecast.invoke({"location": "Saskatoon", "days": 2, "units": "imperial"})
    assert result["forecast_days"] == 2
    assert result["daily_forecast"][1] == {
        "date": "2026-12-02", "max_temp": "2 °F", "min_temp": "-4 °F", "apparent_temp": "-6 °F",
        "condition": "Unknown", "rain_chance": "90 %", "rain_amount": "4.2 mm",
    }
    params = calls[1][1]["params"]
    assert params["temperature_unit"] == "fahrenheit" and params["wind_speed_unit"] == "mph"
    assert params["forecast_days"] == 2


def test_weather_hourly_parsed(http):
    http("get", GEOCODE_OK, {
        "hourly": {"time": ["2026-12-01T10:00"], "temperature_2m": [3], "apparent_temperature": [1],
                   "relative_humidity_2m": [70], "dew_point_2m": [-2], "wind_speed_10m": [15], "weather_code": [95]},
        "hourly_units": {"apparent_temperature": "°C", "dew_point_2m": "°C", "wind_speed_10m": "km/h"},
    })
    result = weather_tools.get_weather_hourly.invoke({"location": "Saskatoon", "hours": 1})
    assert result["hourly_forecast"] == [{
        "time": "2026-12-01T10:00", "temperature": "3 °C", "feels_like": "1 °C", "humidity": "70 %",
        "condition": "Thunderstorm", "dew_point": "-2 °C", "wind_speed": "15 km/h",
    }]


def test_weather_http_error(http):
    http("get", GEOCODE_OK, FakeResponse({}, status=503))
    assert "error" in weather_tools.get_weather_current.invoke({"location": "Saskatoon"})
