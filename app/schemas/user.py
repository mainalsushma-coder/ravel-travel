
from pydantic import BaseModel, EmailStr, Field


# User Registration Schema
class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8)


# User Response Schema
class UserResponse(BaseModel):
    id: str
    name: str
    email: EmailStr

    class Config:
        from_attributes = True


# User Profile Update Schema
class UserProfileUpdate(BaseModel):
    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=100
    )

    email: EmailStr | None = None

    class Config:
        extra = "forbid"


# User Login Schema
class UserLogin(BaseModel):
    email: EmailStr
    password: str


# Token Response Schema
class TokenResponse(BaseModel):
    access_token: str
    token_type: str


# Traveller Preference Update Schema
class TravellerPreferenceUpdate(BaseModel):
    travel_style: str | None = None

    interests: list[str] | None = None

    accommodation_preference: str | None = None

    transport_preference: str | None = None

    food_preference: str | None = None

    travel_pace: str | None = None


# Traveller Preference Response Schema
class TravellerPreferenceResponse(BaseModel):
    id: str
    user_id: str
    travel_style: str | None = None
    interests: list[str] | None = None
    accommodation_preference: str | None = None
    transport_preference: str | None = None
    food_preference: str | None = None
    travel_pace: str | None = None

    class Config:
        from_attributes = True

# Traveller Preference Update Schema
class TravellerPreferenceUpdate(BaseModel):
    travel_style: str | None = None
    interests: list[str] | None = None
    accommodation_preference: str | None = None
    transport_preference: str | None = None
    food_preference: str | None = None
    travel_pace: str | None = None


# Traveller Preference Response Schema
class TravellerPreferenceResponse(BaseModel):
    id: str
    user_id: str
    travel_style: str | None = None
    interests: list[str] | None = None
    accommodation_preference: str | None = None
    transport_preference: str | None = None
    food_preference: str | None = None
    travel_pace: str | None = None

    class Config:
        from_attributes = True
