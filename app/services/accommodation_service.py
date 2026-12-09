"""Accommodation search links without fabricated listings or prices."""

from urllib.parse import quote_plus

from app.schemas.research import ResearchItem, ResearchSource


STAY_PROVIDERS = (
    ("Booking.com", "https://www.booking.com/searchresults.html?ss={query}"),
    ("Hostelworld", "https://www.hostelworld.com/st/hostels/{query}/"),
    ("Airbnb", "https://www.airbnb.com/s/{query}/homes"),
)


def research_accommodation(destination: str | None) -> list[ResearchItem]:
    place = (destination or "your destination").strip()
    query = quote_plus(place)
    categories = ("hotel", "hostel", "homestay")
    results = []
    for (provider, template), category in zip(STAY_PROVIDERS, categories):
        results.append(ResearchItem(
            category="accommodation", title=f"{category.title()} search in {place}",
            details={"accommodation_category": category, "location": place,
                     "price_range": None,
                     "availability": "Check directly with the provider; no live listings or prices retrieved."},
            source=ResearchSource(name=provider, url=template.format(query=query), kind="provider"),
        ))
    return results
