
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Itinerary, Trip, User
from app.schemas.itinerary import (
    ItineraryCreate,
    ItineraryResponse,
    ItineraryGenerateRequest,
    GeneratedItinerary,
)
from app.security import get_current_user
from app.ai.graph import graph
from app.services.itinerary_service import replace_existing_itinerary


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
    request: ItineraryGenerateRequest | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # 1. Verify trip ownership
    trip = get_user_trip(trip_id, db, current_user)

    # 2. Get traveller preferences from the authenticated user's relationship.
    preferences = current_user.preferences

    request = request or ItineraryGenerateRequest()
    instruction = (request.user_request or "").strip()
    intent_prompt = (
        f"Plan a trip to {trip.destination}"
        if request.intent == "PLAN"
        else f"Modify my itinerary for {trip.destination}"
    )
    user_request = f"{intent_prompt}. {instruction}" if instruction else intent_prompt

    graph_state = {
        "user_request": user_request,
        "user_id": current_user.id,
        "trip_id": trip.id,
        "trip_details": {
            "starting_city": trip.starting_city,
            "destination": trip.destination,
            "start_date": trip.start_date.isoformat(),
            "end_date": trip.end_date.isoformat(),
            "budget": trip.budget,
            "travellers": trip.travellers,
        },
        "traveller_preferences": _preferences_state(preferences),
    }

    if request.intent == "REPLAN":
        existing = db.query(Itinerary).filter(
            Itinerary.trip_id == trip.id
        ).order_by(Itinerary.day_number).all()
        graph_state["current_itinerary"] = {
            "days": [
                {
                    "day_number": row.day_number,
                    "title": row.title,
                    "description": row.description,
                    "activities": row.activities.splitlines() if row.activities else [],
                }
                for row in existing
            ]
        }

    try:
        result = await graph.ainvoke(graph_state)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"AI workflow failed: {exc}") from exc

    status = result.get("workflow_status")
    if result.get("intent") != request.intent:
        raise HTTPException(
            status_code=400,
            detail="user_request conflicts with the requested itinerary intent",
        )
    if status == "research_incomplete":
        raise HTTPException(status_code=502, detail="Destination research is incomplete")
    if status == "generation_failed":
        raise HTTPException(status_code=502, detail="Itinerary generation failed")
    if status == "validation_failed":
        raise HTTPException(status_code=502, detail="Generated itinerary failed validation")
    if status == "invalid_input":
        raise HTTPException(status_code=400, detail="Invalid itinerary request")
    if status not in ("completed", "replanned"):
        raise HTTPException(status_code=502, detail="AI workflow did not complete successfully")

    try:
        generated_itinerary = GeneratedItinerary.model_validate(
            result.get("proposed_itinerary")
        )
        expected_days = (trip.end_date - trip.start_date).days + 1
        if expected_days <= 0 or len(generated_itinerary.days) != expected_days:
            raise ValueError("Generated itinerary day count does not match trip dates")
        for number, day in enumerate(generated_itinerary.days, start=1):
            if day.day_number != number or not day.title.strip() or not any(
                activity.strip() for activity in day.activities
            ):
                raise ValueError("Generated itinerary contains invalid day content")
    except Exception as exc:
        raise HTTPException(status_code=502, detail="AI workflow returned an invalid itinerary") from exc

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


def _preferences_state(preferences):
    if preferences is None:
        return {}
    return {
        "travel_style": preferences.travel_style,
        "interests": preferences.interests,
        "accommodation_preference": preferences.accommodation_preference,
        "transport_preference": preferences.transport_preference,
        "food_preference": preferences.food_preference,
        "travel_pace": preferences.travel_pace,
    }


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
