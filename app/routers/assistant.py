"""Authenticated conversational travel assistant endpoints.

Conversation and unconfirmed proposals are held in a bounded process-local store. The
conversation id is opaque and always scoped to the authenticated user. Deployments
that need continuity across workers/restarts should inject a shared LangGraph
checkpointer; database migrations are intentionally not required here.
"""
from datetime import date, timedelta
import re
import time
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai.assistant_graph import assistant_graph
from app.ai.graph import graph
from app.database import get_db
from app.models import Itinerary, Trip, User
from app.schemas.itinerary import GeneratedItinerary
from app.schemas.research import AssistantRequest, AssistantResponse, ResearchRequest, ResearchResponse
from app.security import get_current_user
from app.services.itinerary_service import replace_existing_itinerary
from app.services.research_service import research_travel

router = APIRouter(prefix="/api", tags=["Travel research assistant"])
_CONVERSATIONS: dict[str, dict] = {}
_PROPOSALS: dict[str, dict] = {}
_TTL = 60 * 60 * 12
_MAX_SESSIONS = 2000


def _gc(store: dict) -> None:
    now = time.time()
    for key, value in list(store.items()):
        if now - value.get("updated", now) > _TTL:
            store.pop(key, None)
    while len(store) > _MAX_SESSIONS:
        store.pop(next(iter(store)))


def _preferences(user: User) -> dict:
    p = user.preferences
    if not p:
        return {}
    return {"travel_style": p.travel_style, "interests": p.interests,
            "accommodation_preference": p.accommodation_preference,
            "transport_preference": p.transport_preference, "food_preference": p.food_preference,
            "travel_pace": p.travel_pace}


def _trip_context(trip: Trip, user: User) -> dict:
    return {"starting_city": trip.starting_city, "destination": trip.destination,
            "start_date": trip.start_date.isoformat(), "end_date": trip.end_date.isoformat(),
            "budget": float(trip.budget), "travellers": trip.travellers,
            "preferences": _preferences(user)}


def _intent(message: str, has_itinerary: bool, previous_intent: str | None = None) -> str:
    text = message.lower()
    if re.search(r"\b(flight|fly|train|rail|bus|travel from|getting to)\b", text):
        return "transport"
    if has_itinerary and re.search(r"\b(make it|replace|change|modify|revise|replan|add one more day|cheaper|nearby|pace|itinerary|second day)\b", text):
        return "modification"
    if re.search(r"\b(plan|create|build|organize)\b.*\b(trip|itinerary|holiday|vacation)\b|\b(trip|itinerary)\b.*\b(plan|create|build)\b", text):
        return "planning"
    if re.search(r"\b(?:trip|holiday|vacation)\s+to\b|\btravel\s+to\b", text):
        return "planning"
    if previous_intent in ("planning", "clarification") and re.search(r"\b(20\d{2}-\d{2}-\d{2}|\d+\s*(?:people|travellers|travelers|adults)|budget|INR|₹)\b", text, re.I):
        return "planning"
    if re.search(r"\b(recommend|suggest|things to do|attractions|restaurants|nearby|places to visit)\b", text):
        return "recommendation"
    return "conversation"


def _apply_details(details: dict, text: str) -> None:
    destination = re.search(r"\b(?:to|in|around)\s+([A-Z][A-Za-z .'-]{1,50}?)(?=\s+(?:from|on|between|for|with|starting|beginning|this|next|during)\b|[,.!?]|$)", text)
    if destination:
        details["destination"] = destination.group(1).strip()
    dates = re.findall(r"\b(20\d{2}-\d{2}-\d{2})\b", text)
    if dates:
        details["start_date"] = dates[0]
        if len(dates) > 1:
            details["end_date"] = dates[1]
    people = re.search(r"\b(\d{1,2})\s*(?:people|travellers|travelers|adults)\b", text, re.I)
    if people:
        details["travellers"] = int(people.group(1))
    budget = re.search(r"\b(?:budget(?:\s+of)?|INR|₹)\s*([\d,]+)\b", text, re.I)
    if budget:
        details["budget"] = float(budget.group(1).replace(",", ""))
    origin = re.search(r"\bfrom\s+([A-Z][A-Za-z .'-]{1,40}?)(?=\s+to\b)", text)
    if origin:
        details["starting_city"] = origin.group(1).strip()


def _missing(details: dict) -> list[str]:
    required = (("destination", "Which destination would you like to visit?"),
                ("start_date", "What is your start date? Please use YYYY-MM-DD."),
                ("end_date", "What is your end date? Please use YYYY-MM-DD."),
                ("travellers", "How many people are travelling?"),
                ("budget", "What is your total trip budget in INR?"))
    return [question for key, question in required if not details.get(key)]


def _empty_research(query: str, origin=None, destination=None) -> ResearchResponse:
    return ResearchResponse(query=query, origin=origin, destination=destination, results=[], limitations=[])


async def _research(question, origin=None, destination=None, categories=None):
    try:
        return await research_travel(question, origin, destination, categories)
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Travel research could not be completed") from exc


