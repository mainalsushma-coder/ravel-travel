
import uuid

from sqlalchemy import (
    Column,
    String,
    Date,
    Float,
    Integer,
    ForeignKey,
    Text,
    UniqueConstraint,
    JSON
)
from sqlalchemy.orm import relationship

from app.database import Base


# User Model
class User(Base):

    __tablename__ = "users"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    name = Column(String(100), nullable=False)

    email = Column(
        String(255),
        unique=True,
        nullable=False,
        index=True
    )

    hashed_password = Column(String(255), nullable=False)

    trips = relationship(
        "Trip",
        back_populates="user",
        cascade="all, delete-orphan"
    )

    preferences = relationship(
        "TravellerPreference",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan"
    )


# Trip Model
class Trip(Base):

    __tablename__ = "trips"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    user_id = Column(
        String,
        ForeignKey("users.id"),
        nullable=False
    )

    starting_city = Column(String(100), nullable=True)

    destination = Column(String(100), nullable=False)

    start_date = Column(Date, nullable=False)

    end_date = Column(Date, nullable=False)

    budget = Column(Float, nullable=False)

    travellers = Column(Integer, nullable=False)

    user = relationship(
        "User",
        back_populates="trips"
    )

    itineraries = relationship(
        "Itinerary",
        back_populates="trip",
        cascade="all, delete-orphan"
    )


# Itinerary Model
class Itinerary(Base):

    __tablename__ = "itineraries"

    __table_args__ = (
        UniqueConstraint(
            "trip_id",
            "day_number",
            name="uq_trip_day"
        ),
    )

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    trip_id = Column(
        String,
        ForeignKey("trips.id"),
        nullable=False
    )

    day_number = Column(Integer, nullable=False)

    title = Column(String(200), nullable=False)

    description = Column(Text, nullable=True)

    activities = Column(Text, nullable=True)

    trip = relationship(
        "Trip",
        back_populates="itineraries"
    )


# Traveller Preference Model
class TravellerPreference(Base):

    __tablename__ = "traveller_preferences"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    user_id = Column(
        String,
        ForeignKey("users.id"),
        unique=True,
        nullable=False
    )

    travel_style = Column(String(100), nullable=True)

    interests = Column(JSON, nullable=True)

    accommodation_preference = Column(
        String(100),
        nullable=True
    )

    transport_preference = Column(
        String(100),
        nullable=True
    )

    food_preference = Column(
        String(100),
        nullable=True
    )

    travel_pace = Column(String(100), nullable=True)

    user = relationship(
        "User",
        back_populates="preferences"
    )
