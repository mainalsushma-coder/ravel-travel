
import os
import logging
import httpx

from dotenv import load_dotenv
from app.services.provider_errors import (
    GeoapifyFailure, InvalidProviderResponse, ProviderNetworkFailure,
)

logger = logging.getLogger(__name__)

load_dotenv()

GEOAPIFY_API_KEY = os.getenv("GEOAPIFY_API_KEY")


# 1. Convert destination name into coordinates
async def get_destination_coordinates(destination: str):

    if not GEOAPIFY_API_KEY:
        raise ValueError("Geoapify API key is missing")

    url = "https://api.geoapify.com/v1/geocode/search"

    params = {
        "text": destination,
        "type": "city",
        "limit": 1,
        "format": "json",
        "apiKey": GEOAPIFY_API_KEY
    }

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
    except httpx.HTTPStatusError as exc:
        logger.error("Geoapify geocoding failed: HTTP status %s", exc.response.status_code)
        raise GeoapifyFailure("Geoapify geocoding failed") from None
    except httpx.TransportError as exc:
        logger.error("Geoapify geocoding network failure: %s", type(exc).__name__)
        raise ProviderNetworkFailure("Geoapify network failure") from None
    except (httpx.DecodingError, ValueError) as exc:
        logger.error("Geoapify geocoding returned invalid response: %s", type(exc).__name__)
        raise InvalidProviderResponse("Geoapify response invalid") from None

    if not isinstance(data, dict) or "results" not in data or not isinstance(data["results"], list):
        logger.error("Geoapify geocoding returned invalid response shape")
        raise InvalidProviderResponse("Geoapify response invalid")

    results = data["results"]

    if not results:
        raise ValueError("Destination not found")

    location = results[0]

    try:
        formatted = location["formatted"]
        latitude = location["lat"]
        longitude = location["lon"]
        if not isinstance(formatted, str) or not isinstance(latitude, (int, float)) or not isinstance(longitude, (int, float)):
            raise TypeError
    except (TypeError, KeyError):
        logger.error("Geoapify geocoding returned invalid location fields")
        raise InvalidProviderResponse("Geoapify response invalid") from None

    return {
        "destination": formatted,
        "latitude": latitude,
        "longitude": longitude
    }


# 2. Get tourist attractions using coordinates
async def get_destination_places(latitude: float, longitude: float):

    if not GEOAPIFY_API_KEY:
        raise ValueError("Geoapify API key is missing")

    url = "https://api.geoapify.com/v2/places"

    params = {
        "categories": "tourism",
        "filter": f"circle:{longitude},{latitude},10000",
        "limit": 20,
        "apiKey": GEOAPIFY_API_KEY
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(url, params=params)
        response.raise_for_status()
        data = response.json()

    places = []

    for feature in data.get("features", []):
        properties = feature.get("properties", {})

        places.append({
            "name": properties.get("name"),
            "address": properties.get("formatted"),
            "latitude": properties.get("lat"),
            "longitude": properties.get("lon"),
            "categories": properties.get("categories", []),
            "website": properties.get("website")
        })

    return places
