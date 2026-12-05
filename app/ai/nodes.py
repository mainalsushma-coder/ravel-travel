"""Planning nodes for the Ravel itinerary workflow."""

import json
from datetime import date, datetime
from typing import Any

from pydantic import ValidationError

from app.ai.llm import create_gemini_model
from app.ai.state import RavelGraphState
from app.schemas.itinerary import GeneratedItinerary
from app.services import destination_service, weather_service


_PREFERENCE_FIELDS = (
    "travel_style", "interests", "food_preference",
    "accommodation_preference", "transport_preference", "travel_pace",
)


def _clean(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, str):
        value = value.strip()
        return value or None
    if isinstance(value, dict):
        return {str(key): _clean(item) for key, item in value.items() if item is not None}
    if isinstance(value, (list, tuple, set)):
        return [cleaned for item in value if (cleaned := _clean(item)) is not None]
    if isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return str(value)


def preference_analyzer(state: RavelGraphState) -> dict[str, Any]:
    """Normalize known preferences and collect trip/request constraints."""
    preferences = state.get("traveller_preferences") or {}
    if not isinstance(preferences, dict):
        preferences = {}
    normalized = {name: _clean(preferences.get(name)) for name in _PREFERENCE_FIELDS}
    trip = state.get("trip_details") or {}
    if not isinstance(trip, dict):
        trip = {}
    constraints = {
        "preferences": normalized,
        "trip": {key: _clean(trip.get(key)) for key in (
            "starting_city", "destination", "start_date", "end_date",
            "budget", "travellers",
        ) if trip.get(key) is not None},
        "user_request": _clean(state.get("user_request")),
        "intent": state.get("intent"),
    }
    if state.get("intent") == "REPLAN":
        constraints["existing_itinerary_context"] = _clean(state.get("current_itinerary"))
    return {"planning_constraints": constraints, "workflow_status": "planning" if state.get("intent") == "PLAN" else "replanning"}


async def destination_researcher(state: RavelGraphState) -> dict[str, Any]:
    """Fetch destination coordinates, attractions, and weather with partial failure support."""
    trip = state.get("trip_details") or {}
    trip = trip if isinstance(trip, dict) else {}
    destination = trip.get("destination")
    errors = list(state.get("research_errors") or [])
    if not destination:
        errors.append("Destination coordinates unavailable: trip destination is missing")
        return {"research_errors": errors, "destination_context": {}, "weather_context": {}, "workflow_status": "research_incomplete"}
    try:
        coordinates = await destination_service.get_destination_coordinates(str(destination))
    except Exception as exc:
        errors.append(f"Destination coordinate lookup failed: {exc}")
        return {"research_errors": errors, "destination_context": {}, "weather_context": {}, "workflow_status": "research_incomplete"}
    if not isinstance(coordinates, dict) or coordinates.get("latitude") is None or coordinates.get("longitude") is None:
        errors.append("Destination coordinate lookup failed: response contained no coordinates")
        return {"research_errors": errors, "destination_context": {}, "weather_context": {}, "workflow_status": "research_incomplete"}
    research: dict[str, Any] = {"coordinates": coordinates}
    lat, lon = coordinates["latitude"], coordinates["longitude"]
    try:
        research["places"] = await destination_service.get_destination_places(lat, lon)
    except Exception as exc:
        errors.append(f"Attraction lookup failed: {exc}")
    try:
        research["weather"] = await weather_service.get_weather(lat, lon)
    except Exception as exc:
        errors.append(f"Weather lookup failed: {exc}")
    return {"destination_context": research, "weather_context": research.get("weather", {}), "research_errors": errors}


def _date_value(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None
    return None


def _expected_days(trip: dict[str, Any]) -> int:
    start = _date_value(trip.get("start_date"))
    end = _date_value(trip.get("end_date"))
    if not start or not end or end < start:
        raise ValueError("Trip start_date and end_date must define a valid date range")
    return (end - start).days + 1


def _validate_itinerary(value: Any, trip: dict[str, Any]) -> dict[str, Any]:
    if isinstance(value, GeneratedItinerary):
        itinerary = value
    elif isinstance(value, str):
        itinerary = GeneratedItinerary.model_validate(json.loads(value))
    elif isinstance(value, dict):
        itinerary = GeneratedItinerary.model_validate(value)
    elif hasattr(value, "model_dump"):
        itinerary = GeneratedItinerary.model_validate(value.model_dump())
    else:
        raise ValueError("Model returned an unsupported itinerary response")
    expected = _expected_days(trip)
    if len(itinerary.days) != expected:
        raise ValueError(f"Expected {expected} days, but model generated {len(itinerary.days)} days")
    for number, day in enumerate(itinerary.days, start=1):
        if day.day_number != number:
            raise ValueError("Day numbers must be sequential starting from 1")
    return itinerary.model_dump(mode="json")


def _build_prompt(state: RavelGraphState) -> str:
    context = {
        "trip_details": state.get("trip_details") or {},
        "planning_constraints": state.get("planning_constraints") or {},
        "destination_context": state.get("destination_context") or {},
        "weather_context": state.get("weather_context") or {},
        "research_errors": state.get("research_errors") or [],
        "intent": state.get("intent"),
    }
    return (
        "Create a practical day-by-day travel itinerary using only supplied research facts. "
        "Do not invent attraction or weather research; if research is missing, use general "
        "planning guidance without claiming it was researched. For REPLAN, revise the read-only "
        "existing itinerary context according to the request. Return exactly one day per date, "
        "numbered sequentially from 1. Output the GeneratedItinerary schema.\n\n"
        + json.dumps(context, ensure_ascii=False, default=str)
    )


async def itinerary_planner(state: RavelGraphState) -> dict[str, Any]:
    """Generate and validate a proposal without persisting or mutating current itinerary."""
    trip = state.get("trip_details") or {}
    trip = trip if isinstance(trip, dict) else {}
    try:
        expected = _expected_days(trip)
        model = create_gemini_model(temperature=0.4)
        structured = model.with_structured_output(GeneratedItinerary)
        result = await structured.ainvoke(_build_prompt(state))
        proposal = _validate_itinerary(result, trip)
        if len(proposal["days"]) != expected:
            raise ValueError("Generated day count does not match trip date range")
        return {"proposed_itinerary": proposal, "workflow_status": "replanned" if state.get("intent") == "REPLAN" else "completed"}
    except Exception as exc:
        message = f"Itinerary generation failed: {exc}"
        return {"proposed_itinerary": None, "validation_errors": list(state.get("validation_errors") or []) + [message], "workflow_status": "generation_failed"}

