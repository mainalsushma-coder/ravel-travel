"""Tests for unified destination, weather, transport, and stay research."""

import os
import unittest
from datetime import date
from unittest.mock import AsyncMock, patch

import httpx

os.environ.setdefault("DB_USER", "test")
os.environ.setdefault("DB_PASSWORD", "test")
os.environ.setdefault("DB_HOST", "localhost")
os.environ.setdefault("DB_PORT", "5432")
os.environ.setdefault("DB_NAME", "test")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret")

from app.ai.assistant_graph import assistant_graph
from app.models import Trip, User
from app.routers.assistant import router, _CONVERSATIONS, _PROPOSALS
from app.schemas.research import ResearchRequest
from app.security import get_current_user
from app.database import Base, get_db
from app.services import accommodation_service, research_service, tavily_service, transport_service
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool


class ProviderSearchTest(unittest.TestCase):
    def test_transport_returns_supported_provider_links_without_prices(self):
        items = transport_service.research_transport("Bengaluru", "Goa")
        self.assertEqual({item.details["transport_type"] for item in items}, {"flight", "train", "bus", "local"})
        self.assertTrue(all(item.details["price_range"] is None for item in items))
        self.assertTrue(all(item.source.url.startswith("https://") for item in items))
        self.assertTrue(all("Bengaluru" in item.details["route"] and "Goa" in item.details["route"] for item in items))

    def test_accommodation_returns_search_links_not_invented_listings(self):
        items = accommodation_service.research_accommodation("Goa")
        self.assertEqual({item.details["accommodation_category"] for item in items}, {"hotel", "hostel", "homestay"})
        self.assertTrue(all(item.details["price_range"] is None for item in items))
        self.assertTrue(all("Goa" in item.title for item in items))


