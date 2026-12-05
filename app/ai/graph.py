"""Compiled LangGraph workflow with deterministic intent routing."""

import re
from typing import Literal

from langgraph.graph import END, START, StateGraph

from app.ai.state import RavelGraphState
from app.ai.nodes import preference_analyzer, destination_researcher, budget_analyzer, itinerary_planner, itinerary_validator


Intent = Literal["PLAN", "REPLAN", "INVALID"]

_REPLAN_REQUEST = re.compile(
    r"\b(?:please\s+)?(?:replan|modify|change|revise|adjust|update|replace|reschedule)\b"
    r"[\s\S]{0,100}\b(?:itinerary|trip|travel plan|schedule|plans?)\b|"
    r"\b(?:itinerary|trip|travel plan|schedule|plans?)\b[\s\S]{0,100}\b"
    r"(?:replan|modify|change|revise|adjust|update|replace|reschedule)\b|"
    r"\b(?:cancel|cancellation|delay|delayed|missed|disruption)\b"
    r"[\s\S]{0,100}\b(?:itinerary|trip|flight|travel|plans?)\b",
    re.IGNORECASE,
)
_PLAN_REQUEST = re.compile(
    r"\b(?:plan|create|build|design|organize|arrange|make)\b"
    r"[\s\S]{0,100}\b(?:new\s+)?(?:trip|itinerary|vacation|holiday|travel plan)\b|"
    r"\b(?:new\s+)?(?:trip|itinerary|vacation|holiday|travel plan)\b"
    r"[\s\S]{0,100}\b(?:plan|create|build|design|organize|arrange)\b",
    re.IGNORECASE,
)


def initialize_workflow(state: RavelGraphState) -> dict[str, str]:
    """Reset execution-scoped fields while preserving the user's trip inputs."""
    return {"workflow_status": "initialized", "proposed_itinerary": None,
            "validation_errors": [], "validation_warnings": [], "research_errors": [], "destination_context": {},
            "weather_context": {}, "planning_constraints": {}, "budget_analysis": {}}


def route_research(state: RavelGraphState) -> Literal["budget_analyzer", "END"]:
    """Only generate an itinerary after destination coordinates were found."""
    if state.get("workflow_status") == "research_incomplete":
        return "END"
    return "budget_analyzer"


def classify_intent(state: RavelGraphState) -> dict[str, object]:
    """Classify a request deterministically, recording invalid input explicitly."""
    request = state.get("user_request")
    if not isinstance(request, str) or not request.strip():
        return {"intent": "INVALID", "workflow_status": "invalid_input"}

    if _REPLAN_REQUEST.search(request):
        return {"intent": "REPLAN"}
    if _PLAN_REQUEST.search(request):
        return {"intent": "PLAN"}
    return {"intent": "INVALID", "workflow_status": "invalid_input"}


def route_intent(state: RavelGraphState) -> Intent | Literal["INVALID"]:
    """Select a workflow branch, with a safe invalid-input fallback."""
    if state.get("workflow_status") == "invalid_input":
        return "INVALID"
    intent = state.get("intent")
    if intent in ("PLAN", "REPLAN"):
        return intent
    return "INVALID"


def invalid_input_workflow(state: RavelGraphState) -> dict[str, str]:
    """Mark requests that cannot be classified as invalid."""
    return {"workflow_status": "invalid_input"}


def build_graph():
    """Build and compile the supervisor graph with conditional routing."""
    builder = StateGraph(RavelGraphState)
    builder.add_node("initialize", initialize_workflow)
    builder.add_node("supervisor", classify_intent)
    builder.add_node("preference_analyzer", preference_analyzer)
    builder.add_node("destination_researcher", destination_researcher)
    builder.add_node("budget_analyzer", budget_analyzer)
    builder.add_node("itinerary_planner", itinerary_planner)
    builder.add_node("itinerary_validator", itinerary_validator)
    builder.add_node("invalid_input", invalid_input_workflow)
    builder.add_edge(START, "initialize")
    builder.add_edge("initialize", "supervisor")
    builder.add_conditional_edges(
        "supervisor",
        route_intent,
        {"PLAN": "preference_analyzer", "REPLAN": "preference_analyzer", "INVALID": "invalid_input"},
    )
    builder.add_edge("preference_analyzer", "destination_researcher")
    builder.add_conditional_edges("destination_researcher", route_research,
                                  {"budget_analyzer": "budget_analyzer", "END": END})
    builder.add_edge("budget_analyzer", "itinerary_planner")
    builder.add_edge("itinerary_planner", "itinerary_validator")
    builder.add_edge("itinerary_validator", END)
    builder.add_edge("invalid_input", END)
    return builder.compile()


graph = build_graph()
