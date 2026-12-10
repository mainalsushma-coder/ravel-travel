"""Accommodation search links without fabricated listings or prices."""

import os
from urllib.parse import quote_plus

import httpx

from app.schemas.research import ResearchItem, ResearchSource
from app.schemas.hotels import HotelResult


SERPAPI_URL = "https://serpapi.com/search.json"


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


class HotelSearchError(Exception):
    """A safe, user-facing failure while retrieving live hotel results."""

    status_code = 502


class HotelSearchUnavailable(HotelSearchError):
    status_code = 503


class HotelSearchTimeout(HotelSearchError):
    status_code = 504


async def search_hotels(destination: str, check_in_date: str, check_out_date: str,
                        adults: int = 2, currency: str = "INR") -> list[HotelResult]:
    api_key = os.getenv("SERPAPI_API_KEY")
    if not api_key:
        raise HotelSearchUnavailable("Live hotel search is not configured.")

    params = {
        "engine": "google_hotels", "q": destination,
        "check_in_date": check_in_date, "check_out_date": check_out_date,
        "adults": adults, "currency": currency, "api_key": api_key,
    }
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            response = await client.get(SERPAPI_URL, params=params)
            response.raise_for_status()
            payload = response.json()
    except httpx.TimeoutException as exc:
        raise HotelSearchTimeout("Live hotel search timed out. Please try again.") from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise HotelSearchError("Live hotel search is temporarily unavailable.") from exc

    if not isinstance(payload, dict) or payload.get("error"):
        raise HotelSearchError("Live hotel search is temporarily unavailable.")
    properties = payload.get("properties") or []
    if not isinstance(properties, list):
        return []
    return [hotel for prop in properties if isinstance(prop, dict)
            if (hotel := _normalize_hotel(prop)) is not None]


def _normalize_hotel(prop: dict) -> HotelResult | None:
    name = prop.get("name")
    if not isinstance(name, str) or not name.strip():
        return None
    location = prop.get("address")
    gps = prop.get("gps_coordinates")
    if not location and isinstance(gps, dict):
        location = gps.get("latitude") and gps.get("longitude") and f"{gps['latitude']}, {gps['longitude']}"
    rating = prop.get("overall_rating")
    reviews = prop.get("reviews")
    nightly = prop.get("rate_per_night")
    total = prop.get("total_rate")
    image = None
    images = prop.get("images")
    if isinstance(images, list) and images and isinstance(images[0], dict):
        image = images[0].get("thumbnail") or images[0].get("original_image")
    if not image:
        image = prop.get("thumbnail")
    return HotelResult(
        name=name.strip(), location=location if isinstance(location, str) else None,
        rating=rating if isinstance(rating, (int, float)) else None,
        review_count=reviews if isinstance(reviews, int) else None,
        price_per_night=_price_text(nightly), total_price=_price_text(total),
        thumbnail=image if isinstance(image, str) else None,
        booking_link=prop.get("link") if isinstance(prop.get("link"), str) else None,
    )


def _price_text(value) -> str | None:
    if not isinstance(value, dict):
        return None
    for key in ("lowest", "extracted_lowest", "display"):
        candidate = value.get(key)
        if isinstance(candidate, (str, int, float)) and not isinstance(candidate, bool):
            return str(candidate)
    return None
