
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Trip, User
from app.schemas.trip import TripCreate, TripResponse
from app.security import get_current_user


router = APIRouter(
    prefix="/api/trips",
    tags=["Trips"]
)


# Create a trip for the logged-in user
@router.post("", response_model=TripResponse, status_code=201)
def create_trip(
    trip: TripCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    new_trip = Trip(
        **trip.model_dump(),
        user_id=current_user.id
    )

    db.add(new_trip)
    db.commit()
    db.refresh(new_trip)

    return new_trip


# Get all trips belonging to the logged-in user
@router.get("", response_model=list[TripResponse])
def get_all_trips(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    return db.query(Trip).filter(
        Trip.user_id == current_user.id
    ).all()


# Get one trip belonging to the logged-in user
@router.get("/{trip_id}", response_model=TripResponse)
def get_trip(
    trip_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    trip = db.query(Trip).filter(
        Trip.id == trip_id,
        Trip.user_id == current_user.id
    ).first()

    if trip is None:
        raise HTTPException(status_code=404, detail="Trip not found")

    return trip


# Update a user's own trip
@router.put("/{trip_id}", response_model=TripResponse)
def update_trip(
    trip_id: str,
    trip_data: TripCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    trip = db.query(Trip).filter(
        Trip.id == trip_id,
        Trip.user_id == current_user.id
    ).first()

    if trip is None:
        raise HTTPException(status_code=404, detail="Trip not found")

    for key, value in trip_data.model_dump().items():
        setattr(trip, key, value)

    db.commit()
    db.refresh(trip)

    return trip


# Delete a user's own trip
@router.delete("/{trip_id}")
def delete_trip(
    trip_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    trip = db.query(Trip).filter(
        Trip.id == trip_id,
        Trip.user_id == current_user.id
    ).first()

    if trip is None:
        raise HTTPException(status_code=404, detail="Trip not found")

    db.delete(trip)
    db.commit()

    return {"message": "Trip deleted successfully"}
