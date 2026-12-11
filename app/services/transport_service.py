"""Transport discovery and live provider searches."""

import os
from datetime import datetime, timezone

from urllib.parse import quote_plus

from app.schemas.research import ResearchItem, ResearchSource
from app.schemas.flights import FlightAirport, FlightOption, FlightSegment, FlightSearchResponse
from app.schemas.trains import TrainSearchResponse, TrainSearchResult


SERPAPI_URL = "https://serpapi.com/search.json"
FLIGHT_TIMEOUT_SECONDS = 12.0
RAIL_TIMEOUT_SECONDS = 10.0
DEFAULT_RAIL_API_BASE_URL = "https://api.irctc.dev"


class FlightSearchError(Exception):
    status_code = 502


class FlightSearchUnavailable(FlightSearchError):
    status_code = 503


class FlightSearchTimeout(FlightSearchError):
    status_code = 504


class FlightSearchMalformedResponse(FlightSearchError):
    pass


class TrainSearchError(Exception):
    status_code = 502


class TrainSearchUnavailable(TrainSearchError):
    status_code = 503


class TrainSearchTimeout(TrainSearchError):
    status_code = 504


class TrainSearchMalformedResponse(TrainSearchError):
    pass


class IRCTCDevTrainProvider:
    """Replaceable adapter for the independent irctc.dev data API."""

    source = "irctc.dev (independent train data provider)"

    async def search(self, origin: str, destination: str, journey_date: str):
        return await self._get("/api/v1/trains/search", {"from": origin, "to": destination, "date": journey_date})

    async def search_stations(self, query: str):
        return await self._get("/api/v1/trains/stations", {"q": query})

    async def _get(self, path: str, params: dict):
        import httpx

        api_key = os.getenv("RAIL_API_KEY")
        if not api_key:
            raise TrainSearchUnavailable("Live train search is not configured. Set RAIL_API_KEY on the server.")
        base_url = os.getenv("RAIL_API_BASE_URL", DEFAULT_RAIL_API_BASE_URL).rstrip("/")
        try:
            async with httpx.AsyncClient(timeout=RAIL_TIMEOUT_SECONDS) as client:
                response = await client.get(
                    f"{base_url}{path}",
                    params=params,
                    headers={"x-api-key": api_key, "Accept": "application/json"},
                )
                response.raise_for_status()
                payload = response.json()
        except httpx.TimeoutException as exc:
            raise TrainSearchTimeout("Train provider timed out. Please try again.") from exc
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code
            if code in (401, 403, 429, 503):
                raise TrainSearchUnavailable("Train provider is temporarily unavailable. Check the configured provider key and try again.") from exc
            raise TrainSearchError("Train provider returned an error. Please try again later.") from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise TrainSearchError("Train provider is temporarily unavailable.") from exc
        return payload


async def search_stations(query: str, provider=None) -> list[dict]:
    """Return provider-sourced station suggestions, without guessing station codes."""
    provider = provider or IRCTCDevTrainProvider()
    payload = await provider.search_stations(query)
    if not isinstance(payload, dict) or payload.get("success") is not True or not isinstance(payload.get("data"), list):
        raise TrainSearchMalformedResponse("Station provider returned an invalid response.")
    stations = []
    for item in payload["data"]:
        if not isinstance(item, dict):
            raise TrainSearchMalformedResponse("Station provider returned a malformed station record.")
        code = _string(item.get("code") or item.get("stationCode") or item.get("station_code"))
        name = _string(item.get("name") or item.get("stationName") or item.get("station_name"))
        city = _string(item.get("city") or item.get("cityName") or item.get("city_name"))
        if not code or not name:
            raise TrainSearchMalformedResponse("Station provider returned a station without a name or code.")
        stations.append({"code": code.upper(), "name": name, "city": city})
    return stations


