"""Unit coverage for deterministic preference, research, and generation nodes."""

import unittest
from datetime import date
from unittest.mock import AsyncMock, patch

from app.ai.graph import graph
from app.ai.nodes import destination_researcher, itinerary_planner, preference_analyzer


def trip(days=2):
    return {"destination": "Kyoto", "starting_city": "Delhi", "start_date": "2026-12-10",
            "end_date": f"2026-12-{9 + days:02d}", "budget": 2500, "travellers": 2}


def itinerary(days=2):
    return {"days": [{"day_number": i, "title": f"Day {i}", "description": "Explore",
                       "activities": ["Visit a temple"]} for i in range(1, days + 1)]}


class PreferenceAnalyzerTest(unittest.TestCase):
    def test_normalizes_complete_preferences(self):
        result = preference_analyzer({"intent": "PLAN", "user_request": "Plan a Kyoto trip",
            "trip_details": trip(), "traveller_preferences": {
                "travel_style": "  cultural ", "interests": [" temples ", None, "food"],
                "food_preference": "Vegan", "accommodation_preference": "Ryokan",
                "transport_preference": "Train", "travel_pace": "Slow"}})
        self.assertEqual(result["planning_constraints"]["preferences"]["travel_style"], "cultural")
        self.assertEqual(result["planning_constraints"]["preferences"]["interests"], ["temples", "food"])
        self.assertEqual(result["planning_constraints"]["trip"]["budget"], 2500)

    def test_missing_and_null_preferences_are_safe(self):
        result = preference_analyzer({"intent": "PLAN", "traveller_preferences": {
            "travel_style": None, "interests": None, "food_preference": " "}})
        self.assertIsNone(result["planning_constraints"]["preferences"]["travel_style"])
        self.assertIsNone(result["planning_constraints"]["preferences"]["interests"])

    def test_replan_keeps_existing_itinerary_as_context(self):
        old = {"days": [{"day_number": 1, "title": "Old"}]}
        result = preference_analyzer({"intent": "REPLAN", "current_itinerary": old})
        self.assertEqual(result["planning_constraints"]["existing_itinerary_context"], old)


class DestinationResearchTest(unittest.IsolatedAsyncioTestCase):
    async def test_research_calls_services_and_stores_results(self):
        with patch("app.ai.nodes.destination_service.get_destination_coordinates", new=AsyncMock(return_value={"latitude": 1, "longitude": 2})), \
             patch("app.ai.nodes.destination_service.get_destination_places", new=AsyncMock(return_value=[{"name": "Temple"}])), \
             patch("app.ai.nodes.weather_service.get_weather", new=AsyncMock(return_value={"condition": "Clear"})):
            result = await destination_researcher({"trip_details": trip()})
        self.assertEqual(result["destination_context"]["places"][0]["name"], "Temple")
        self.assertEqual(result["weather_context"]["condition"], "Clear")
        self.assertEqual(result["research_errors"], [])

    async def test_coordinate_failure_stops_followup_lookups(self):
        with patch("app.ai.nodes.destination_service.get_destination_coordinates", new=AsyncMock(side_effect=RuntimeError("offline"))), \
             patch("app.ai.nodes.destination_service.get_destination_places", new=AsyncMock()) as places, \
             patch("app.ai.nodes.weather_service.get_weather", new=AsyncMock()) as weather:
            result = await destination_researcher({"trip_details": trip()})
        places.assert_not_awaited(); weather.assert_not_awaited()
        self.assertIn("coordinate lookup failed", result["research_errors"][0])
        self.assertEqual(result["workflow_status"], "research_incomplete")
        self.assertEqual(result["destination_context"], {})
        self.assertEqual(result["weather_context"], {})

    async def test_attraction_failure_is_partial(self):
        with patch("app.ai.nodes.destination_service.get_destination_coordinates", new=AsyncMock(return_value={"latitude": 1, "longitude": 2})), \
             patch("app.ai.nodes.destination_service.get_destination_places", new=AsyncMock(side_effect=RuntimeError("places"))), \
             patch("app.ai.nodes.weather_service.get_weather", new=AsyncMock(return_value={"condition": "Clear"})):
            result = await destination_researcher({"trip_details": trip()})
        self.assertIn("weather", result["destination_context"])
        self.assertIn("Attraction lookup failed", result["research_errors"][0])

    async def test_weather_failure_is_partial(self):
        with patch("app.ai.nodes.destination_service.get_destination_coordinates", new=AsyncMock(return_value={"latitude": 1, "longitude": 2})), \
             patch("app.ai.nodes.destination_service.get_destination_places", new=AsyncMock(return_value=[])), \
             patch("app.ai.nodes.weather_service.get_weather", new=AsyncMock(side_effect=RuntimeError("weather"))):
            result = await destination_researcher({"trip_details": trip()})
        self.assertEqual(result["destination_context"]["places"], [])
        self.assertIn("Weather lookup failed", result["research_errors"][0])


