
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict


class ItineraryGenerateRequest(BaseModel):
    intent: Literal["PLAN", "REPLAN"] = "PLAN"
    user_request: Optional[str] = None


class ItineraryCreate(BaseModel):
    day_number: int
    title: str
    description: Optional[str] = None
    activities: Optional[str] = None


class ItineraryResponse(BaseModel):
    id: str
    trip_id: str
    day_number: int
    title: str
    description: Optional[str] = None
    activities: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class GeneratedDay(BaseModel):
    day_number: int
    title: str
    description: Optional[str] = None
    activities: list[str]


class GeneratedItinerary(BaseModel):
    days: list[GeneratedDay]
