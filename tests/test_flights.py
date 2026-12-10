import os
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import httpx

from app.services import transport_service


def sample_option():
    return {
        "flights": [{
            "airline": "Air Example", "airline_logo": "https://img.test/logo.png",
            "flight_number": "AX 123", "travel_class": "Economy",
            "departure_airport": {"name": "Indira Gandhi International Airport", "id": "DEL", "time": "2027-01-10 10:00"},
            "arrival_airport": {"name": "Chhatrapati Shivaji Maharaj International Airport", "id": "BOM", "time": "2027-01-10 12:15"},
            "duration": 135,
        }],
        "total_duration": 135, "price": 5600, "booking_token": "provider-token",
    }


class FlightSearchTests(unittest.IsolatedAsyncioTestCase):
    async def _search(self, payload, return_date=None):
        response = MagicMock()
        response.json.return_value = payload
        response.raise_for_status.return_value = None
        client = MagicMock()
        client.get = AsyncMock(return_value=response)
        context = MagicMock()
        context.__aenter__ = AsyncMock(return_value=client)
        context.__aexit__ = AsyncMock(return_value=None)
        with patch.dict(os.environ, {"SERPAPI_API_KEY": "test-key"}), \
             patch("httpx.AsyncClient", return_value=context) as client_cls:
            result = await transport_service.search_flights("DEL", "BOM", "2027-01-10", return_date, 2)
        return result, client.get, client_cls

    async def test_success_normalizes_both_result_groups(self):
        result, get, client_cls = await self._search({"best_flights": [sample_option()], "other_flights": [sample_option()]}, "2027-01-15")
        self.assertEqual(result.status, "results")
        self.assertEqual(len(result.results), 2)
        option = result.results[0]
        self.assertEqual(option.airline, "Air Example")
        self.assertEqual(option.airline_logo, "https://img.test/logo.png")
        self.assertEqual(option.segments[0].flight_number, "AX 123")
        self.assertEqual(option.segments[0].departure.code, "DEL")
        self.assertEqual(option.segments[0].arrival.timestamp, "2027-01-10 12:15")
        self.assertEqual(option.total_duration_minutes, 135)
        self.assertEqual(option.stops, 0)
        self.assertEqual(option.price, 5600)
        self.assertEqual(option.currency, "INR")
        self.assertEqual(option.travel_class, "Economy")
        self.assertEqual(option.booking_token, "provider-token")
        self.assertIsNotNone(result.retrieved_at)
        params = get.await_args.kwargs["params"]
        self.assertEqual({k: params[k] for k in ("engine", "departure_id", "arrival_id", "outbound_date", "return_date", "adults", "currency", "hl", "gl", "type")}, {
            "engine": "google_flights", "departure_id": "DEL", "arrival_id": "BOM",
            "outbound_date": "2027-01-10", "return_date": "2027-01-15", "adults": 2,
            "currency": "INR", "hl": "en", "gl": "in", "type": 1,
        })
        self.assertEqual(client_cls.call_args.kwargs["timeout"], transport_service.FLIGHT_TIMEOUT_SECONDS)
        self.assertEqual(params["api_key"], "test-key")

    async def test_one_way_search_uses_type_two_without_return_date(self):
        _, get, _ = await self._search({"best_flights": [sample_option()], "other_flights": []})
        params = get.await_args.kwargs["params"]
        self.assertEqual(params["type"], 2)
        self.assertNotIn("return_date", params)

    async def test_missing_api_key(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(transport_service.FlightSearchUnavailable):
                await transport_service.search_flights("DEL", "BOM", "2027-01-10")

    async def test_timeout(self):
        context = MagicMock()
        context.__aenter__ = AsyncMock(side_effect=httpx.TimeoutException("timeout"))
        context.__aexit__ = AsyncMock(return_value=None)
        with patch.dict(os.environ, {"SERPAPI_API_KEY": "test-key"}), patch("httpx.AsyncClient", return_value=context):
            with self.assertRaises(transport_service.FlightSearchTimeout):
                await transport_service.search_flights("DEL", "BOM", "2027-01-10")

    async def test_provider_http_and_api_errors(self):
        response = MagicMock()
        response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "bad status", request=httpx.Request("GET", "https://serpapi.com"), response=httpx.Response(500)
        )
        client = MagicMock()
        client.get = AsyncMock(return_value=response)
        context = MagicMock()
        context.__aenter__ = AsyncMock(return_value=client)
        context.__aexit__ = AsyncMock(return_value=None)
        with patch.dict(os.environ, {"SERPAPI_API_KEY": "test-key"}), patch("httpx.AsyncClient", return_value=context):
            with self.assertRaises(transport_service.FlightSearchError):
                await transport_service.search_flights("DEL", "BOM", "2027-01-10")
        response = MagicMock()
        response.raise_for_status.return_value = None
        response.json.return_value = {"error": "invalid API key"}
        client = MagicMock()
        client.get = AsyncMock(return_value=response)
        context = MagicMock()
        context.__aenter__ = AsyncMock(return_value=client)
        context.__aexit__ = AsyncMock(return_value=None)
        with patch.dict(os.environ, {"SERPAPI_API_KEY": "test-key"}), patch("httpx.AsyncClient", return_value=context):
            with self.assertRaises(transport_service.FlightSearchError):
                await transport_service.search_flights("DEL", "BOM", "2027-01-10")

    async def test_provider_json_error(self):
        response = MagicMock()
        response.raise_for_status.return_value = None
        response.json.side_effect = ValueError("invalid JSON")
        client = MagicMock()
        client.get = AsyncMock(return_value=response)
        context = MagicMock()
        context.__aenter__ = AsyncMock(return_value=client)
        context.__aexit__ = AsyncMock(return_value=None)
        with patch.dict(os.environ, {"SERPAPI_API_KEY": "test-key"}), patch("httpx.AsyncClient", return_value=context):
            with self.assertRaises(transport_service.FlightSearchError):
                await transport_service.search_flights("DEL", "BOM", "2027-01-10")

    async def test_empty_results(self):
        result, _, _ = await self._search({"best_flights": [], "other_flights": []})
        self.assertEqual(result.status, "no_results")
        self.assertEqual(result.results, [])
        self.assertTrue(result.limitations)

    async def test_malformed_response(self):
        for payload in ({"best_flights": "invalid", "other_flights": []}, {"best_flights": [{"flights": "invalid"}], "other_flights": []}, []):
            with self.subTest(payload=payload):
                with self.assertRaises(transport_service.FlightSearchMalformedResponse):
                    await self._search(payload)


if __name__ == "__main__":
    unittest.main()
