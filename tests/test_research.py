"""Tests for unified destination, weather, transport, and stay research."""

import os
import unittest
from datetime import date
from unittest.mock import AsyncMock, patch

os.environ.setdefault("DB_USER", "test")
os.environ.setdefault("DB_PASSWORD", "test")
os.environ.setdefault("DB_HOST", "localhost")
os.environ.setdefault("DB_PORT", "5432")
os.environ.setdefault("DB_NAME", "test")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret")

from app.ai.assistant_graph import assistant_graph
from app.models import Trip, User
from app.routers.assistant import router
from app.schemas.research import ResearchRequest
from app.security import get_current_user
from app.database import Base, get_db
from app.services import accommodation_service, research_service, transport_service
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
        self.assertTrue(all(item.source.url for item in result.results))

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


class AssistantApiTest(unittest.TestCase):
    def setUp(self):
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
        with patch("app.routers.assistant.research_travel", new=AsyncMock(return_value=__import__("app.schemas.research", fromlist=["ResearchResponse"]).ResearchResponse(query="Q", results=[], limitations=[]))) as research, \
             patch("app.routers.assistant.assistant_graph.ainvoke", new=AsyncMock(return_value={"answer": "Here is the research."})):
            response = self.client.post("/api/assistant/chat", json={"message": "What will the weather be like in Goa this weekend?"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(research.await_args.args[2], "Goa")


if __name__ == "__main__":
    unittest.main()
