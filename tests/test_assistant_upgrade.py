"""Focused tests for deterministic assistant routing and structured follow-ups."""
import unittest

from app.routers.assistant import _apply_details, _intent, _missing


class AssistantUpgradeTest(unittest.TestCase):
    def test_routes_recommendations_transport_and_saved_itinerary_refinements(self):
        self.assertEqual(_intent("Suggest restaurants in Goa", False), "recommendation")
        self.assertEqual(_intent("Find a train from Delhi", False), "transport")
        self.assertEqual(_intent("make it cheaper", True), "modification")
        self.assertEqual(_intent("What about transport?", False), "conversation")

    def test_collects_structured_trip_details_across_messages(self):
        details = {}
        _apply_details(details, "Plan a trip from Delhi to Kyoto")
        self.assertEqual(details["destination"], "Kyoto")
        self.assertEqual(details["starting_city"], "Delhi")
        self.assertEqual(_missing(details)[0], "What is your start date? Please use YYYY-MM-DD.")
        _apply_details(details, "from 2027-04-03 to 2027-04-08 for 2 travellers with budget INR 50,000")
        self.assertEqual(details["start_date"], "2027-04-03")
        self.assertEqual(details["end_date"], "2027-04-08")
        self.assertEqual(details["travellers"], 2)
        self.assertEqual(details["budget"], 50000)
        self.assertEqual(_missing(details), [])


if __name__ == "__main__":
    unittest.main()
