"""Deterministic tests for the Ravel supervisor graph."""

import os
import asyncio
import unittest
from unittest.mock import patch

from app.ai.graph import graph, route_intent


def run_graph(state):
    return asyncio.run(graph.ainvoke(state))


class GraphExecutionTest(unittest.TestCase):
    def test_explicit_new_trip_request_routes_to_planning(self) -> None:
        result = run_graph({"user_request": "Plan a week-long trip to Kyoto"})
        self.assertEqual(result["intent"], "PLAN")
        self.assertEqual(result["workflow_status"], "research_incomplete")

    def test_explicit_itinerary_modification_routes_to_replanning(self) -> None:
        result = run_graph({
            "user_request": "Modify my itinerary to add more museums",
            "current_itinerary": {"days": [{"day_number": 1}]},
        })
        self.assertEqual(result["intent"], "REPLAN")
        self.assertEqual(result["workflow_status"], "research_incomplete")

    def test_replanning_keyword_without_existing_itinerary(self) -> None:
        result = run_graph({"user_request": "Please reschedule my trip for next week"})
        self.assertEqual(result["intent"], "REPLAN")
        self.assertEqual(result["workflow_status"], "research_incomplete")

    def test_new_trip_request_when_old_itinerary_exists(self) -> None:
        old_itinerary = {"days": [{"day_number": 1}]}
        result = run_graph({
            "user_request": "Create a new trip to Kyoto",
            "current_itinerary": old_itinerary,
        })
        self.assertEqual(result["intent"], "PLAN")
        self.assertEqual(result["workflow_status"], "research_incomplete")
        self.assertEqual(result["current_itinerary"], old_itinerary)

    def test_greeting_is_invalid(self) -> None:
        self.assert_invalid("Hello there")

    def test_unrelated_question_is_invalid(self) -> None:
        self.assert_invalid("What is the capital of France?")

    def test_missing_request_is_invalid(self) -> None:
        for state in ({}, {"user_request": "  "}, {"user_request": None}):
            with self.subTest(state=state):
                result = run_graph(state)
                self.assertEqual(result["intent"], "INVALID")
                self.assertEqual(result["workflow_status"], "invalid_input")

    def test_malformed_or_ambiguous_request_is_invalid(self) -> None:
        for request in (42, "Trip to Kyoto", "change", "plan", "I like traveling"):
            with self.subTest(request=request):
                result = graph.invoke({"user_request": request})
                self.assertEqual(result["intent"], "INVALID")
                self.assertEqual(route_intent(result), "INVALID")

    def test_existing_shared_state_is_preserved(self) -> None:
        initial = {
            "user_id": "user-1",
            "trip_id": "trip-1",
            "user_request": "Plan a trip to Kyoto",
            "trip_details": {"starting_city": "Delhi"},
            "traveller_preferences": {"pace": "relaxed"},
            "current_itinerary": {"days": []},
        }
        result = run_graph(initial)
        for key in ("user_id", "trip_id", "trip_details", "traveller_preferences", "current_itinerary"):
            self.assertEqual(result[key], initial[key])
        self.assertEqual(result["workflow_status"], "research_incomplete")

    def test_execution_does_not_require_gemini_credentials(self) -> None:
        with patch.dict(os.environ, {"GEMINI_API_KEY": "", "GOOGLE_API_KEY": ""}, clear=False):
            result = run_graph({"user_request": "Plan a trip to Kyoto"})
        self.assertEqual(result["workflow_status"], "research_incomplete")

    def assert_invalid(self, request: str) -> None:
        result = run_graph({"user_request": request})
        self.assertEqual(result["intent"], "INVALID")
        self.assertEqual(result["workflow_status"], "invalid_input")


if __name__ == "__main__":
    unittest.main()
