from typing import Literal

from pydantic import BaseModel


class TrainSearchResult(BaseModel):
    train_number: str | None = None
    train_name: str | None = None
    departure_station: str | None = None
    departure_time: str | None = None
    arrival_station: str | None = None
    arrival_time: str | None = None
    duration_minutes: int | None = None
    running_days: list[str] = []
    distance_km: float | None = None
    estimated_fare: float | None = None
    fare_currency: str | None = None
    classes: list[str] | None = None
    availability: str | None = None


class TrainSearchResponse(BaseModel):
    status: Literal["results", "no_results"]
    source: str
    results: list[TrainSearchResult]
    limitations: list[str]