class ResearchOrchestrationTest(unittest.IsolatedAsyncioTestCase):
    def test_intent_identification_and_explicit_selection(self):
        self.assertEqual(set(research_service.identify_research_intents("Compare train and bus, then find a hotel")), {"transport", "accommodation"})
        self.assertEqual(research_service.identify_research_intents("something", ["weather"]), ["weather"])

    async def test_reuses_destination_and_weather_services(self):
        with patch("app.services.research_service.destination_service.get_destination_coordinates", new=AsyncMock(return_value={"destination": "Goa", "latitude": 1, "longitude": 2})) as coords, \
             patch("app.services.research_service.destination_service.get_destination_places", new=AsyncMock(return_value=[{"name": "Beach", "address": "Goa"}])), \
             patch("app.services.research_service.weather_service.get_weather", new=AsyncMock(return_value={"condition": "Clear", "temperature": 30})) as weather:
            result = await research_service.research_travel("Show attractions and weather", destination="Goa")
        coords.assert_awaited_once_with("Goa")
        weather.assert_awaited_once_with(1, 2)
        self.assertEqual({item.category for item in result.results}, {"destination", "weather"})
        weather_result = next(item for item in result.results if item.category == "weather")
        destination_result = next(item for item in result.results if item.category == "destination")
        self.assertTrue(weather_result.source.url)
        self.assertIsNone(destination_result.source)

    async def test_provider_failure_keeps_other_research_and_limitations(self):
        with patch("app.services.research_service.destination_service.get_destination_coordinates", new=AsyncMock(side_effect=RuntimeError("offline"))):
            result = await research_service.research_travel("Weather and bus route", origin="A", destination="B")
        self.assertEqual({item.category for item in result.results}, {"transport"})
        self.assertTrue(any("Destination lookup unavailable" in message for message in result.limitations))
        self.assertTrue(any("No live schedules" in message for message in result.limitations))

    async def test_unavailable_accommodation_still_returns_provider_searches(self):
        result = await research_service.research_travel("Find a hotel", destination="Goa")
        self.assertEqual(len(result.results), 3)
        self.assertTrue(all(item.details["availability"].startswith("Check directly") for item in result.results))

    async def test_tavily_returns_sourced_destination_recommendations(self):
        response = unittest.mock.MagicMock()
        response.json.return_value = {"results": [{"title": "Local food guide", "url": "https://example.com/food",
            "content": "Popular restaurants and markets.", "score": 0.91}]}
        client = AsyncMock()
        client.__aenter__.return_value = client
        client.post.return_value = response
        with patch.dict(os.environ, {"TAVILY_API_KEY": "test-key"}), \
             patch("app.services.tavily_service.httpx.AsyncClient", return_value=client), \
             patch("app.services.research_service.destination_service.get_destination_coordinates", new=AsyncMock(return_value={"destination": "Goa", "latitude": 1, "longitude": 2})), \
             patch("app.services.research_service.destination_service.get_destination_places", new=AsyncMock(return_value=[])):
            result = await research_service.research_travel("Recommend restaurants and local events", destination="Goa")
        item = next(item for item in result.results if item.source.name == "Tavily")
        self.assertEqual(item.title, "Local food guide")
        self.assertEqual(item.source.url, "https://example.com/food")
        self.assertEqual(item.source.kind, "provider")
        self.assertEqual(item.details["snippet"], "Popular restaurants and markets.")
        self.assertEqual(item.details["verification"], "unverified_web_search_result")
        self.assertIn("test-key", str(client.post.await_args.kwargs["json"]))

    async def test_tavily_missing_key_is_graceful(self):
        with patch.dict(os.environ, {"TAVILY_API_KEY": ""}), \
             patch("app.services.tavily_service.httpx.AsyncClient") as client:
            items, limitation = await tavily_service.search_destination("attractions", "Goa")
        self.assertEqual(items, [])
        self.assertIn("not configured", limitation)
        client.assert_not_called()

    async def test_tavily_timeout_provider_error_and_empty_results_are_graceful(self):
        with patch.dict(os.environ, {"TAVILY_API_KEY": "test-key"}):
            client = AsyncMock()
            client.__aenter__.return_value = client
            client.post.side_effect = httpx.TimeoutException("timeout")
            with patch("app.services.tavily_service.httpx.AsyncClient", return_value=client):
                items, limitation = await tavily_service.search_destination("events", "Goa")
            self.assertEqual(items, [])
            self.assertIn("timed out", limitation)

            response = unittest.mock.MagicMock()
            response.raise_for_status.side_effect = RuntimeError("provider failure")
            client = AsyncMock()
            client.__aenter__.return_value = client
            client.post.return_value = response
            with patch("app.services.tavily_service.httpx.AsyncClient", return_value=client):
                items, limitation = await tavily_service.search_destination("events", "Goa")
            self.assertEqual(items, [])
            self.assertIn("temporarily unavailable", limitation)

            response = unittest.mock.MagicMock()
            response.json.return_value = {"results": []}
            client = AsyncMock()
            client.__aenter__.return_value = client
            client.post.return_value = response
            with patch("app.services.tavily_service.httpx.AsyncClient", return_value=client):
                items, limitation = await tavily_service.search_destination("events", "Goa")
            self.assertEqual(items, [])
            self.assertIn("no usable", limitation)

    async def test_tavily_is_not_called_for_weather_transport_or_hotel_search(self):
        with patch.dict(os.environ, {"TAVILY_API_KEY": "test-key"}), \
             patch("app.services.research_service.destination_service.get_destination_coordinates", new=AsyncMock(return_value={"destination": "Goa", "latitude": 1, "longitude": 2})), \
             patch("app.services.research_service.weather_service.get_weather", new=AsyncMock(return_value={"condition": "Clear"})), \
             patch("app.services.tavily_service.search_destination", new=AsyncMock()) as tavily:
            await research_service.research_travel("Current weather", destination="Goa")
            await research_service.research_travel("Train route from Delhi to Goa", origin="Delhi", destination="Goa")
            await research_service.research_travel("Find a hotel", destination="Goa")
            await research_service.research_travel("Recommend a hotel", destination="Goa")
        tavily.assert_not_awaited()

    async def test_assistant_graph_uses_history_research_and_trip_context(self):
        from app.ai.assistant_graph import answer_with_research
        mock_model = AsyncMock()
        mock_model.ainvoke.return_value = type("Response", (), {"content": "Provider links are available."})()
        with patch("app.ai.assistant_graph.create_gemini_model", return_value=mock_model):
            output = await answer_with_research({"message": "What about trains?", "history": [{"role": "user", "content": "Bengaluru to Goa"}],
                "trip_context": {"destination": "Goa"}, "research": {"results": []}})
        self.assertEqual(output["answer"], "Provider links are available.")
        prompt = mock_model.ainvoke.await_args.args[0]
        self.assertIn("Bengaluru to Goa", prompt)
        self.assertIn("destination", prompt)

    async def test_assistant_graph_returns_grounded_answer_without_gemini(self):
        with patch("app.ai.assistant_graph.create_gemini_model", side_effect=ValueError("no credentials")):
            output = await assistant_graph.ainvoke({"message": "Find transport", "research": {
                "results": [{"source": {"name": "IRCTC"}}]}})
        self.assertIn("IRCTC", output["answer"])
        self.assertNotIn("price", output["answer"].lower())

    async def test_assistant_graph_retrieves_research_once_and_preserves_sources(self):
        research = __import__("app.schemas.research", fromlist=["ResearchResponse"]).ResearchResponse(
            query="restaurants in Goa", destination="Goa", results=[{
                "category": "destination", "title": "Restaurant list", "details": {"snippet": "Local options"},
                "source": {"name": "Tavily", "url": "https://example.com/restaurants", "kind": "provider"},
            }], limitations=[])
        model = AsyncMock()
        model.ainvoke.return_value = type("Response", (), {"content": "See the sourced restaurant list."})()
        with patch("app.ai.assistant_graph.research_travel", new=AsyncMock(return_value=research)) as retrieve, \
             patch("app.ai.assistant_graph.create_gemini_model", return_value=model):
            output = await assistant_graph.ainvoke({"message": "Recommend restaurants", "research_query": "restaurants in Goa",
                "research_destination": "Goa"})
        retrieve.assert_awaited_once_with("restaurants in Goa", None, "Goa")
        self.assertEqual(output["research"]["results"][0]["source"]["url"], "https://example.com/restaurants")


