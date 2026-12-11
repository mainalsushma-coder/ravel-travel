import os
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret")

import httpx
from fastapi.testclient import TestClient
from app.main import app
from app.services import transport_service as service


SAMPLE = {"success": True, "data": [{
    "trainNo": "12556", "trainName": "GORAKHDHAM EXP", "fromStation": "NDLS", "toStation": "GD",
    "fromStationName": "NEW DELHI", "toStationName": "GONDA JN", "departure": "21:25", "arrival": "07:00",
    "durationMin": 575, "durationStr": "9:35", "runningDays": ["Mon", "Tue"], "distance": "631", "estimatedFare": 372,
}]}


class FakeProvider:
    source = "test train provider"

    def __init__(self, payload):
        self.payload = payload
        self.args = None

    async def search(self, origin, destination, journey_date):
        self.args = (origin, destination, journey_date)
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


class TrainServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_success_normalizes_documented_fields_and_marks_estimated_fare(self):
        provider = FakeProvider(SAMPLE)
        result = await service.search_trains("NDLS", "GD", "2027-01-10", provider)
        self.assertEqual(result.status, "results")
        self.assertEqual(result.source, "test train provider")
        self.assertEqual(provider.args, ("NDLS", "GD", "2027-01-10"))
        train = result.results[0]
        self.assertEqual(train.train_number, "12556")
        self.assertEqual(train.departure_station, "NEW DELHI")
        self.assertEqual(train.duration_minutes, 575)
        self.assertEqual(train.running_days, ["Mon", "Tue"])
        self.assertEqual(train.distance_km, 631)
        self.assertEqual(train.estimated_fare, 372)
        self.assertIsNone(train.classes)
        self.assertIsNone(train.availability)

    async def test_no_results(self):
        result = await service.search_trains("NDLS", "GD", "2027-01-10", FakeProvider({"success": True, "data": []}))
        self.assertEqual(result.status, "no_results")
        self.assertEqual(result.results, [])

    async def test_station_search_normalizes_provider_matches(self):
        class StationProvider:
            async def search_stations(self, query):
                self.query = query
                return {"success": True, "data": [{"stationCode": "SBC", "stationName": "KSR Bengaluru City", "city": "Bengaluru"}]}
        provider = StationProvider()
        stations = await service.search_stations("Bengaluru", provider)
        self.assertEqual(provider.query, "Bengaluru")
        self.assertEqual(stations, [{"code": "SBC", "name": "KSR Bengaluru City", "city": "Bengaluru"}])

    async def test_station_search_rejects_malformed_provider_records(self):
        class StationProvider:
            async def search_stations(self, query):
                return {"success": True, "data": [{"name": "Bengaluru"}]}
        with self.assertRaises(service.TrainSearchMalformedResponse):
            await service.search_stations("Bengaluru", StationProvider())

    async def test_malformed_provider_payloads(self):
        for payload in ([], {"success": True}, {"success": True, "data": ["bad"]}, {"success": True, "data": [{"durationMin": "long"}]}):
            with self.subTest(payload=payload), self.assertRaises(service.TrainSearchMalformedResponse):
                await service.search_trains("NDLS", "GD", "2027-01-10", FakeProvider(payload))

    async def test_missing_key_and_provider_failures(self):
        with patch.dict(os.environ, {"RAIL_API_KEY": ""}):
            with self.assertRaises(service.TrainSearchUnavailable):
                await service.IRCTCDevTrainProvider().search("NDLS", "GD", "2027-01-10")
        for error, expected in ((service.TrainSearchTimeout("timeout"), service.TrainSearchTimeout), (service.TrainSearchError("provider error"), service.TrainSearchError)):
            with self.subTest(error=error), self.assertRaises(expected):
                await service.search_trains("NDLS", "GD", "2027-01-10", FakeProvider(error))

    async def test_http_adapter_sends_configured_key_and_maps_timeout_and_errors(self):
        response = MagicMock()
        response.json.return_value = SAMPLE
        response.raise_for_status.return_value = None
        client = MagicMock()
        client.get = AsyncMock(return_value=response)
        context = MagicMock()
        context.__aenter__ = AsyncMock(return_value=client)
        context.__aexit__ = AsyncMock(return_value=None)
        with patch.dict(os.environ, {"RAIL_API_KEY": "secret", "RAIL_API_BASE_URL": "https://rail.test/"}), patch("httpx.AsyncClient", return_value=context):
            await service.IRCTCDevTrainProvider().search("NDLS", "GD", "2027-01-10")
        self.assertEqual(client.get.await_args.args[0], "https://rail.test/api/v1/trains/search")
        self.assertEqual(client.get.await_args.kwargs["headers"]["x-api-key"], "secret")
        self.assertEqual(client.get.await_args.kwargs["params"], {"from": "NDLS", "to": "GD", "date": "2027-01-10"})
        self.assertEqual(context.__aenter__.call_count, 1)

        context = MagicMock()
        context.__aenter__ = AsyncMock(side_effect=httpx.TimeoutException("timeout"))
        context.__aexit__ = AsyncMock(return_value=None)
        with patch.dict(os.environ, {"RAIL_API_KEY": "secret"}), patch("httpx.AsyncClient", return_value=context):
            with self.assertRaises(service.TrainSearchTimeout):
                await service.IRCTCDevTrainProvider().search("NDLS", "GD", "2027-01-10")

        response.raise_for_status.side_effect = httpx.HTTPStatusError("bad", request=httpx.Request("GET", "https://rail.test"), response=httpx.Response(503))
        client.get = AsyncMock(return_value=response)
        context = MagicMock()
        context.__aenter__ = AsyncMock(return_value=client)
        context.__aexit__ = AsyncMock(return_value=None)
        with patch.dict(os.environ, {"RAIL_API_KEY": "secret"}), patch("httpx.AsyncClient", return_value=context):
            with self.assertRaises(service.TrainSearchUnavailable):
                await service.IRCTCDevTrainProvider().search("NDLS", "GD", "2027-01-10")

    async def test_station_autocomplete_uses_provider_endpoint_and_same_auth_header(self):
        response = MagicMock()
        response.json.return_value = {"success": True, "data": []}
        response.raise_for_status.return_value = None
        client = MagicMock()
        client.get = AsyncMock(return_value=response)
        context = MagicMock()
        context.__aenter__ = AsyncMock(return_value=client)
        context.__aexit__ = AsyncMock(return_value=None)
        with patch.dict(os.environ, {"RAIL_API_KEY": "secret", "RAIL_API_BASE_URL": "https://rail.test/"}), patch("httpx.AsyncClient", return_value=context):
            await service.IRCTCDevTrainProvider().search_stations("Bengaluru")
        self.assertEqual(client.get.await_args.args[0], "https://rail.test/api/v1/trains/stations")
        self.assertEqual(client.get.await_args.kwargs["params"], {"q": "Bengaluru"})
        self.assertEqual(client.get.await_args.kwargs["headers"]["x-api-key"], "secret")


class TrainRouteValidationTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_invalid_station_codes_and_dates_are_rejected(self):
        for query in (
            "origin=New+Delhi&destination=GD&journey_date=2027-01-10",
            "origin=NDLS&destination=NDLS&journey_date=2027-01-10",
            "origin=NDLS&destination=GD&journey_date=not-a-date",
            "origin=NDLS&destination=GD&journey_date=2020-01-10",
        ):
            with self.subTest(query=query):
                self.assertEqual(self.client.get(f"/api/transport/trains/search?{query}").status_code, 422)

    def test_station_endpoint_requires_two_characters_and_returns_provider_results(self):
        self.assertEqual(self.client.get("/api/transport/trains/stations?q=a").status_code, 422)
        class StationProvider:
            async def search_stations(self, query):
                return {"success": True, "data": [{"code": "MAS", "name": "Chennai Central", "city": "Chennai"}]}
        from unittest.mock import AsyncMock
        with patch.object(service, "search_stations", new=AsyncMock(return_value=[{"code": "MAS", "name": "Chennai Central", "city": "Chennai"}])):
            response = self.client.get("/api/transport/trains/stations?q=Chennai")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["results"][0]["code"], "MAS")


if __name__ == "__main__":
    unittest.main()
