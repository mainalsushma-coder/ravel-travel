"""Unit coverage for deterministic itinerary validation."""

import unittest

from app.ai.graph import initialize_workflow
from app.ai.nodes import itinerary_validator


def valid_state(**changes):
    state = {
        "workflow_status": "completed",
        "trip_details": {"start_date": "2026-12-01", "end_date": "2026-12-02"},
        "proposed_itinerary": {"days": [
            {"day_number": 1, "title": "Arrival", "description": "Arrive", "activities": ["Check in"]},
            {"day_number": 2, "title": "Explore", "description": "Walk", "activities": ["Visit park"]},
        ]},
        "destination_context": {"places": [{"name": "Park"}]},
        "weather_context": {"condition": "Clear"},
        "budget_analysis": {"categories": {name: {"pricing_available": False} for name in
            ("accommodation", "transport", "food", "attractions")}},
        "validation_errors": [],
    }
    state.update(changes)
    return state


class ItineraryValidatorTest(unittest.TestCase):
    def test_valid_itinerary_passes_with_pricing_warnings_only(self):
        result = itinerary_validator(valid_state())
        self.assertEqual(result["workflow_status"], "completed")
        self.assertEqual(result["validation_errors"], [])
        self.assertEqual(len(result["validation_warnings"]), 4)

    def test_wrong_day_count_is_fatal(self):
        state = valid_state()
        state["proposed_itinerary"]["days"].pop()
        result = itinerary_validator(state)
        self.assertEqual(result["workflow_status"], "validation_failed")
        self.assertIn("Expected 2 days", result["validation_errors"][0])

    def test_nonsequential_day_numbers_are_fatal(self):
        state = valid_state()
        state["proposed_itinerary"]["days"][1]["day_number"] = 3
        result = itinerary_validator(state)
        self.assertEqual(result["workflow_status"], "validation_failed")
        self.assertIn("sequential", result["validation_errors"][0])

    def test_blank_title_is_fatal(self):
        state = valid_state()
        state["proposed_itinerary"]["days"][0]["title"] = "   "
        result = itinerary_validator(state)
        self.assertEqual(result["workflow_status"], "validation_failed")
        self.assertIn("blank title", result["validation_errors"][0])

    def test_empty_activities_are_fatal(self):
        state = valid_state()
        state["proposed_itinerary"]["days"][0]["activities"] = []
        result = itinerary_validator(state)
        self.assertEqual(result["workflow_status"], "validation_failed")
        self.assertIn("no usable activities", result["validation_errors"][0])

    def test_blank_activity_entries_warn_when_other_activities_are_usable(self):
        state = valid_state()
        state["proposed_itinerary"]["days"][0]["activities"] = ["  ", "Check in"]
        result = itinerary_validator(state)
        self.assertEqual(result["workflow_status"], "completed")
        self.assertIn("blank activity entries", result["validation_warnings"][0])

    def test_missing_proposal_is_fatal_when_generation_was_expected(self):
        result = itinerary_validator(valid_state(proposed_itinerary=None))
        self.assertEqual(result["workflow_status"], "validation_failed")
        self.assertIn("missing", result["validation_errors"][0])

    def test_generation_failed_status_is_preserved(self):
        result = itinerary_validator(valid_state(workflow_status="generation_failed",
            proposed_itinerary=None, validation_errors=["Itinerary generation failed: offline"]))
        self.assertEqual(result["workflow_status"], "generation_failed")
        self.assertEqual(result["validation_errors"], ["Itinerary generation failed: offline"])

    def test_missing_research_and_pricing_warn_without_invalidating(self):
        result = itinerary_validator(valid_state(destination_context={}, weather_context={}, budget_analysis={}))
        self.assertEqual(result["workflow_status"], "completed")
        self.assertTrue(any("Attraction research" in warning for warning in result["validation_warnings"]))
        self.assertTrue(any("Weather" in warning for warning in result["validation_warnings"]))
        self.assertTrue(any("accommodation" in warning.lower() for warning in result["validation_warnings"]))
        self.assertFalse(result["validation_errors"])

    def test_initialize_clears_warnings_between_executions(self):
        result = initialize_workflow({"validation_warnings": ["stale warning"]})
        self.assertEqual(result["validation_warnings"], [])


if __name__ == "__main__":
    unittest.main()
