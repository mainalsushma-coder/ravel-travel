"""Optional Tavily search for current destination recommendations."""

import os

import httpx

from app.schemas.research import ResearchItem, ResearchSource

TAVILY_SEARCH_URL = "https://api.tavily.com/search"
MAX_RESULTS = 5


async def search_destination(query: str, destination: str) -> tuple[list[ResearchItem], str | None]:
    """Return sourced destination results, or a safe limitation when unavailable."""
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        return [], "Current destination search is unavailable because Tavily is not configured."

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=2.0)) as client:
            response = await client.post(TAVILY_SEARCH_URL, json={
                "api_key": api_key,
                "query": f"{query} in {destination}",
                "topic": "general",
                "search_depth": "basic",
                "max_results": MAX_RESULTS,
                "include_answer": False,
            })
            response.raise_for_status()
            payload = response.json()
        raw_results = payload.get("results", []) if isinstance(payload, dict) else []
        items = []
        for result in raw_results:
            if not isinstance(result, dict):
                continue
            title, url = result.get("title"), result.get("url")
            if not isinstance(title, str) or not title.strip() or not isinstance(url, str) or not url.startswith(("https://", "http://")):
                continue
            details = {"snippet": result.get("content") or "", "provider": "Tavily",
                       "verification": "unverified_web_search_result"}
            score = result.get("score")
            if isinstance(score, (int, float)):
                details["relevance_score"] = score
            items.append(ResearchItem(category="destination", title=title.strip(), details=details,
                source=ResearchSource(name="Tavily", url=url, kind="provider")))
        if not items:
            return [], "Tavily returned no usable destination results."
        return items, None
    except httpx.TimeoutException:
        return [], "Current destination search timed out; other travel research is still available."
    except Exception:
        return [], "Current destination search is temporarily unavailable; other travel research is still available."