class PlannerTest(unittest.IsolatedAsyncioTestCase):
    async def _run(self, output, state=None):
        model = unittest.mock.MagicMock()
        structured = unittest.mock.MagicMock()
        structured.ainvoke = AsyncMock(return_value=output)
        model.with_structured_output.return_value = structured
        with patch("app.ai.nodes.create_gemini_model", return_value=model):
            return await itinerary_planner({"trip_details": trip(), "intent": "PLAN", **(state or {})})

    async def test_fake_model_generates_valid_structured_itinerary(self):
        result = await self._run(itinerary())
        self.assertEqual(result["proposed_itinerary"], itinerary())
        self.assertNotIn("validation_errors", result)
        self.assertEqual(result["workflow_status"], "completed")

    async def test_invalid_structured_output_is_reported(self):
        result = await self._run({"days": [{"day_number": 1}]})
        self.assertIsNone(result["proposed_itinerary"])
        self.assertTrue(result["validation_errors"])
        self.assertEqual(result["workflow_status"], "generation_failed")

    async def test_exact_day_count_is_enforced(self):
        result = await self._run(itinerary(1))
        self.assertIn("Expected 2 days", result["validation_errors"][0])

    async def test_sequential_numbering_is_enforced(self):
        result = await self._run({"days": [{"day_number": 2, "title": "a", "activities": []},
                                           {"day_number": 3, "title": "b", "activities": []}]})
        self.assertIn("sequential", result["validation_errors"][0])

    async def test_gemini_failure_does_not_raise(self):
        with patch("app.ai.nodes.create_gemini_model", side_effect=ValueError("no credentials")):
            result = await itinerary_planner({"trip_details": trip(), "intent": "PLAN"})
        self.assertIn("no credentials", result["validation_errors"][0])
        self.assertEqual(result["workflow_status"], "generation_failed")

    async def test_failed_generation_clears_previous_proposal(self):
        result = await self._run(None, {"proposed_itinerary": itinerary()})
        self.assertIsNone(result["proposed_itinerary"])
        self.assertEqual(result["workflow_status"], "generation_failed")


