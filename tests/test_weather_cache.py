import asyncio
import unittest
from unittest.mock import patch

import httpx

from app.services import weather_service
from app.services.provider_errors import InvalidProviderResponse, OpenMeteoStatusFailure


VALID_RESPONSE = {
    "timezone": "Asia/Kolkata",
    "current": {
        "temperature_2m": 30, "apparent_temperature": 33,
        "relative_humidity_2m": 70, "wind_speed_10m": 8,
        "precipitation": 0, "weather_code": 1, "is_day": 1,
    },
    "daily": {
        "time": ["2026-12-12"], "weather_code": [0],
        "temperature_2m_max": [31], "temperature_2m_min": [24],
        "precipitation_probability_max": [5],
    },
}


class WeatherCacheTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        weather_service._weather_cache.clear()
        weather_service._inflight_requests.clear()
        self.client_class = httpx.AsyncClient
        self.calls = []

    async def asyncTearDown(self):
        # Ensure no in-flight task from a failed assertion leaks into another test.
        for task in weather_service._inflight_requests.values():
            if not task.done():
                task.cancel()
        weather_service._inflight_requests.clear()
        weather_service._weather_cache.clear()

    async def _with_handler(self, handler, call):
        async def recording_handler(request):
            self.calls.append(request)
            return await handler(request)

        with patch.object(
            weather_service.httpx, "AsyncClient",
            side_effect=lambda **kwargs: self.client_class(
                transport=httpx.MockTransport(recording_handler), **kwargs
            ),
        ):
            return await call()

    async def test_first_request_and_repeated_request_use_cache(self):
        async def handler(request):
            return httpx.Response(200, json=VALID_RESPONSE, request=request)

        async def call_twice():
            first = await weather_service.get_weather(15.5, 73.8)
            second = await weather_service.get_weather(15.5, 73.8)
            return first, second

        first, second = await self._with_handler(handler, call_twice)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(first, second)
        self.assertEqual(first["temperature"], 30)

    async def test_rounded_coordinates_share_cache_but_other_coordinates_do_not(self):
        async def handler(request):
            return httpx.Response(200, json=VALID_RESPONSE, request=request)

        async def call_locations():
            await weather_service.get_weather(15.501, 73.801)
            await weather_service.get_weather(15.504, 73.804)
            await weather_service.get_weather(16.5, 73.8)

        await self._with_handler(handler, call_locations)
        self.assertEqual(len(self.calls), 2)

    async def test_expired_cache_triggers_new_request(self):
        now = [100.0]
        with patch.object(weather_service, "_monotonic", side_effect=lambda: now[0]):
            async def handler(request):
                return httpx.Response(200, json=VALID_RESPONSE, request=request)

            async def call_expired():
                await weather_service.get_weather(1, 2)
                now[0] += weather_service.CACHE_TTL_SECONDS
                await weather_service.get_weather(1, 2)

            await self._with_handler(handler, call_expired)
        self.assertEqual(len(self.calls), 2)

    async def test_rate_limit_returns_stale_cached_data(self):
        now = [100.0]
        with patch.object(weather_service, "_monotonic", side_effect=lambda: now[0]):
            async def handler(request):
                if len(self.calls) == 1:
                    return httpx.Response(200, json=VALID_RESPONSE, request=request)
                return httpx.Response(429, request=request)

            async def call_rate_limited():
                first = await weather_service.get_weather(1, 2)
                now[0] += weather_service.CACHE_TTL_SECONDS
                return first, await weather_service.get_weather(1, 2)

            first, fallback = await self._with_handler(handler, call_rate_limited)
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(fallback, first)

    async def test_rate_limit_without_cache_still_fails(self):
        async def handler(request):
            return httpx.Response(429, request=request)

        with self.assertRaises(OpenMeteoStatusFailure):
            await self._with_handler(handler, lambda: weather_service.get_weather(1, 2))
        self.assertEqual(len(self.calls), 1)

    async def test_malformed_response_is_not_cached(self):
        async def handler(request):
            if len(self.calls) == 1:
                return httpx.Response(200, json={"current": {}, "daily": {}}, request=request)
            return httpx.Response(200, json=VALID_RESPONSE, request=request)

        async def retry_after_malformed():
            with self.assertRaises(InvalidProviderResponse):
                await weather_service.get_weather(1, 2)
            return await weather_service.get_weather(1, 2)

        result = await self._with_handler(handler, retry_after_malformed)
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(result["temperature"], 30)

    async def test_concurrent_requests_share_one_upstream_call(self):
        gate = asyncio.Event()

        async def handler(request):
            await gate.wait()
            return httpx.Response(200, json=VALID_RESPONSE, request=request)

        async def concurrent_calls():
            requests = [asyncio.create_task(weather_service.get_weather(1, 2)) for _ in range(5)]
            while not self.calls:
                await asyncio.sleep(0)
            gate.set()
            return await asyncio.gather(*requests)

        results = await self._with_handler(handler, concurrent_calls)
        self.assertEqual(len(self.calls), 1)
        self.assertTrue(all(result == results[0] for result in results))


if __name__ == "__main__":
    unittest.main()