class AssistantApiTest(unittest.TestCase):
    def setUp(self):
        _CONVERSATIONS.clear(); _PROPOSALS.clear()
        self.app = FastAPI()
        self.app.include_router(router)
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        self.Session = sessionmaker(bind=self.engine)
        Base.metadata.create_all(self.engine)
        self.db = self.Session()
        self.user = User(id="user-1", name="Test", email="test@example.com", hashed_password="x")
        self.trip = Trip(id="trip-1", user_id="user-1", starting_city="Delhi", destination="Goa",
            start_date=date(2026, 12, 10), end_date=date(2026, 12, 12), budget=25000, travellers=2)
        self.db.add_all([self.user, self.trip]); self.db.commit()
        self.app.dependency_overrides[get_db] = lambda: self.db
        self.app.dependency_overrides[get_current_user] = lambda: self.db.query(User).filter_by(id="user-1").one()
        self.client = TestClient(self.app)

    def tearDown(self):
        self.app.dependency_overrides.clear(); self.db.close(); Base.metadata.drop_all(self.engine); self.engine.dispose()

    def test_research_requires_authentication_and_valid_input(self):
        self.app.dependency_overrides.pop(get_current_user)
        self.assertEqual(self.client.post("/api/research", json={"question": "Weather in Goa"}).status_code, 401)
        self.app.dependency_overrides[get_current_user] = lambda: self.db.query(User).filter_by(id="user-1").one()
        self.assertEqual(self.client.post("/api/research", json={"question": "x"}).status_code, 422)

    def test_chat_uses_only_owned_trip_and_passes_bounded_history(self):
        with patch("app.routers.assistant.research_travel", new=AsyncMock(return_value=__import__("app.schemas.research", fromlist=["ResearchResponse"]).ResearchResponse(query="Q", results=[], limitations=[]))), \
             patch("app.routers.assistant.assistant_graph.ainvoke", new=AsyncMock(return_value={"answer": "Contextual answer"})) as graph:
            response = self.client.post("/api/assistant/chat", json={"message": "What about transport?", "trip_id": "trip-1",
                "history": [{"role": "user", "content": "Previous question"}]})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["answer"], "Contextual answer")
            self.assertEqual(graph.await_args.args[0]["trip_context"]["destination"], "Goa")
            self.assertEqual(graph.await_args.args[0]["history"][0]["content"], "Previous question")
            forbidden = self.client.post("/api/assistant/chat", json={"message": "What about transport?", "trip_id": "other-trip"})
            self.assertEqual(forbidden.status_code, 404)

    def test_chat_extracts_route_and_standalone_destination_from_question(self):
        research_response = __import__("app.schemas.research", fromlist=["ResearchResponse"]).ResearchResponse(query="Q", destination="Goa", results=[], limitations=[])
        model = AsyncMock()
        model.ainvoke.return_value = type("Response", (), {"content": "Here is the research."})()
        with patch("app.ai.assistant_graph.research_travel", new=AsyncMock(return_value=research_response)) as research, \
             patch("app.ai.assistant_graph.create_gemini_model", return_value=model):
            response = self.client.post("/api/assistant/chat", json={"message": "What will the weather be like in Goa this weekend?"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(research.await_args.args[2], "Goa")

    def test_multi_turn_planning_collects_missing_details_and_returns_proposal(self):
        proposal = {"days": [
            {"day_number": 1, "title": "Arrival", "description": "", "activities": ["Explore"]},
            {"day_number": 2, "title": "Culture", "description": "", "activities": ["Visit a museum"]},
        ]}
        with patch("app.routers.assistant.graph.ainvoke", new=AsyncMock(return_value={
            "workflow_status": "completed", "proposed_itinerary": proposal,
        })) as planner:
            first = self.client.post("/api/assistant/chat", json={"message": "Plan a trip to Kyoto"}).json()
            self.assertEqual(first["intent"], "clarification")
            self.assertIn("start date", first["follow_up_question"])
            conversation_id = first["conversation_id"]
            second = self.client.post("/api/assistant/chat", json={"message": "2027-04-03", "conversation_id": conversation_id}).json()
            third = self.client.post("/api/assistant/chat", json={"message": "2027-04-04", "conversation_id": conversation_id}).json()
            fourth = self.client.post("/api/assistant/chat", json={"message": "2 travellers", "conversation_id": conversation_id}).json()
            self.assertEqual(fourth["intent"], "clarification")
            final = self.client.post("/api/assistant/chat", json={"message": "50000", "conversation_id": conversation_id})
        self.assertEqual(final.status_code, 200)
        payload = final.json()
        self.assertEqual(payload["intent"], "planning")
        self.assertEqual(payload["itinerary_proposal"], proposal)
        self.assertFalse(payload["requires_confirmation"])
        self.assertTrue(payload["proposal_id"])
        planner.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
