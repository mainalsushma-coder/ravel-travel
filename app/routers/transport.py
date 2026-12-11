from datetime import date
import re

from fastapi import APIRouter, HTTPException, Query

from app.schemas.flights import FlightSearchResponse
from app.services import transport_service


router = APIRouter(prefix="/api/transport", tags=["Transport"])


@router.get("/flights/search", response_model=FlightSearchResponse)
async def flight_search(
    *,
    departure_id: str = Query(min_length=1, max_length=8),
    arrival_id: str = Query(min_length=1, max_length=8),
    outbound_date: date,
    return_date: date | None = None,
    adults: int = Query(default=1, ge=1, le=9),
):
    departure_id, arrival_id = departure_id.strip(), arrival_id.strip()
    if not departure_id or not arrival_id:
        raise HTTPException(status_code=422, detail="Airport identifiers must not be blank.")
    if return_date and return_date < outbound_date:
        raise HTTPException(status_code=422, detail="return_date must not be before outbound_date.")
    try:
        return await transport_service.search_flights(
            departure_id, arrival_id, outbound_date.isoformat(),
            return_date.isoformat() if return_date else None, adults,
        )
    except transport_service.FlightSearchError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get("/trains/search", response_model=transport_service.TrainSearchResponse)
async def train_search(
    *,
    origin: str = Query(min_length=2, max_length=6),
    destination: str = Query(min_length=2, max_length=6),
    journey_date: date,
    passengers: int = Query(default=1, ge=1, le=9),
):
    """Search schedule data; passenger count is accepted for UI compatibility only."""
    del passengers
    origin, destination = origin.strip().upper(), destination.strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{2,6}", origin) or not re.fullmatch(r"[A-Z0-9]{2,6}", destination):
        raise HTTPException(status_code=422, detail="Use valid station codes containing 2 to 6 letters or digits.")
    if origin == destination:
        raise HTTPException(status_code=422, detail="Origin and destination station codes must differ.")
    if journey_date < date.today():
        raise HTTPException(status_code=422, detail="journey_date must not be in the past.")
    try:
        return await transport_service.search_trains(origin, destination, journey_date.isoformat())
    except transport_service.TrainSearchError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get("/trains/stations")
async def train_station_search(*, q: str = Query(min_length=2, max_length=80)):
    """Search the configured railway provider's station autocomplete index."""
    try:
        query = q.strip()
        if len(query) < 2:
            raise HTTPException(status_code=422, detail="Enter at least two station name characters.")
        return {"results": await transport_service.search_stations(query)}
    except transport_service.TrainSearchError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
