
import json

from sqlalchemy.orm import Session
from pydantic import ValidationError

from app.models import Itinerary
from app.schemas.itinerary import GeneratedItinerary


# Step 13: Build Gemini itinerary prompt
def build_itinerary_prompt(trip, preferences):
    if preferences is None:
        from app.models import TravellerPreference
        preferences = TravellerPreference()

    interests = preferences.interests or []

    prompt = f"""
Generate a detailed day-wise travel itinerary.

TRIP DETAILS:
Destination: {trip.destination}
Start Date: {trip.start_date}
End Date: {trip.end_date}
Budget: INR {trip.budget} (total for the trip)
Number of Travellers: {trip.travellers}

TRAVELLER PREFERENCES:
Travel Style: {preferences.travel_style}
Interests: {", ".join(interests)}
Accommodation: {preferences.accommodation_preference}
Transport: {preferences.transport_preference}
Food: {preferences.food_preference}
Travel Pace: {preferences.travel_pace}

REQUIREMENTS:
1. Generate exactly one itinerary entry per travel day.
2. Start numbering from day 1.
3. Consider the travel budget.
4. Match activities to traveller interests.
5. Respect food and transport preferences.
6. Consider the travel pace.
7. Avoid unrealistic travel schedules.
8. Return valid JSON only.
9. Do not include Markdown code fences.
10. Include realistic activities for the destination.

REQUIRED JSON FORMAT:
{{
    "days": [
        {{
            "day_number": 1,
            "title": "Day title",
            "description": "Day description",
            "activities": [
                "Activity 1",
                "Activity 2"
            ]
        }}
    ]
}}
"""

    return prompt


# Step 14: Validate Gemini response
def validate_generated_itinerary(response_data, trip):

    try:

        # Case 1: Complete Gemini API response
        if isinstance(response_data, dict) and "candidates" in response_data:

            candidates = response_data.get("candidates", [])

            if not candidates:
                raise ValueError("Gemini returned no candidates")

            parts = (
                candidates[0]
                .get("content", {})
                .get("parts", [])
            )

            if not parts or "text" not in parts[0]:
                raise ValueError("Gemini returned no generated text")

            data = json.loads(parts[0]["text"])

        # Case 2: Already decoded itinerary dictionary
        elif isinstance(response_data, dict):

            data = response_data

        # Case 3: JSON string
        elif isinstance(response_data, str):

            data = json.loads(response_data)

        else:

            raise ValueError("Unsupported Gemini response format")

        # Validate using Pydantic
        itinerary = GeneratedItinerary.model_validate(data)

        # Calculate expected number of travel days
        expected_days = (
            trip.end_date - trip.start_date
        ).days + 1

        if expected_days <= 0:
            raise ValueError("Invalid trip date range")

        if len(itinerary.days) != expected_days:

            raise ValueError(
                f"Expected {expected_days} days, "
                f"but Gemini generated {len(itinerary.days)} days"
            )

        # Validate sequential day numbering
        for index, day in enumerate(itinerary.days, start=1):

            if day.day_number != index:

                raise ValueError(
                    "Day numbers must be sequential starting from 1"
                )

        return itinerary

    except (
        json.JSONDecodeError,
        ValidationError,
        ValueError,
        KeyError,
        IndexError,
        TypeError
    ) as error:

        raise ValueError(
            f"Invalid Gemini itinerary response: {error}"
        ) from error


# Step 15: Replace existing itinerary safely
def replace_existing_itinerary(
    db: Session,
    trip,
    generated_itinerary
):

    try:

        # Delete existing itinerary entries
        db.query(Itinerary).filter(
            Itinerary.trip_id == trip.id
        ).delete(synchronize_session=False)

        # Insert newly generated itinerary entries
        for day in generated_itinerary.days:

            new_itinerary = Itinerary(
                trip_id=trip.id,
                day_number=day.day_number,
                title=day.title,
                description=day.description,
                activities="\n".join(day.activities)
            )

            db.add(new_itinerary)

        # Commit all changes together
        db.commit()

        # Retrieve saved itinerary
        return db.query(Itinerary).filter(
            Itinerary.trip_id == trip.id
        ).order_by(
            Itinerary.day_number
        ).all()

    except Exception:

        # Roll back if database insertion fails
        db.rollback()
        raise
