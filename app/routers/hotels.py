from fastapi import APIRouter, HTTPException, Query

from app.schemas.hotels import HotelSearchResponse
from app.services import accommodation_service


router = APIRouter(prefix="/api/hotels", tags=["Hotels"])


@router.get("/search", response_model=HotelSearchResponse)
async def hotel_search(
    destination: str = Query(min_length=1, max_length=200),
    check_in_date: str = Query(alias="check_in", pattern=r"^\d{4}-\d{2}-\d{2}$"),
    check_out_date: str = Query(alias="check_out", pattern=r"^\d{4}-\d{2}-\d{2}$"),
    adults: int = Query(default=2, ge=1, le=20),
):
    from datetime import date

    try:
        check_in = date.fromisoformat(check_in_date)
        check_out = date.fromisoformat(check_out_date)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Dates must be valid ISO dates (YYYY-MM-DD).") from exc
    if check_out <= check_in:
        raise HTTPException(status_code=422, detail="check_out must be after check_in.")
    try:
        results = await accommodation_service.search_hotels(
            destination.strip(), check_in.isoformat(), check_out.isoformat(), adults, "INR"
        )
    except accommodation_service.HotelSearchError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return HotelSearchResponse(results=results)
