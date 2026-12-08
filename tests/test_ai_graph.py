"""Deterministic tests for the Ravel supervisor graph."""

import os
import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from app.ai.graph import build_graph, graph, route_intent
from app.ai.nodes import budget_analyzer as run_budget_analyzer, itinerary_validator as run_itinerary_validator


def run_graph(state):
    return asyncio.run(graph.ainvoke(state))


class GraphExecutionTest(unittest.TestCase):
    def _successful_run(self, request):
        events = []
        model = unittest.mock.MagicMock()
        structured = unittest.mock.MagicMock()
        structured.ainvoke = AsyncMock(side_effect=lambda prompt: self._record_prompt(events, prompt))
        model.with_structured_output.return_value = structured
        def budget_spy(state):
            events.append("budget")
            return run_budget_analyzer(state)
        def model_factory(**kwargs):
            events.append("planner")
            return model
        def validator_spy(state):
            events.append("validator")
            return run_itinerary_validator(state)
        trip = {"destination": "Kyoto", "start_date": "2026-12-01", "end_date": "2026-12-01",
                "budget": 5000, "travellers": 2}
        with patch("app.ai.graph.budget_analyzer", side_effect=budget_spy), \
             patch("app.ai.graph.itinerary_validator", side_effect=validator_spy), \
             patch("app.ai.nodes.create_gemini_model", side_effect=model_factory), \
             patch("app.ai.nodes.destination_service.get_destination_coordinates", new=AsyncMock(return_value={"latitude": 1, "longitude": 2})), \
             patch("app.ai.nodes.destination_service.get_destination_places", new=AsyncMock(return_value=[])), \
             patch("app.ai.nodes.weather_service.get_weather", new=AsyncMock(return_value={})):
            result = asyncio.run(build_graph().ainvoke({"user_request": request, "trip_details": trip,
                                "traveller_preferences": {"travel_style": "relaxed"}}))
        return result, events

    @staticmethod
    def _record_prompt(events, prompt):
        events.append(prompt)
        return {"days": [{"day_number": 1, "title": "Kyoto", "description": "Explore", "activities": ["Visit"]}]}

    def test_plan_and_replan_analyze_budget_before_generation(self):
        for request, expected_intent in (("Plan a trip to Kyoto", "PLAN"),
                                         ("Modify my itinerary in Kyoto", "REPLAN")):
            with self.subTest(intent=expected_intent):
                result, events = self._successful_run(request)
                self.assertEqual(result["intent"], expected_intent)
                self.assertEqual(events[:2], ["budget", "planner"])
                self.assertEqual(events[-1], "validator")
                self.assertEqual(result["budget_analysis"]["input_budget"], 5000)
                self.assertEqual(result["workflow_status"], "completed" if expected_intent == "PLAN" else "replanned")

    def test_budget_analysis_is_in_gemini_prompt_with_required_metrics(self):
        _, events = self._successful_run("Plan a trip to Kyoto")
        prompt = events[2]
        for expected in ("budget_analysis", "total_trip_budget", "budget_per_traveller_per_day",
                         "pricing_unavailable", "No accommodation, transport, food, or attraction prices", "Never"):
            self.assertIn(expected, prompt)

    def test_coordinate_failure_skips_budget_analyzer_and_planner(self):
        with patch("app.ai.graph.budget_analyzer") as budget, \
             patch("app.ai.nodes.destination_service.get_destination_coordinates", new=AsyncMock(side_effect=RuntimeError("offline"))), \
             patch("app.ai.nodes.create_gemini_model") as model:
            result = run_graph({"user_request": "Plan a trip to Kyoto", "trip_details": {"destination": "Kyoto"}})
        budget.assert_not_called()
        model.assert_not_called()
        self.assertEqual(result["workflow_status"], "research_incomplete")

    def test_missing_coordinates_skips_planner(self):
        with patch("app.ai.graph.budget_analyzer") as budget, \
             patch("app.ai.nodes.destination_service.get_destination_coordinates", new=AsyncMock(return_value=None)), \
             patch("app.ai.nodes.create_gemini_model") as model:
            result = run_graph({"user_request": "Plan a trip to Kyoto", "trip_details": {"destination": "Kyoto"}})
        budget.assert_not_called()
        model.assert_not_called()
        self.assertEqual(result["workflow_status"], "research_incomplete")

    def test_model_failure_is_reported_without_a_proposal(self):
        with patch("app.ai.nodes.create_gemini_model", side_effect=RuntimeError("Gemini unavailable")), \
             patch("app.ai.nodes.destination_service.get_destination_coordinates", new=AsyncMock(return_value={"latitude": 1, "longitude": 2})), \
             patch("app.ai.nodes.destination_service.get_destination_places", new=AsyncMock(return_value=[])), \
             patch("app.ai.nodes.weather_service.get_weather", new=AsyncMock(return_value={} )):
            result = run_graph({
                "user_request": "Plan a trip to Kyoto",
                "trip_details": {"destination": "Kyoto", "start_date": "2026-12-01", "end_date": "2026-12-01"},
            })
        self.assertEqual(result["workflow_status"], "generation_failed")
        self.assertIsNone(result["proposed_itinerary"])
        self.assertTrue(any("Gemini unavailable" in error for error in result["validation_errors"]))

    def test_invalid_input_skips_budget_analyzer(self):
        with patch("app.ai.graph.budget_analyzer") as budget:
            result = run_graph({"user_request": "Hello"})
        budget.assert_not_called()
        self.assertEqual(result["intent"], "INVALID")
        self.assertEqual(result["workflow_status"], "invalid_input")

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
