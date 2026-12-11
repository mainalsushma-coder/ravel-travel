"""Conversational research answer graph, separate from itinerary generation."""

import json
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from app.ai.llm import create_gemini_model
from app.services.research_service import research_travel


class AssistantState(TypedDict, total=False):
    message: str
    history: list[dict[str, str]]
    trip_context: dict[str, Any]
    research: dict[str, Any]
    research_origin: str | None
    research_destination: str | None
    research_query: str
    answer: str


async def retrieve_research(state: AssistantState) -> dict[str, Any]:
    """Run shared research routing once when the caller has not supplied results."""
    if "research" in state:
        return {}
    query = state.get("research_query") or state.get("message", "")
    research = await research_travel(query, state.get("research_origin"), state.get("research_destination"))
    return {"research": research.model_dump(mode="json")}


async def answer_with_research(state: AssistantState) -> dict[str, str]:
    context = {"trip": state.get("trip_context", {}), "research": state.get("research", {})}
    prompt = (
        "You are Ravel, a travel research assistant. Answer the latest user question using the supplied "
        "trip context and research only for factual claims. Never invent schedules, prices, availability, "
        "or bookings. Treat Tavily snippets as unverified web leads, not proof of current hours, schedules, "
        "prices, inventory, or availability; link the source instead of repeating such claims. State when information is unavailable and point to supplied sources. Ask one concise "
        "clarifying question if an essential detail is missing. Use recent conversation turns for follow-ups.\n\n"
        f"Recent conversation: {json.dumps(state.get('history', []), ensure_ascii=False)}\n"
        f"Latest question: {state.get('message', '')}\n"
        f"Verified context: {json.dumps(context, ensure_ascii=False, default=str)}"
    )
    try:
        model = create_gemini_model(temperature=0.3)
        response = await model.ainvoke(prompt)
        content = getattr(response, "content", response)
        if not isinstance(content, str) or not content.strip():
            raise ValueError("Gemini returned an empty response")
        return {"answer": content.strip()}
    except Exception:
        results = state.get("research", {}).get("results", [])
        sources = list(dict.fromkeys(
            item.get("source", {}).get("name", "provider")
            for item in results if isinstance(item, dict)
        ))
        if results:
            answer = "I found relevant research links and information below. "
            answer += "Source providers: " + ", ".join(sources) + "."
        else:
            answer = "I need more destination details to retrieve matching research. "
            answer += "Tell me the city or route you have in mind."
        return {"answer": answer}


def build_assistant_graph():
    builder = StateGraph(AssistantState)
    builder.add_node("research", retrieve_research)
    builder.add_node("answer", answer_with_research)
    builder.add_edge(START, "research")
    builder.add_edge("research", "answer")
    builder.add_edge("answer", END)
    return builder.compile()


assistant_graph = build_assistant_graph()