async def _run_planner(state: dict) -> dict:
    try:
        return await graph.ainvoke(state)
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Itinerary planning is temporarily unavailable") from exc


@router.post("/research", response_model=ResearchResponse)
async def unified_research(request: ResearchRequest, current_user: User = Depends(get_current_user)):
    del current_user
    return await _research(request.question, request.origin, request.destination, request.categories)


@router.post("/assistant/chat", response_model=AssistantResponse)
async def chat(request: AssistantRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _gc(_CONVERSATIONS)
    session_id = request.conversation_id or str(uuid.uuid4())
    prior = _CONVERSATIONS.get(session_id)
    if prior and prior["user_id"] != current_user.id:
        raise HTTPException(status_code=404, detail="Conversation not found")
    state = prior or {"user_id": current_user.id, "history": [], "details": {}, "updated": time.time()}
    if request.history and not state["history"]:
        state["history"] = [m.model_dump() for m in request.history[-20:]]
    trip = None
    if request.trip_id:
        trip = db.query(Trip).filter(Trip.id == request.trip_id, Trip.user_id == current_user.id).first()
        if trip is None:
            raise HTTPException(status_code=404, detail="Trip not found")
        state["trip_id"] = trip.id
        state["details"] = _trip_context(trip, current_user)
    elif state.get("trip_id"):
        trip = db.query(Trip).filter(Trip.id == state["trip_id"], Trip.user_id == current_user.id).first()
        if trip:
            state["details"] = _trip_context(trip, current_user)

    text = request.message.strip()
    details = state.setdefault("details", {})
    _apply_details(details, text)
    awaiting = state.get("awaiting_field")
    was_awaiting = bool(awaiting)
    if awaiting:
        if awaiting == "destination" and re.fullmatch(r"[A-Za-z][A-Za-z .'-]{1,60}", text):
            details["destination"] = text.strip()
        elif awaiting in ("start_date", "end_date") and re.fullmatch(r"20\d{2}-\d{2}-\d{2}", text):
            details[awaiting] = text
        elif awaiting == "travellers" and re.fullmatch(r"\d{1,2}", text):
            details[awaiting] = int(text)
        elif awaiting == "budget":
            amount = re.search(r"[\d,]+", text)
            if amount:
                details[awaiting] = float(amount.group().replace(",", ""))
        state.pop("awaiting_field", None)
    has_itinerary = bool(trip and db.query(Itinerary).filter(Itinerary.trip_id == trip.id).first())
    intent = "planning" if was_awaiting else _intent(text, has_itinerary, state.get("last_intent"))
    history = state.setdefault("history", [])
    research = _empty_research(text, details.get("starting_city"), details.get("destination"))
    answer = ""
    follow_up = None
    proposal = None
    proposal_id = None
    requires_confirmation = False

    if intent == "planning":
        missing = _missing(details)
        if missing:
            intent = "clarification"
            follow_up = missing[0]
            state["awaiting_field"] = next(key for key, question in (
                ("destination", "Which destination would you like to visit?"),
                ("start_date", "What is your start date? Please use YYYY-MM-DD."),
                ("end_date", "What is your end date? Please use YYYY-MM-DD."),
                ("travellers", "How many people are travelling?"),
                ("budget", "What is your total trip budget in INR?")) if question == missing[0])
            answer = follow_up
        else:
            start, end = date.fromisoformat(details["start_date"]), date.fromisoformat(details["end_date"])
            if end < start or int(details["travellers"]) < 1 or float(details["budget"]) <= 0:
                raise HTTPException(status_code=422, detail="Dates, traveller count, and budget must be valid positive trip details")
            trip_details = {k: details.get(k) for k in ("starting_city", "destination", "start_date", "end_date", "budget", "travellers")}
            result = await _run_planner({"user_request": f"Plan a trip to {details['destination']}",
                "trip_details": trip_details, "traveller_preferences": details.get("preferences", {})})
            if result.get("workflow_status") not in ("completed",):
                raise HTTPException(status_code=502, detail="Trip plan could not be generated; destination research or itinerary validation failed")
            proposal = result["proposed_itinerary"]
            proposal_id = str(uuid.uuid4())
            _PROPOSALS[proposal_id] = {"user_id": current_user.id, "trip_id": trip.id if trip else None,
                                       "itinerary": proposal, "updated": time.time()}
            requires_confirmation = bool(trip)
            answer = ("I prepared a validated itinerary proposal. Review it before applying it to your saved trip."
                      if trip else "I prepared a validated itinerary proposal. Create a saved trip to attach it to your account.")
            research = _empty_research(text, details.get("starting_city"), details.get("destination"))
    elif intent == "modification":
        rows = db.query(Itinerary).filter(Itinerary.trip_id == trip.id).order_by(Itinerary.day_number).all()
        current = {"days": [{"day_number": row.day_number, "title": row.title, "description": row.description,
                             "activities": row.activities.splitlines() if row.activities else []} for row in rows]}
        revised_trip = {k: details[k] for k in ("starting_city", "destination", "start_date", "end_date", "budget", "travellers")}
        trip_updates = {}
        requested_dates = re.findall(r"\b20\d{2}-\d{2}-\d{2}\b", text)
        if re.search(r"\badd\s+(?:one|1)\s+more\s+day\b", text, re.I):
            revised_trip["end_date"] = (date.fromisoformat(revised_trip["end_date"]) + timedelta(days=1)).isoformat()
            trip_updates["end_date"] = revised_trip["end_date"]
        elif requested_dates:
            old_start = date.fromisoformat(revised_trip["start_date"])
            old_end = date.fromisoformat(revised_trip["end_date"])
            new_start = date.fromisoformat(requested_dates[0])
            new_end = date.fromisoformat(requested_dates[1]) if len(requested_dates) > 1 else new_start + (old_end - old_start)
            if new_end < new_start:
                raise HTTPException(status_code=422, detail="Revised end date must be on or after start date")
            revised_trip.update(start_date=new_start.isoformat(), end_date=new_end.isoformat())
            trip_updates.update(start_date=new_start, end_date=new_end)
        result = await _run_planner({"user_request": f"Modify my itinerary for {trip.destination}: {text}",
            "trip_details": revised_trip,
            "traveller_preferences": details.get("preferences", {}), "current_itinerary": current,
            "user_id": current_user.id, "trip_id": trip.id})
        if result.get("workflow_status") != "replanned":
            raise HTTPException(status_code=502, detail="Itinerary proposal could not be generated or validated")
        proposal = result["proposed_itinerary"]
        proposal_id = str(uuid.uuid4())
        _PROPOSALS[proposal_id] = {"user_id": current_user.id, "trip_id": trip.id, "itinerary": proposal,
                                   "trip_updates": trip_updates, "updated": time.time()}
        requires_confirmation = True
        answer = "Here is a proposed revision. Your saved itinerary has not changed; confirm the proposal to apply it."
        research = await _research(text, details.get("starting_city"), details.get("destination"))
    else:
        # Route conversational and recommendation queries through the graph's shared
        # research tool, which also returns the provider source links for the API.
        question = "\n".join([f"{m['role']}: {m['content']}" for m in history[-8:]] + [f"user: {text}"])
        if intent == "transport":
            # Transport search links remain owned by the existing provider service.
            research = await _research(question, details.get("starting_city"), details.get("destination"))
            answer = "I can help compare routes. The linked flight, train, or hotel searches are provider-backed; this assistant does not book or guarantee availability. Use the transport search with route, travel date, and passenger details for current results."
        else:
            try:
                result = await assistant_graph.ainvoke({"message": text, "history": history[-20:],
                    "trip_context": details, "research_query": question,
                    "research_origin": details.get("starting_city"),
                    "research_destination": details.get("destination")})
                answer = result["answer"]
                research = ResearchResponse.model_validate(result.get("research", research.model_dump(mode="json")))
            except Exception as exc:
                raise HTTPException(status_code=502, detail="Travel assistant is temporarily unavailable") from exc

    history.extend([{"role": "user", "content": text}, {"role": "assistant", "content": answer}])
    state["updated"] = time.time()
    state["last_intent"] = intent
    _CONVERSATIONS[session_id] = state
    _gc(_PROPOSALS)
    return AssistantResponse(answer=answer, research=research, follow_up_question=follow_up,
        conversation_id=session_id, intent=intent, itinerary_proposal=proposal, proposal_id=proposal_id,
        requires_confirmation=requires_confirmation)


@router.post("/assistant/proposals/{proposal_id}/confirm")
async def confirm_proposal(proposal_id: str, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    record = _PROPOSALS.get(proposal_id)
    if not record or record["user_id"] != current_user.id:
        raise HTTPException(status_code=404, detail="Proposal not found")
    if not record.get("trip_id"):
        raise HTTPException(status_code=409, detail="Proposal is not attached to a saved trip")
    trip = db.query(Trip).filter(Trip.id == record["trip_id"], Trip.user_id == current_user.id).first()
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    itinerary = GeneratedItinerary.model_validate(record["itinerary"])
    expected = (trip.end_date - trip.start_date).days + 1
    if len(itinerary.days) != expected:
        updates = record.get("trip_updates", {})
        expected = ((updates.get("end_date") or trip.end_date) - (updates.get("start_date") or trip.start_date)).days + 1
        if len(itinerary.days) != expected:
            raise HTTPException(status_code=409, detail="Trip dates changed since this proposal was generated")
    for field, value in record.get("trip_updates", {}).items():
        setattr(trip, field, value)
    if record.get("trip_updates"):
        db.commit()
    saved = replace_existing_itinerary(db, trip, itinerary)
    _PROPOSALS.pop(proposal_id, None)
    return {"status": "confirmed", "itinerary": saved}


@router.delete("/assistant/proposals/{proposal_id}")
async def discard_proposal(proposal_id: str, current_user: User = Depends(get_current_user)):
    record = _PROPOSALS.get(proposal_id)
    if not record or record["user_id"] != current_user.id:
        raise HTTPException(status_code=404, detail="Proposal not found")
    _PROPOSALS.pop(proposal_id, None)
    return {"status": "discarded"}
