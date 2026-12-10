import os
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
from pydantic import ValidationError

from app.schemas.hotels import HotelSearchRequest
from app.services import accommodation_service


class HotelSearchTests(unittest.IsolatedAsyncioTestCase):
    async def _search_with_payload(self, payload):
        response = MagicMock()
        response.json.return_value = payload
        response.raise_for_status.return_value = None
        client = MagicMock()
        client.get = AsyncMock(return_value=response)
        context = MagicMock()
        context.__aenter__ = AsyncMock(return_value=client)
        context.__aexit__ = AsyncMock(return_value=None)
        with patch.dict(os.environ, {"SERPAPI_API_KEY": "test-key"}), \
             patch("app.services.accommodation_service.httpx.AsyncClient", return_value=context) as client_cls:
            results = await accommodation_service.search_hotels(
                "Goa", "2027-01-10", "2027-01-13", 3, "INR"
            )
        return results, client.get, client_cls

    async def test_success_maps_api_fields_and_parameters(self):
        results, get, _ = await self._search_with_payload({"properties": [{
            "name": "Sea View Hotel", "address": "Candolim, Goa", "overall_rating": 4.4,
            "reviews": 312, "rate_per_night": {"lowest": "₹4,500", "extracted_lowest": 4500},
            "total_rate": {"lowest": "₹13,500"}, "images": [{"thumbnail": "https://img.test/h.jpg"}],
            "link": "https://example.test/book",
        }]})
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].name, "Sea View Hotel")
        self.assertEqual(results[0].price_per_night, "₹4,500")
        params = get.await_args.kwargs["params"]
        self.assertEqual({k: params[k] for k in ("engine", "q", "check_in_date", "check_out_date", "adults", "currency")}, {
            "engine": "google_hotels", "q": "Goa", "check_in_date": "2027-01-10",
            "check_out_date": "2027-01-13", "adults": 3, "currency": "INR",
        })
        self.assertEqual(params["api_key"], "test-key")

    async def test_missing_api_key(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(accommodation_service.HotelSearchUnavailable):
                await accommodation_service.search_hotels("Goa", "2027-01-10", "2027-01-13")

    async def test_timeout_and_api_error(self):
        context = MagicMock()
        context.__aenter__ = AsyncMock(side_effect=httpx.TimeoutException("timed out"))
        context.__aexit__ = AsyncMock(return_value=None)
        with patch.dict(os.environ, {"SERPAPI_API_KEY": "test-key"}), \
             patch("app.services.accommodation_service.httpx.AsyncClient", return_value=context):
            with self.assertRaises(accommodation_service.HotelSearchTimeout):
                await accommodation_service.search_hotels("Goa", "2027-01-10", "2027-01-13")

        response = MagicMock()
        response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "bad status", request=httpx.Request("GET", "https://serpapi.com"),
            response=httpx.Response(500),
        )
        client = MagicMock()
        client.get = AsyncMock(return_value=response)
        context.__aenter__ = AsyncMock(return_value=client)
        with patch.dict(os.environ, {"SERPAPI_API_KEY": "test-key"}), \
             patch("app.services.accommodation_service.httpx.AsyncClient", return_value=context):
            with self.assertRaises(accommodation_service.HotelSearchError):
                await accommodation_service.search_hotels("Goa", "2027-01-10", "2027-01-13")

    async def test_empty_results(self):
        results, _, _ = await self._search_with_payload({"properties": []})
        self.assertEqual(results, [])

    def test_invalid_date_ranges(self):
        with self.assertRaises(ValidationError):
            HotelSearchRequest(destination="Goa", check_in_date="2027-01-13", check_out_date="2027-01-10")
        with self.assertRaises(ValidationError):
            HotelSearchRequest(destination="Goa", check_in_date="not-a-date", check_out_date="2027-01-10")

    async def test_missing_optional_fields_are_not_invented(self):
        results, _, _ = await self._search_with_payload({"properties": [{"name": "Simple Inn"}]})
        self.assertEqual(len(results), 1)
        self.assertIsNone(results[0].location)
        self.assertIsNone(results[0].rating)
        self.assertIsNone(results[0].review_count)
        self.assertIsNone(results[0].price_per_night)
        self.assertIsNone(results[0].thumbnail)
        self.assertIsNone(results[0].booking_link)


if __name__ == "__main__":
    unittest.main()