async def search_trains(origin: str, destination: str, journey_date: str, provider=None) -> TrainSearchResponse:
    """Search trains through a provider adapter and normalize documented fields only."""
    provider = provider or IRCTCDevTrainProvider()
    payload = await provider.search(origin, destination, journey_date)
    if (not isinstance(payload, dict) or not isinstance(payload.get("data"), list)
            or not isinstance(payload.get("success"), bool)):
        raise TrainSearchMalformedResponse("Train provider returned an invalid response.")
    if payload.get("success") is False:
        raise TrainSearchError("Train provider could not complete this search.")
    normalized = []
    for item in payload["data"]:
        if not isinstance(item, dict):
            raise TrainSearchMalformedResponse("Train provider returned a malformed train record.")
        required = ("trainNo", "trainName", "fromStation", "toStation", "departure", "arrival", "durationMin", "runningDays")
        if any(key not in item for key in required):
            raise TrainSearchMalformedResponse("Train provider returned a train record with missing schedule fields.")
        number = item.get("trainNo")
        name = item.get("trainName")
        duration = item.get("durationMin")
        days = item.get("runningDays", [])
        distance = item.get("distance")
        fare = item.get("estimatedFare")
        if number is not None and not isinstance(number, (str, int)):
            raise TrainSearchMalformedResponse("Train provider returned an invalid train number.")
        if name is not None and not isinstance(name, str):
            raise TrainSearchMalformedResponse("Train provider returned an invalid train name.")
        if any(not isinstance(item.get(key), str) for key in ("fromStation", "toStation", "departure", "arrival")):
            raise TrainSearchMalformedResponse("Train provider returned invalid station or time fields.")
        if duration is not None and (isinstance(duration, bool) or not isinstance(duration, int)):
            raise TrainSearchMalformedResponse("Train provider returned an invalid duration.")
        if not isinstance(days, list) or any(not isinstance(day, str) for day in days):
            raise TrainSearchMalformedResponse("Train provider returned invalid running days.")
        if distance is not None and not isinstance(distance, (int, float, str)):
            raise TrainSearchMalformedResponse("Train provider returned an invalid distance.")
        if fare is not None and (isinstance(fare, bool) or not isinstance(fare, (int, float))):
            raise TrainSearchMalformedResponse("Train provider returned an invalid estimated fare.")
        try:
            distance_km = float(distance) if distance is not None else None
        except (ValueError, TypeError) as exc:
            raise TrainSearchMalformedResponse("Train provider returned an invalid distance.") from exc
        normalized.append(TrainSearchResult(
            train_number=str(number) if number is not None else None,
            train_name=name,
            departure_station=_string(item.get("fromStationName")) or _string(item.get("fromStation")),
            departure_time=_string(item.get("departure")),
            arrival_station=_string(item.get("toStationName")) or _string(item.get("toStation")),
            arrival_time=_string(item.get("arrival")),
            duration_minutes=duration,
            running_days=days,
            distance_km=distance_km,
            estimated_fare=fare,
            fare_currency=None,
            classes=None,
            availability=None,
        ))
    return TrainSearchResponse(
        status="results" if normalized else "no_results",
        source=provider.source,
        results=normalized,
        limitations=["Fares are estimates only; availability and travel classes were not supplied by the provider.",
                     "Ravel does not book tickets. Use the external booking provider to book."] if normalized else ["No trains were returned for this route and date."],
    )


async def search_flights(departure_id: str, arrival_id: str, outbound_date: str,
                         return_date: str | None = None, adults: int = 1) -> FlightSearchResponse:
    """Search SerpAPI Google Flights and return normalized, provider-sourced options."""
    import httpx

    api_key = os.getenv("SERPAPI_API_KEY")
    if not api_key:
        raise FlightSearchUnavailable("Live flight search is not configured.")
    params = {
        "engine": "google_flights", "departure_id": departure_id.strip(),
        "arrival_id": arrival_id.strip(), "outbound_date": outbound_date,
        "adults": adults, "currency": "INR", "hl": "en", "gl": "in",
        "type": 1 if return_date else 2, "api_key": api_key,
    }
    if return_date:
        params["return_date"] = return_date
    try:
        async with httpx.AsyncClient(timeout=FLIGHT_TIMEOUT_SECONDS) as client:
            response = await client.get(SERPAPI_URL, params=params)
            response.raise_for_status()
            payload = response.json()
    except httpx.TimeoutException as exc:
        raise FlightSearchTimeout("Live flight search timed out. Please try again.") from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise FlightSearchError("Live flight search is temporarily unavailable.") from exc

    if not isinstance(payload, dict):
        raise FlightSearchMalformedResponse("Flight provider returned an invalid response.")
    if payload.get("error"):
        raise FlightSearchError("Live flight search is temporarily unavailable.")
    options = []
    found_groups = any(key in payload for key in ("best_flights", "other_flights"))
    if not found_groups:
        raise FlightSearchMalformedResponse("Flight provider response did not contain result groups.")
    for key in ("best_flights", "other_flights"):
        group = payload.get(key, [])
        if not isinstance(group, list):
            raise FlightSearchMalformedResponse("Flight provider returned an invalid result group.")
        for item in group:
            if not isinstance(item, dict) or not isinstance(item.get("flights"), list) or not item["flights"]:
                raise FlightSearchMalformedResponse("Flight provider returned a malformed itinerary.")
            options.append(_normalize_flight(item))
    return FlightSearchResponse(
        status="results" if options else "no_results", retrieved_at=datetime.now(timezone.utc),
        results=options,
        limitations=[] if options else ["No flight options were returned for this search."],
    )


