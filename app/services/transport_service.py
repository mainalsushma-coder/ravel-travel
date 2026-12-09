"""Safe transport discovery links; no live inventory or prices are claimed."""

from urllib.parse import quote_plus

from app.schemas.research import ResearchItem, ResearchSource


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
