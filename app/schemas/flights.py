from datetime import date, datetime

from pydantic import BaseModel, Field, model_validator


class FlightSearchRequest(BaseModel):
    departure_id: str = Field(min_length=1, max_length=8)
    arrival_id: str = Field(min_length=1, max_length=8)
    outbound_date: date
    return_date: date | None = None
    adults: int = Field(default=1, ge=1, le=9)

    @model_validator(mode="after")
    def validate_route_dates(self):
        if not self.departure_id.strip() or not self.arrival_id.strip():
            raise ValueError("Airport identifiers must not be blank")
        if self.return_date and self.return_date < self.outbound_date:
            raise ValueError("return_date must not be before outbound_date")
        return self


class FlightAirport(BaseModel):
    name: str | None = None
    code: str | None = None
    timestamp: str | None = None


class FlightSegment(BaseModel):
    airline: str | None = None
    flight_number: str | None = None
    departure: FlightAirport
    arrival: FlightAirport
    duration_minutes: int | None = None


class FlightOption(BaseModel):
    airline: str | None = None
    airline_logo: str | None = None
    segments: list[FlightSegment]
    total_duration_minutes: int | None = None
    stops: int | None = None
    price: float | None = None
    currency: str = "INR"
    travel_class: str | None = None
    booking_token: str | None = None


class FlightSearchResponse(BaseModel):
    status: str
    source: str = "SerpAPI Google Flights"
    retrieved_at: datetime
    results: list[FlightOption] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
