from datetime import date

from pydantic import BaseModel, Field, model_validator


class HotelSearchRequest(BaseModel):
    destination: str = Field(min_length=1, max_length=200)
    check_in_date: date
    check_out_date: date
    adults: int = Field(default=2, ge=1, le=20)
    currency: str = Field(default="INR", pattern="^INR$")

    @model_validator(mode="after")
    def check_date_order(self):
        if self.check_out_date <= self.check_in_date:
            raise ValueError("check_out_date must be after check_in_date")
        return self


class HotelResult(BaseModel):
    name: str
    location: str | None = None
    rating: float | None = None
    review_count: int | None = None
    price_per_night: str | None = None
    total_price: str | None = None
    thumbnail: str | None = None
    booking_link: str | None = None


class HotelSearchResponse(BaseModel):
    source: str = "SerpAPI Google Hotels"
    results: list[HotelResult]
    limitations: list[str] = Field(default_factory=list)
