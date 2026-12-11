import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.services.provider_errors import (
    GeoapifyFailure, InvalidProviderResponse, OpenMeteoStatusFailure,
    ProviderNetworkFailure,
)


class DestinationWeatherApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_weather_endpoint_returns_current_and_daily_forecast(self):
        location = {"destination": "Agra, India", "latitude": 27.17, "longitude": 78.01}
        weather = {"temperature": 24, "condition": "Clear sky", "wind_speed": 8,
                   "forecast": [{"date": "2027-01-10", "condition": "Clear sky", "temperature_min": 12,
                                 "temperature_max": 25, "precipitation_probability": 5}]}
        with patch("app.routers.destination.get_destination_coordinates", new=AsyncMock(return_value=location)), \
             patch("app.routers.destination.get_weather", new=AsyncMock(return_value=weather)):
            response = self.client.get("/destinations/Agra/weather")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["weather"]["forecast"][0]["date"], "2027-01-10")
        self.assertEqual(response.json()["weather"]["forecast"][0]["precipitation_probability"], 5)

    def test_weather_endpoint_reports_geocoding_and_provider_failures(self):
        with patch("app.routers.destination.get_destination_coordinates", new=AsyncMock(side_effect=ValueError("Destination not found"))):
            self.assertEqual(self.client.get("/destinations/Unknown/weather").status_code, 404)
        with patch("app.routers.destination.get_destination_coordinates", new=AsyncMock(return_value={"destination": "Agra", "latitude": 1, "longitude": 2})), \
             patch("app.routers.destination.get_weather", new=AsyncMock(side_effect=RuntimeError("provider down"))):
            response = self.client.get("/destinations/Agra/weather")
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["detail"], "Unable to retrieve weather")

    def test_weather_endpoint_preserves_gateway_contract_for_upstream_failures(self):
        location = {"destination": "Agra", "latitude": 1, "longitude": 2}
        cases = (GeoapifyFailure, OpenMeteoStatusFailure, ProviderNetworkFailure,
                 InvalidProviderResponse)
        for failure in cases:
            with self.subTest(failure=failure.__name__), \
                 patch("app.routers.destination.get_destination_coordinates", new=AsyncMock(return_value=location)), \
                 patch("app.routers.destination.get_weather", new=AsyncMock(side_effect=failure("safe message"))):
                response = self.client.get("/destinations/Agra/weather")
            self.assertEqual(response.status_code, 502)
            self.assertEqual(response.json()["detail"], "Weather service unavailable")

    def test_geoapify_failure_remains_distinguishable_from_weather_failure(self):
        with patch("app.routers.destination.get_destination_coordinates", new=AsyncMock(side_effect=GeoapifyFailure("safe message"))):
            response = self.client.get("/destinations/Agra/weather")
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["detail"], "Weather service unavailable")


if __name__ == "__main__":
    unittest.main()
