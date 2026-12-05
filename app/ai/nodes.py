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


def budget_analyzer(state: RavelGraphState) -> dict[str, Any]:
    """Calculate deterministic budget metrics without asserting unknown prices."""
    trip = state.get("trip_details")
    trip = trip if isinstance(trip, dict) else {}
    raw_budget = trip.get("budget")
    budget = raw_budget if isinstance(raw_budget, (int, float)) and not isinstance(raw_budget, bool) and raw_budget > 0 else None
    raw_travellers = trip.get("travellers")
    travellers = raw_travellers if isinstance(raw_travellers, int) and not isinstance(raw_travellers, bool) and 1 <= raw_travellers <= 20 else None
    start, end = _date_value(trip.get("start_date")), _date_value(trip.get("end_date"))
    trip_days = (end - start).days + 1 if start and end and end >= start else None
    preferences = state.get("traveller_preferences")
    preferences = {name: _clean(value) for name, value in preferences.items()} if isinstance(preferences, dict) else {}
    context = state.get("destination_context")
    context = _clean(context) if isinstance(context, dict) else {}
    allocation = {
        "budget_per_traveller": budget / travellers if budget is not None and travellers is not None else None,
        "budget_per_traveller_per_day": budget / (travellers * trip_days) if budget is not None and travellers is not None and trip_days is not None else None,
    }
    missing = []
    if budget is None: missing.append("valid positive total trip budget")
    if travellers is None: missing.append("valid traveller count (integer 1-20)")
    if start is None or end is None: missing.append("valid start and end dates")
    elif trip_days is None: missing.append("end date on or after start date")
    categories = {name: {"estimated_cost": None, "pricing_available": False} for name in (
        "accommodation", "transport", "food", "attractions")}
    return {"budget_analysis": {
        "input_budget": budget, "currency": "INR", "budget_interpretation": "total_trip_budget",
        "travellers": travellers, "trip_days": trip_days, "allocation_metrics": allocation,
        "estimated_total": None, "remaining_budget": None, "categories": categories,
        "evidence": {"destination_context_available": bool(context), "destination_context": context,
                     "normalized_preferences": preferences,
                     "pricing_sources": "No reliable pricing data is available; destination and weather context are not pricing evidence."},
        "missing_data": missing, "assessment_status": "insufficient_data" if missing else "pricing_unavailable",
    }}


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
        "budget_analysis": state.get("budget_analysis") or {},
        "research_errors": state.get("research_errors") or [],
        "intent": state.get("intent"),
    }
    return (
        "Create a practical day-by-day travel itinerary using only supplied research facts. "
        "Do not invent attraction or weather research; if research is missing, use general "
        "planning guidance without claiming it was researched. The budget is the total trip "
        "budget in INR. Allocation metrics are mathematical allocations, not actual cost estimates. "
        "No accommodation, transport, food, or attraction prices are currently available. Never "
        "invent prices or claim the itinerary is within budget. Do not claim an estimated total "
        "or remaining budget. Respect traveller preferences and existing trip constraints. "
        "For REPLAN, revise the read-only existing itinerary context according to the request. Return exactly one day per date, "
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


def itinerary_validator(state: RavelGraphState) -> dict[str, Any]:
    """Validate a generated proposal and report research/pricing gaps as warnings."""
    status = state.get("workflow_status")
    errors = list(state.get("validation_errors") or [])
    warnings: list[str] = []
    proposal = state.get("proposed_itinerary")
    trip = state.get("trip_details")
    trip = trip if isinstance(trip, dict) else {}
    days = None

    if proposal is None:
        if status != "generation_failed":
            errors.append("Proposed itinerary is missing")
    else:
        try:
            normalized = _validate_itinerary(proposal, trip)
            days = normalized["days"]
        except (ValidationError, ValueError, TypeError, json.JSONDecodeError) as exc:
            errors.append(f"Proposed itinerary is invalid: {exc}")

    if days is not None:
        for index, day in enumerate(days, start=1):
            if not isinstance(day.get("title"), str) or not day["title"].strip():
                errors.append(f"Day {index} has a missing or blank title")
            activities = day.get("activities")
            usable = [item for item in activities if isinstance(item, str) and item.strip()] if isinstance(activities, list) else []
            if not usable:
                errors.append(f"Day {index} has no usable activities")
            elif len(usable) != len(activities):
                warnings.append(f"Day {index} contains blank activity entries")

    destination = state.get("destination_context")
    destination = destination if isinstance(destination, dict) else {}
    places = destination.get("places")
    if not isinstance(places, list) or not places:
        warnings.append("Attraction research is missing or contains no results")
    weather = state.get("weather_context")
    if not isinstance(weather, dict) or not weather:
        warnings.append("Weather information is missing")
    budget = state.get("budget_analysis")
    categories = budget.get("categories", {}) if isinstance(budget, dict) else {}
    for key, label in (("accommodation", "accommodation"), ("transport", "transport"),
                       ("food", "food"), ("attractions", "attraction ticket")):
        category = categories.get(key, {}) if isinstance(categories, dict) else {}
        if not isinstance(category, dict) or not category.get("pricing_available"):
            warnings.append(f"{label.capitalize()} pricing is unavailable")

    # Keep messages deterministic while avoiding duplicate additions on repeated validation.
    errors = list(dict.fromkeys(errors))
    output: dict[str, Any] = {"validation_errors": errors, "validation_warnings": warnings}
    if status == "generation_failed":
        output["workflow_status"] = status
    elif errors:
        output["workflow_status"] = "validation_failed"
    else:
        output["workflow_status"] = status
    return output

