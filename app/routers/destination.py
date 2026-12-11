
from fastapi import APIRouter, HTTPException
import logging

from app.services.destination_service import (
    get_destination_coordinates,
    get_destination_places
)
from app.services.weather_service import get_weather
from app.services.provider_errors import (
    GeoapifyFailure, InvalidProviderResponse, OpenMeteoStatusFailure,
    ProviderNetworkFailure,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/destinations",
    tags=["Destinations"]
)


@router.get("/{destination}/weather")
async def destination_weather(destination: str):
    try:
        location = await get_destination_coordinates(destination)

        weather = await get_weather(
            location["latitude"],
            location["longitude"]
        )

        return {
            "destination": location["destination"],
            "coordinates": {
                "latitude": location["latitude"],
                "longitude": location["longitude"]
            },
            "weather": weather
        }

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    except GeoapifyFailure:
        raise HTTPException(status_code=502, detail="Weather service unavailable")

    except OpenMeteoStatusFailure:
        raise HTTPException(status_code=502, detail="Weather service unavailable")

    except ProviderNetworkFailure:
        raise HTTPException(status_code=502, detail="Weather service unavailable")

    except InvalidProviderResponse:
        raise HTTPException(
            status_code=502,
            detail="Weather service unavailable"
        )

    except Exception as exc:
        logger.error("Weather endpoint unexpected failure: %s", type(exc).__name__)
        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve weather"
        )


@router.get("/{destination}")
async def search_destination(destination: str):
    try:
        location = await get_destination_coordinates(destination)

        places = await get_destination_places(
            location["latitude"],
            location["longitude"]
        )

        return {
            "destination": location["destination"],
            "coordinates": {
                "latitude": location["latitude"],
                "longitude": location["longitude"]
            },
            "attractions": places
        }

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Destination service unavailable"
        )
