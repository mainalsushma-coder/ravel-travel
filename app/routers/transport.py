from datetime import date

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