def _normalize_flight(item: dict) -> FlightOption:
    raw_segments = item["flights"]
    segments = []
    airlines = []
    logos = []
    classes = []
    for flight in raw_segments:
        if not isinstance(flight, dict):
            raise FlightSearchMalformedResponse("Flight provider returned a malformed segment.")
        dep = flight.get("departure_airport")
        arr = flight.get("arrival_airport")
        if not isinstance(dep, dict) or not isinstance(arr, dict):
            raise FlightSearchMalformedResponse("Flight provider segment omitted airport data.")
        airline = _string(flight.get("airline"))
        if airline and airline not in airlines:
            airlines.append(airline)
        logo = _string(flight.get("airline_logo"))
        if logo and logo not in logos:
            logos.append(logo)
        travel_class = _string(flight.get("travel_class"))
        if travel_class and travel_class not in classes:
            classes.append(travel_class)
        segments.append(FlightSegment(
            airline=airline, flight_number=_string(flight.get("flight_number")),
            departure=FlightAirport(name=_string(dep.get("name")), code=_string(dep.get("id")), timestamp=_string(dep.get("time"))),
            arrival=FlightAirport(name=_string(arr.get("name")), code=_string(arr.get("id")), timestamp=_string(arr.get("time"))),
            duration_minutes=_integer(flight.get("duration")),
        ))
    price = item.get("price")
    if isinstance(price, bool) or not isinstance(price, (int, float)):
        price = None
    return FlightOption(
        airline=", ".join(airlines) if airlines else None,
        airline_logo=logos[0] if logos else None, segments=segments,
        total_duration_minutes=_integer(item.get("total_duration")),
        stops=max(0, len(segments) - 1), price=price, currency="INR",
        travel_class=", ".join(classes) if classes else None,
        booking_token=_string(item.get("booking_token")),
    )


def _string(value):
    return value.strip() if isinstance(value, str) and value.strip() else None


def _integer(value):
    return value if isinstance(value, int) and not isinstance(value, bool) else None


TRANSPORT_SEARCHES = {
    "flight": ("Google Flights", "https://www.google.com/travel/flights?q={query}"),
    "train": ("IRCTC", "https://www.irctc.co.in/nget/train-search"),
    "bus": ("redBus", "https://www.redbus.in/bus-tickets/{query}"),
    "local": ("Google Maps", "https://www.google.com/maps/dir/{query}"),
}


def research_transport(origin: str | None, destination: str | None) -> list[ResearchItem]:
    route = " to ".join(part for part in (origin, destination) if part) or "your route"
    results = []
    for mode, (provider, template) in TRANSPORT_SEARCHES.items():
        query = quote_plus(route)
        url = template.format(query=query) if "{query}" in template else template
        if mode == "train":
            url = "https://www.irctc.co.in/nget/train-search"
        results.append(ResearchItem(
            category="transport", title=f"{mode.title()} options for {route}",
            details={"transport_type": mode, "route": route,
                     "availability": "Check directly with the provider; no live availability retrieved.",
                     "price_range": None},
            source=ResearchSource(name=provider, url=url, kind="provider"),
        ))
    return results
