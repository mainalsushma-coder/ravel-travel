"""Intent selection and aggregation for unified travel research."""

import re
from urllib.parse import urlparse

from app.schemas.research import ResearchCategory, ResearchItem, ResearchResponse, ResearchSource
from app.services import accommodation_service, destination_service, tavily_service, transport_service, weather_service


_PATTERNS = {
    "weather": re.compile(r"\bweather\b|\bforecast\b|\brain\b|\btemperature\b|\bclimate\b", re.I),
    "transport": re.compile(r"\btransport\b|\bflight\b|\bfly\b|\btrain\b|\brail\b|\bbus\b|\bdrive\b|\broute\b|\btravel from\b|\bgetting to\b|\blocal transit\b", re.I),
    "accommodation": re.compile(r"\bstay\b|\baccommodation\b|\bhotel\b|\bhostel\b|\bhomestay\b|\blodging\b|\bwhere to sleep\b", re.I),
    "destination": re.compile(r"\bdestination\b|\battractions?\b|\bthings to do\b|\bplaces to visit\b|\bsightseeing\b|\bexplore\b|\brecommend(?:ations?)?\b|\brestaurants?\b|\bactivities\b|\blocal events?\b|\bwhat(?:'s| is) on\b", re.I),
}

_TAVILY_CURRENT_INFO = re.compile(
    r"\b(attractions?|things to do|places to visit|sightseeing|explore|recommend(?:ations?)?|"
    r"restaurants?|activities|local events?|events?|what(?:'s| is) on|current|latest|recent|upcoming|open now)\b", re.I,
)


def identify_research_intents(question: str, requested: list[ResearchCategory] | None = None) -> list[str]:
    if requested:
        return list(dict.fromkeys(requested))
    matches = [name for name, pattern in _PATTERNS.items() if pattern.search(question)]
    return matches or ["destination"]


def _source(name: str, url: str, kind: str = "data") -> ResearchSource:
    return ResearchSource(name=name, url=url, kind=kind)


def _attraction_source(place: dict) -> ResearchSource | None:
    """Use only a provider-supplied attraction URL."""
    url = place.get("website")
    if not isinstance(url, str) or not url.strip():
        return None
    url = url.strip()
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    if parsed.netloc.lower().removeprefix("www.") == "geoapify.com" and parsed.path.rstrip("/") == "/places-api":
        return None
    return _source("Geoapify Places", url, "provider")


async def research_travel(question: str, origin: str | None = None, destination: str | None = None,
                          categories: list[ResearchCategory] | None = None) -> ResearchResponse:
    intents = identify_research_intents(question, categories)
    results: list[ResearchItem] = []
    limitations: list[str] = []
    resolved_destination = destination
    coordinates = None

    if any(category in intents for category in ("destination", "weather")) and destination:
        try:
            coordinates = await destination_service.get_destination_coordinates(destination)
            resolved_destination = coordinates.get("destination") or destination
        except Exception as exc:
            limitations.append(f"Destination lookup unavailable: {exc}")

    if "destination" in intents:
        if coordinates:
            try:
                places = await destination_service.get_destination_places(coordinates["latitude"], coordinates["longitude"])
                for place in places:
                    results.append(ResearchItem(category="destination", title=place.get("name") or "Attraction",
                        details={**place, "data_source": "Geoapify Places"}, source=_attraction_source(place)))
            except Exception as exc:
                limitations.append(f"Attraction research unavailable: {exc}")
        else:
            limitations.append("Add a destination to retrieve destination attractions.")

        # Tavily supplements place data only for current, recommendation-oriented
        # destination questions. It is deliberately excluded from transport and stay
        # availability or pricing requests.
        if destination and "accommodation" not in intents and _TAVILY_CURRENT_INFO.search(question):
            tavily_items, limitation = await tavily_service.search_destination(question, destination)
            results.extend(tavily_items)
            if limitation:
                limitations.append(limitation)

    if "weather" in intents:
        if coordinates:
            try:
                weather = await weather_service.get_weather(coordinates["latitude"], coordinates["longitude"])
                results.append(ResearchItem(category="weather", title=f"Current weather and short forecast for {resolved_destination}",
                    details=weather, source=_source(weather.get("source", "Open-Meteo"),
                        weather.get("source_url", "https://open-meteo.com/"))))
            except Exception as exc:
                limitations.append(f"Weather research unavailable: {exc}")
        else:
            limitations.append("Add a destination to retrieve weather information.")

    if "transport" in intents:
        results.extend(transport_service.research_transport(origin, destination))
        limitations.append("Transport links open provider searches. No live schedules, availability, or ticket prices were retrieved.")

    if "accommodation" in intents:
        results.extend(accommodation_service.research_accommodation(destination))
        limitations.append("Accommodation links open provider searches. No live properties, availability, or prices were retrieved.")

    return ResearchResponse(query=question, destination=resolved_destination or destination, origin=origin,
                            results=results, limitations=list(dict.fromkeys(limitations)))
