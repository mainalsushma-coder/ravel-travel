"""Unit tests for deterministic budget analysis."""

import json
import unittest
from unittest.mock import patch

from app.ai.nodes import budget_analyzer


def state(**trip_changes):
    trip = {"budget": 12000, "travellers": 2, "start_date": "2026-12-01", "end_date": "2026-12-03"}
    trip.update(trip_changes)
    return {"trip_details": trip, "traveller_preferences": {"travel_style": " relaxed "},
            "destination_context": {"places": [{"name": "Museum"}]}}


class BudgetAnalyzerTest(unittest.TestCase):
    def test_normal_analysis_and_multiple_travellers_and_days(self):
        with patch("app.ai.nodes.create_gemini_model") as model:
            result = budget_analyzer(state())["budget_analysis"]
        model.assert_not_called()
        self.assertEqual(result["allocation_metrics"]["budget_per_traveller"], 6000)
        self.assertEqual(result["allocation_metrics"]["budget_per_traveller_per_day"], 2000)
        self.assertEqual(result["trip_days"], 3)
        self.assertEqual(result["travellers"], 2)
        self.assertEqual(result["assessment_status"], "pricing_unavailable")
        self.assertIsNone(result["estimated_total"])
        self.assertIsNone(result["remaining_budget"])

    def test_multiple_travellers(self):
        result = budget_analyzer(state(travellers=4))["budget_analysis"]
        self.assertEqual(result["allocation_metrics"]["budget_per_traveller"], 3000)
        self.assertEqual(result["allocation_metrics"]["budget_per_traveller_per_day"], 1000)

    def test_one_day_trip(self):
        result = budget_analyzer(state(end_date="2026-12-01"))["budget_analysis"]
        self.assertEqual(result["trip_days"], 1)
        self.assertEqual(result["allocation_metrics"]["budget_per_traveller_per_day"], 6000)

    def test_missing_budget(self):
        result = budget_analyzer(state(budget=None))["budget_analysis"]
        self.assertIsNone(result["input_budget"])
        self.assertIsNone(result["allocation_metrics"]["budget_per_traveller"])
        self.assertIn("valid positive total trip budget", result["missing_data"])

    def test_missing_traveller_count(self):
        result = budget_analyzer(state(travellers=None))["budget_analysis"]
        self.assertIsNone(result["travellers"])
        self.assertIsNone(result["allocation_metrics"]["budget_per_traveller_per_day"])

    def test_invalid_date_range(self):
        result = budget_analyzer(state(start_date="2026-12-03", end_date="2026-12-01"))["budget_analysis"]
        self.assertIsNone(result["trip_days"])
        self.assertIn("end date on or after start date", result["missing_data"])

    def test_missing_dates(self):
        result = budget_analyzer(state(start_date=None, end_date=None))["budget_analysis"]
        self.assertIsNone(result["trip_days"])
        self.assertIn("valid start and end dates", result["missing_data"])

    def test_pricing_information_unavailable_for_every_category(self):
        result = budget_analyzer(state())["budget_analysis"]
        for category in ("accommodation", "transport", "food", "attractions"):
            self.assertIsNone(result["categories"][category]["estimated_cost"])
            self.assertFalse(result["categories"][category]["pricing_available"])
        self.assertIsNone(result["estimated_total"])
        self.assertIsNone(result["remaining_budget"])

    def test_json_serializable(self):
        json.dumps(budget_analyzer(state()))


if __name__ == "__main__":
    unittest.main()
