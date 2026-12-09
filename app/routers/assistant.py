import re

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai.assistant_graph import assistant_graph
from app.database import get_db
from app.models import Trip, User
from app.schemas.research import AssistantRequest, AssistantResponse, ResearchRequest, ResearchResponse
from app.security import get_current_user
from app.services.research_service import research_travel


router = APIRouter(prefix="/api", tags=["Travel research assistant"])


async def _research(question, origin=None, destination=None, categories=None):
    try:
        return await research_travel(question, origin, destination, categories)
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Travel research could not be completed") from exc


@router.post("/research", response_model=ResearchResponse)
async def unified_research(request: ResearchRequest, current_user: User = Depends(get_current_user)):
    del current_user  # Authentication is required to keep this travel tool within the signed-in app.
    return await _research(request.question, request.origin, request.destination, request.categories)


@router.post("/assistant/chat", response_model=AssistantResponse)
async def chat(request: AssistantRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    trip_context = {}
    origin = destination = None
    if request.trip_id:
        trip = db.query(Trip).filter(Trip.id == request.trip_id, Trip.user_id == current_user.id).first()
        if trip is None:
            raise HTTPException(status_code=404, detail="Trip not found")
        origin, destination = trip.starting_city, trip.destination
        trip_context = {"origin": origin, "destination": destination, "start_date": trip.start_date.isoformat(),
                        "end_date": trip.end_date.isoformat(), "budget_inr": trip.budget,
                        "travellers": trip.travellers}
        preferences = current_user.preferences
        if preferences:
            trip_context["preferences"] = {
                "travel_style": preferences.travel_style, "interests": preferences.interests,
                "accommodation": preferences.accommodation_preference,
                "transport": preferences.transport_preference, "food": preferences.food_preference,
                "travel_pace": preferences.travel_pace,
            }

    history = [message.model_dump() for message in request.history]
    research_question = " ".join(
        [item["content"] for item in history[-6:] if item["role"] == "user"] + [request.message]
    )
    if not destination:
        route = re.search(r"\bfrom\s+(.+?)\s+to\s+([^?.!,]+)", research_question, re.I)
        if route:
            origin, destination = route.group(1).strip(), route.group(2).strip()
        else:
            location = re.search(
                r"\b(?:in|at|around)\s+([A-Za-z][A-Za-z .'-]{1,40}?)(?:\s+(?:during|this|next|on|for|with)\b|[?.!,]|$)",
                request.message, re.I,
            )
            if location:
                destination = location.group(1).strip()
    research = await _research(research_question, origin, destination)
    try:
        result = await assistant_graph.ainvoke({"message": request.message, "history": history,
            "trip_context": trip_context, "research": research.model_dump(mode="json")})
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Travel assistant is temporarily unavailable") from exc
    return AssistantResponse(answer=result["answer"], research=research)
