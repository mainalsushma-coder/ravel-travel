
from datetime import date
from pydantic import BaseModel, Field, model_validator


class TripCreate(BaseModel):
    starting_city: str = Field(min_length=2, max_length=100)
    destination: str = Field(min_length=2, max_length=100)
    start_date: date
    end_date: date
    budget: float = Field(gt=0)
    travellers: int = Field(ge=1, le=20)

    @model_validator(mode="after")
    def validate_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("End date cannot be before start date")
        return self


class TripResponse(TripCreate):
    starting_city: str | None = None
    id: str