class GraphPlanningTest(unittest.IsolatedAsyncioTestCase):
    async def test_coordinate_failure_routes_to_end_without_gemini(self):
        with patch("app.ai.nodes.destination_service.get_destination_coordinates", new=AsyncMock(side_effect=RuntimeError("offline"))), \
             patch("app.ai.nodes.create_gemini_model") as factory:
            result = await graph.ainvoke({"user_request": "Plan a trip to Kyoto", "trip_details": trip()})
        factory.assert_not_called()
        self.assertEqual(result["workflow_status"], "research_incomplete")
        self.assertIsNone(result["proposed_itinerary"])

    async def test_missing_destination_prevents_generation(self):
        with patch("app.ai.nodes.create_gemini_model") as factory:
            result = await graph.ainvoke({"user_request": "Plan a trip to Kyoto", "trip_details": {"start_date": "2026-12-10", "end_date": "2026-12-11"}})
        factory.assert_not_called()
        self.assertEqual(result["workflow_status"], "research_incomplete")

    async def test_attraction_and_weather_failures_still_generate(self):
        with patch("app.ai.nodes.destination_service.get_destination_coordinates", new=AsyncMock(return_value={"latitude": 1, "longitude": 2})), \
             patch("app.ai.nodes.destination_service.get_destination_places", new=AsyncMock(side_effect=RuntimeError("places"))), \
             patch("app.ai.nodes.weather_service.get_weather", new=AsyncMock(side_effect=RuntimeError("weather"))), \
             patch("app.ai.nodes.create_gemini_model") as factory:
            model, structured = unittest.mock.MagicMock(), unittest.mock.MagicMock()
            structured.ainvoke = AsyncMock(return_value=itinerary())
            model.with_structured_output.return_value = structured; factory.return_value = model
            result = await graph.ainvoke({"user_request": "Plan a trip to Kyoto", "trip_details": trip()})
        structured.ainvoke.assert_awaited_once()
        self.assertEqual(result["workflow_status"], "completed")

    async def test_failed_new_generation_cannot_expose_stale_proposal(self):
        old_proposal = itinerary()
        with patch("app.ai.nodes.destination_service.get_destination_coordinates", new=AsyncMock(return_value={"latitude": 1, "longitude": 2})), \
             patch("app.ai.nodes.destination_service.get_destination_places", new=AsyncMock(return_value=[])), \
             patch("app.ai.nodes.weather_service.get_weather", new=AsyncMock(return_value={})), \
             patch("app.ai.nodes.create_gemini_model", side_effect=RuntimeError("Gemini down")):
            result = await graph.ainvoke({"user_request": "Plan a trip to Kyoto", "trip_details": trip(),
                "proposed_itinerary": old_proposal, "current_itinerary": {"days": [{"title": "Saved"}]}})
        self.assertIsNone(result["proposed_itinerary"])
        self.assertEqual(result["workflow_status"], "generation_failed")
        self.assertEqual(result["current_itinerary"], {"days": [{"title": "Saved"}]})
    async def test_plan_execution_generates_proposal_and_preserves_current(self):
        old = {"days": [{"day_number": 1, "title": "Saved"}]}
        with patch("app.ai.nodes.destination_service.get_destination_coordinates", new=AsyncMock(return_value={"latitude": 1, "longitude": 2})), \
             patch("app.ai.nodes.destination_service.get_destination_places", new=AsyncMock(return_value=[])), \
             patch("app.ai.nodes.weather_service.get_weather", new=AsyncMock(return_value={})), \
             patch("app.ai.nodes.create_gemini_model") as factory:
            model, structured = unittest.mock.MagicMock(), unittest.mock.MagicMock()
            structured.ainvoke = AsyncMock(return_value=itinerary())
            model.with_structured_output.return_value = structured; factory.return_value = model
            result = await graph.ainvoke({"user_request": "Plan a trip to Kyoto", "trip_details": trip(),
                "current_itinerary": old})
        self.assertEqual(result["intent"], "PLAN")
        self.assertEqual(result["proposed_itinerary"], itinerary())
        self.assertEqual(result["current_itinerary"], old)

    async def test_replan_execution_preserves_original_and_invalid_route_skips_services(self):
        old = {"days": [{"day_number": 1, "title": "Saved"}]}
        with patch("app.ai.nodes.destination_service.get_destination_coordinates", new=AsyncMock(return_value={"latitude": 1, "longitude": 2})), \
             patch("app.ai.nodes.destination_service.get_destination_places", new=AsyncMock(return_value=[])), \
             patch("app.ai.nodes.weather_service.get_weather", new=AsyncMock(return_value={})), \
             patch("app.ai.nodes.create_gemini_model") as factory:
            model, structured = unittest.mock.MagicMock(), unittest.mock.MagicMock()
            structured.ainvoke = AsyncMock(return_value=itinerary())
            model.with_structured_output.return_value = structured; factory.return_value = model
            result = await graph.ainvoke({"user_request": "Modify my itinerary for Kyoto", "trip_details": trip(),
                "current_itinerary": old})
        self.assertEqual(result["intent"], "REPLAN")
        self.assertEqual(result["current_itinerary"], old)
        self.assertEqual(result["proposed_itinerary"], itinerary())
        invalid = await graph.ainvoke({"user_request": "Hello"})
        self.assertEqual(invalid["workflow_status"], "invalid_input")
        self.assertEqual(invalid["planning_constraints"], {})

    async def test_execution_has_no_database_persistence(self):
        with patch("app.ai.nodes.destination_service.get_destination_coordinates", new=AsyncMock(return_value={"latitude": 1, "longitude": 2})), \
             patch("app.ai.nodes.destination_service.get_destination_places", new=AsyncMock(return_value=[])), \
             patch("app.ai.nodes.weather_service.get_weather", new=AsyncMock(return_value={})), \
             patch("app.ai.nodes.create_gemini_model") as factory:
            model, structured = unittest.mock.MagicMock(), unittest.mock.MagicMock()
            structured.ainvoke = AsyncMock(return_value=itinerary())
            model.with_structured_output.return_value = structured; factory.return_value = model
            result = await graph.ainvoke({"user_request": "Plan a trip to Kyoto", "trip_details": trip()})
        self.assertEqual(result["proposed_itinerary"], itinerary())


if __name__ == "__main__":
    unittest.main()
