"""Shared state shape for Ravel's AI workflow graph."""

from typing import Any, Literal, TypedDict


class RavelGraphState(TypedDict, total=False):
    user_request: str
    intent: Literal["PLAN", "REPLAN", "INVALID"]
    user_id: str
    trip_id: str
    trip_details: dict[str, Any]
    traveller_preferences: dict[str, Any]
    destination_context: dict[str, Any]
    weather_context: dict[str, Any]
    current_itinerary: dict[str, Any]
    proposed_itinerary: dict[str, Any] | None
    planning_constraints: dict[str, Any]
    research_errors: list[str]
    budget_analysis: dict[str, Any]
    validation_errors: list[str]
    validation_warnings: list[str]
    workflow_status: str
