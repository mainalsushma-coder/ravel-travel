# AI assistant API contract

`POST /api/assistant/chat` keeps the existing authenticated endpoint and accepts the current frontend payload. `history` and `trip_id` remain optional and backward compatible. New clients should retain and send `conversation_id` from each response to use structured server-side turn state.

```json
{
  "message": "Plan a trip to Kyoto",
  "trip_id": null,
  "conversation_id": null,
  "history": []
}
```

Responses retain `answer`, `research`, and `follow_up_question`, and add `conversation_id`, `intent`, `itinerary_proposal`, `proposal_id`, and `requires_confirmation`. `intent` is one of `conversation`, `recommendation`, `transport`, `clarification`, `planning`, or `modification`. Planning without a saved trip returns a proposal but cannot save it. For saved trips, a proposal remains pending until the authenticated owner calls:

```http
POST /api/assistant/proposals/{proposal_id}/confirm
DELETE /api/assistant/proposals/{proposal_id}
```

Confirmation returns `{ "status": "confirmed", "itinerary": [...] }`; deletion returns `{ "status": "discarded" }`. Both endpoints verify proposal ownership, and confirmation verifies trip ownership and that the proposal still fits the saved date range.

Conversation and pending proposal records are currently bounded, process-local, and expire after 12 hours. Legacy clients that do not send `conversation_id` still work but must continue sending their existing history. Multi-worker and restart-safe persistence needs a shared checkpointer/store and is a deployment integration limitation. Provider-backed flight/train/hotel searches remain in their existing endpoints; research links are not live quotes, inventory, or bookings.

Destination recommendation requests may include Tavily web search results in `research.results`. Each result keeps its title and source URL; `details.verification` is `unverified_web_search_result`. Tavily runs only for destination and recommendation queries, not weather-only, transport, or accommodation searches. Missing Tavily configuration or provider failures are reported in `research.limitations`; the rest of the assistant remains available. Set `TAVILY_API_KEY` in the backend environment to enable it.
