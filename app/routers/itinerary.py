
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
import httpx

from app.database import get_db
from app.models import Itinerary, Trip, User
from app.schemas.itinerary import (
    ItineraryCreate,
    ItineraryResponse
)
from app.security import get_current_user

from app.services.itinerary_service import (
    build_itinerary_prompt,
    validate_generated_itinerary,
    replace_existing_itinerary
)
from app.services.gemini_service import generate_itinerary


router = APIRouter(
    prefix="/trips/{trip_id}/itineraries",
    tags=["Itinerary"]
)


# Verify that the trip belongs to the logged-in user
def get_user_trip(
    trip_id: str,
    db: Session,
    current_user: User
):
    trip = db.query(Trip).filter(
        Trip.id == trip_id,
        Trip.user_id == current_user.id
    ).first()

    if not trip:
        raise HTTPException(
            status_code=404,
            detail="Trip not found"
        )

    return trip


# Generate AI itinerary
@router.post("/generate", response_model=list[ItineraryResponse])
async def generate_ai_itinerary(
    trip_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # 1. Verify trip ownership
    trip = get_user_trip(trip_id, db, current_user)

    # 2. Get traveller preferences
    preferences = current_user.preferences

    # 3. Build Gemini prompt
    prompt = build_itinerary_prompt(
        trip,
        preferences
    )

    # 4. Generate and validate itinerary
    try:
        response_text = await generate_itinerary(prompt)

        generated_itinerary = validate_generated_itinerary(
            response_text,
            trip
        )

    except ValueError as e:
        raise HTTPException(
            status_code=502,
            detail=str(e)
        )

    except httpx.HTTPError:
        raise HTTPException(
            status_code=502,
            detail="Failed to communicate with Gemini API"
        )

    # 5. Replace existing itinerary after successful validation
    try:
        saved_itinerary = replace_existing_itinerary(
            db,
            trip,
            generated_itinerary
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Failed to save generated itinerary"
        )

    return saved_itinerary


# Create itinerary
@router.post("/", response_model=ItineraryResponse)
def create_itinerary(
    trip_id: str,
    itinerary: ItineraryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    get_user_trip(trip_id, db, current_user)

    new_itinerary = Itinerary(
        trip_id=trip_id,
        day_number=itinerary.day_number,
        title=itinerary.title,
        description=itinerary.description,
        activities=itinerary.activities
    )

    db.add(new_itinerary)
    db.commit()
    db.refresh(new_itinerary)

    return new_itinerary


# Get all itineraries for a trip
@router.get("/", response_model=list[ItineraryResponse])
def get_itineraries(
    trip_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    get_user_trip(trip_id, db, current_user)

    return db.query(Itinerary).filter(
        Itinerary.trip_id == trip_id
    ).order_by(Itinerary.day_number).all()


# Get one itinerary
@router.get("/{itinerary_id}", response_model=ItineraryResponse)
def get_itinerary(
    trip_id: str,
    itinerary_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    get_user_trip(trip_id, db, current_user)

    itinerary = db.query(Itinerary).filter(
        Itinerary.id == itinerary_id,
        Itinerary.trip_id == trip_id
    ).first()

    if not itinerary:
        raise HTTPException(
            status_code=404,
            detail="Itinerary not found"
        )

    return itinerary


# Update itinerary
@router.put("/{itinerary_id}", response_model=ItineraryResponse)
def update_itinerary(
    trip_id: str,
    itinerary_id: str,
    updated_data: ItineraryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    get_user_trip(trip_id, db, current_user)

    itinerary = db.query(Itinerary).filter(
        Itinerary.id == itinerary_id,
        Itinerary.trip_id == trip_id
    ).first()

    if not itinerary:
        raise HTTPException(
            status_code=404,
            detail="Itinerary not found"
        )

    itinerary.day_number = updated_data.day_number
    itinerary.title = updated_data.title
    itinerary.description = updated_data.description
    itinerary.activities = updated_data.activities

    db.commit()
    db.refresh(itinerary)

    return itinerary


# Delete itinerary
@router.delete("/{itinerary_id}")
def delete_itinerary(
    trip_id: str,
    itinerary_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    get_user_trip(trip_id, db, current_user)

    itinerary = db.query(Itinerary).filter(
        Itinerary.id == itinerary_id,
        Itinerary.trip_id == trip_id
    ).first()

    if not itinerary:
        raise HTTPException(
            status_code=404,
            detail="Itinerary not found"
        )

    db.delete(itinerary)
    db.commit()

    return {"message": "Itinerary deleted successfully"}
