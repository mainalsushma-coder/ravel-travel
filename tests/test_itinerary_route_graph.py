"""API integration tests for itinerary generation through LangGraph."""

import asyncio
import os
import sys
import types
import unittest
from datetime import date
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy import event
from fastapi import FastAPI

# app.database builds its configured PostgreSQL engine during import; tests use
# the isolated SQLite engine below and only need valid import-time settings.
os.environ.setdefault("DB_USER", "test")
os.environ.setdefault("DB_PASSWORD", "test")
os.environ.setdefault("DB_HOST", "localhost")
os.environ.setdefault("DB_PORT", "5432")
os.environ.setdefault("DB_NAME", "test")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret")

# The route tests override authentication, so a lightweight import stub is
# enough when optional JWT runtime packages are absent from the test venv.
try:
    import jwt  # noqa: F401
except ImportError:
    jwt_stub = types.ModuleType("jwt")
    jwt_stub.InvalidTokenError = type("InvalidTokenError", (Exception,), {})
    sys.modules["jwt"] = jwt_stub

from app.database import Base, get_db
from app.models import Itinerary, TravellerPreference, Trip, User
from app.routers.itinerary import router as itinerary_router
from app.security import get_current_user


class ItineraryGraphRouteTest(unittest.TestCase):
    def setUp(self):
        self.app = FastAPI()
        self.app.include_router(itinerary_router)
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        self.Session = sessionmaker(bind=self.engine)
        Base.metadata.create_all(self.engine)
        self.db = self.Session()
        self.user = User(id="user-1", name="Test", email="test@example.com", hashed_password="x")
        self.trip = Trip(id="trip-1", user_id=self.user.id, starting_city="Delhi",
                         destination="Kyoto", start_date=date(2026, 12, 1),
                         end_date=date(2026, 12, 2), budget=5000, travellers=2)
        self.preference = TravellerPreference(
            user_id=self.user.id, travel_style="relaxed", interests=["museums"],
            accommodation_preference="hotel", transport_preference="train",
            food_preference="vegetarian", travel_pace="slow",
        )
        self.db.add_all([self.user, self.trip, self.preference])
        self.db.commit()

        def override_db():
            yield self.db

        self.app.dependency_overrides[get_db] = override_db
        self.app.dependency_overrides[get_current_user] = lambda: self.db.query(User).filter_by(id="user-1").one()
        self.client = TestClient(self.app)
        self.graph_patch = patch("app.routers.itinerary.graph.ainvoke", new_callable=AsyncMock)
        self.ainvoke = self.graph_patch.start()

        async def graph_success(state):
            is_replan = "Modify my itinerary" in state["user_request"]
            return {
                **state,
                "intent": "REPLAN" if is_replan else "PLAN",
                "workflow_status": "replanned" if is_replan else "completed",
                "proposed_itinerary": self.proposal(),
            }

        self.ainvoke.side_effect = graph_success

    def tearDown(self):
        self.graph_patch.stop()
        self.app.dependency_overrides.clear()
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    @staticmethod
    def proposal():
        return {"days": [
            {"day_number": 1, "title": "Arrival", "description": "Arrive", "activities": ["Check in", "Dinner"]},
            {"day_number": 2, "title": "Explore", "description": "Museums", "activities": ["Visit museum"]},
        ]}

    def _generate(self, body=None):
        return self.client.post("/trips/trip-1/itineraries/generate", json=body) if body is not None else self.client.post("/trips/trip-1/itineraries/generate")

    def test_no_body_defaults_to_plan_and_successfully_persists(self):
        response = self._generate()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(self.ainvoke.await_args.args[0]["user_request"].startswith("Plan a trip"))
        payload = response.json()
        self.assertEqual([row["activities"] for row in payload], ["Check in\nDinner", "Visit museum"])
        self.assertEqual([row["day_number"] for row in payload], [1, 2])
        self.assertEqual([row["title"] for row in payload], ["Arrival", "Explore"])
        self.assertTrue(all(row["trip_id"] == "trip-1" and row["id"] for row in payload))
        self.assertEqual(self.db.query(Itinerary).filter_by(trip_id="trip-1").count(), 2)

    def test_plan_sends_database_trip_and_preferences(self):
        response = self._generate({
            "user_request": "Plan a Kyoto trip", "user_id": "attacker",
            "trip_details": {"budget": 1, "destination": "Not Kyoto"},
            "traveller_preferences": {"food_preference": "anything"}, "budget": 1,
        })
        self.assertEqual(response.status_code, 200)
        state = self.ainvoke.await_args.args[0]
        self.assertEqual(state["trip_details"], {
            "starting_city": "Delhi", "destination": "Kyoto", "start_date": "2026-12-01",
            "end_date": "2026-12-02", "budget": 5000, "travellers": 2,
        })
        self.assertEqual(state["traveller_preferences"]["interests"], ["museums"])
        self.assertEqual(state["user_id"], "user-1")
        self.assertEqual(state["trip_id"], "trip-1")
        self.assertEqual(state["trip_details"]["budget"], 5000)
        self.assertEqual(state["trip_details"]["destination"], "Kyoto")
        self.assertEqual(state["traveller_preferences"]["food_preference"], "vegetarian")

    def test_replan_receives_ordered_read_only_existing_context_and_replaces_on_success(self):
        self.db.add_all([
            Itinerary(trip_id="trip-1", day_number=2, title="Old two", activities="B\nC"),
            Itinerary(trip_id="trip-1", day_number=1, title="Old one", activities="A"),
        ])
        self.db.commit()
        response = self._generate({"intent": "REPLAN"})
        self.assertEqual(response.status_code, 200)
        context = self.ainvoke.await_args.args[0]["current_itinerary"]["days"]
        self.assertEqual([day["day_number"] for day in context], [1, 2])
        self.assertEqual(context[1]["activities"], ["B", "C"])
        self.assertEqual([item["title"] for item in response.json()], ["Arrival", "Explore"])
        self.assertEqual([item["day_number"] for item in response.json()], [1, 2])
        self.assertEqual(self.db.query(Itinerary).filter_by(trip_id="trip-1").count(), 2)

    def test_graph_failures_do_not_persist_and_failed_replan_preserves_existing(self):
        for status in ("research_incomplete", "generation_failed", "validation_failed"):
            with self.subTest(status=status):
                self.ainvoke.side_effect = None
                self.ainvoke.return_value = {"intent": "PLAN", "workflow_status": status,
                                             "proposed_itinerary": self.proposal()}
                before = self.db.query(Itinerary).filter_by(trip_id="trip-1").count()
                response = self._generate()
                self.assertEqual(response.status_code, 502)
                self.assertEqual(self.db.query(Itinerary).filter_by(trip_id="trip-1").count(), before)

        old = Itinerary(trip_id="trip-1", day_number=1, title="Keep me", activities="Old activity")
        self.db.add(old)
        self.db.commit()
        self.ainvoke.side_effect = None
        self.ainvoke.return_value = {"intent": "REPLAN", "workflow_status": "generation_failed",
                                     "proposed_itinerary": None}
        response = self._generate({"intent": "REPLAN"})
        self.assertEqual(response.status_code, 502)
        self.assertEqual(self.db.query(Itinerary).filter_by(trip_id="trip-1").one().title, "Keep me")

    def test_missing_or_invalid_proposal_does_not_persist(self):
        old = Itinerary(trip_id="trip-1", day_number=1, title="Preserve", activities="Saved activity")
        self.db.add(old)
        self.db.commit()
        for proposal in (None, {"days": [{"day_number": 1, "title": "Bad", "activities": []}]}):
            self.ainvoke.side_effect = None
            self.ainvoke.return_value = {"intent": "PLAN", "workflow_status": "completed",
                                         "proposed_itinerary": proposal}
            response = self._generate()
            self.assertEqual(response.status_code, 502)
            saved = self.db.query(Itinerary).filter_by(trip_id="trip-1").all()
            self.assertEqual([(row.day_number, row.title, row.activities) for row in saved],
                             [(1, "Preserve", "Saved activity")])

    def test_request_intent_mismatch_does_not_persist(self):
        self.ainvoke.side_effect = None
        self.ainvoke.return_value = {
            "intent": "REPLAN", "workflow_status": "replanned",
            "proposed_itinerary": self.proposal(),
        }
        response = self._generate({"intent": "PLAN", "user_request": "Change my itinerary"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.db.query(Itinerary).filter_by(trip_id="trip-1").count(), 0)

    def test_authentication_and_trip_ownership_are_preserved(self):
        self.app.dependency_overrides.pop(get_current_user)
        response = self._generate()
        self.assertEqual(response.status_code, 401)
        self.app.dependency_overrides[get_current_user] = lambda: self.db.query(User).filter_by(id="user-1").one()
        response = self.client.post("/trips/missing/itineraries/generate")
        self.assertEqual(response.status_code, 404)
        self.ainvoke.assert_not_awaited()

    def test_user_cannot_generate_another_users_itinerary(self):
        other = User(id="user-2", name="Other", email="other@example.com", hashed_password="x")
        other_trip = Trip(id="trip-2", user_id=other.id, destination="Osaka",
                          start_date=date(2026, 12, 1), end_date=date(2026, 12, 2),
                          budget=8000, travellers=1)
        self.db.add_all([other, other_trip])
        self.db.commit()
        for body in (None, {"intent": "REPLAN"}):
            with self.subTest(intent=(body or {}).get("intent", "PLAN")):
                response = self.client.post("/trips/trip-2/itineraries/generate", json=body)
                self.assertEqual(response.status_code, 404)
        self.ainvoke.assert_not_awaited()

    def test_database_insert_failure_rolls_back_replacement(self):
        old = Itinerary(trip_id="trip-1", day_number=1, title="Keep this", activities="Old activity")
        self.db.add(old)
        self.db.commit()

        def fail_new_insert(connection, cursor, statement, parameters, context, executemany):
            if statement.lstrip().upper().startswith("INSERT INTO ITINERARIES"):
                raise RuntimeError("simulated database write failure")

        event.listen(self.engine, "before_cursor_execute", fail_new_insert)
        try:
            response = self._generate({"intent": "REPLAN"})
        finally:
            event.remove(self.engine, "before_cursor_execute", fail_new_insert)

        self.assertEqual(response.status_code, 500)
        saved = self.db.query(Itinerary).filter_by(trip_id="trip-1").all()
        self.assertEqual([(row.day_number, row.title, row.activities) for row in saved],
                         [(1, "Keep this", "Old activity")])


if __name__ == "__main__":
    unittest.main()
