"""Transport discovery and live flight search."""

import os
from datetime import datetime, timezone

from urllib.parse import quote_plus

from app.schemas.research import ResearchItem, ResearchSource
from app.schemas.flights import FlightAirport, FlightOption, FlightSegment, FlightSearchResponse


SERPAPI_URL = "https://serpapi.com/search.json"
FLIGHT_TIMEOUT_SECONDS = 12.0


class FlightSearchError(Exception):
    status_code = 502


class FlightSearchUnavailable(FlightSearchError):
    status_code = 503


class FlightSearchTimeout(FlightSearchError):
    status_code = 504


class FlightSearchMalformedResponse(FlightSearchError):
    pass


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
