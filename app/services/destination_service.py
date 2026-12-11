
import os
import httpx

from dotenv import load_dotenv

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

    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(url, params=params)
        response.raise_for_status()
        data = response.json()

    results = data.get("results", [])

    if not results:
        raise ValueError("Destination not found")

    location = results[0]

    return {
        "destination": location.get("formatted"),
        "latitude": location.get("lat"),
        "longitude": location.get("lon")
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
