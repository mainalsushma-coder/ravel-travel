# Ravel M1 repository audit and implementation plan

## Initial audit

- **Backend and data:** FastAPI routers already handle authentication, trip CRUD, itinerary generation/replanning, destination attractions, and destination weather. SQLAlchemy models include per-user travel preferences. Trips and itineraries enforce user ownership at the router. No conversation storage/API existed.
- **Research integrations:** `destination_service` uses Geoapify for geocoding and nearby tourism places; `weather_service` uses Open-Meteo current conditions and a four-day forecast. The destination router exposes separate endpoints; there was no combined research response.
- **AI:** Existing LangGraph graph is purpose-built for PLAN/REPLAN and routes all other messages to invalid input. It calls Gemini through LangChain and should remain independent. No conversational research graph existed.
- **Frontend:** React Router includes login, registration, trip planning, saved itinerary, and trip monitoring pages. API client handles authenticated requests. No research chat or transport/stay result UI existed. No frontend test script/configuration is present.
- **Configuration/dependencies:** Gemini, Geoapify, database, and JWT values are read from environment; no external transport or accommodation provider credentials/dependencies were configured. Open-Meteo requires no key. The frontend requires only `VITE_API_BASE_URL`.
- **Existing automated coverage:** Python `unittest` tests cover itinerary validation, graph routing/nodes, budget analysis, database configuration, and itinerary API ownership/persistence. No research or chat tests existed.

## M1 implementation plan

Reuse Geoapify/Open-Meteo and the current auth/trip/preferences models. Add normalized Pydantic research responses, deterministic intent selection, separate modular transport and accommodation provider-search links (without pretending to have live inventory), and a graceful partial-failure research orchestrator. Add an independent Gemini-backed LangGraph conversational node plus authenticated API endpoints, optional owner-checked trip context, and session-local bounded chat history. Add a React assistant route with trip context selection, loading/error states, source links, and categorized research. Add tests for research, assistant context, failures, API auth/ownership, and input validation; then run the available Python and npm checks.
