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
        weather_service._rate_limit_cooldowns.clear()
        weather_service._inflight_requests.clear()
        weather_service._met_cache.clear()
        weather_service._met_attempts.clear()
        self.client_class = httpx.AsyncClient
        self.calls = []

    async def asyncTearDown(self):
        # Ensure no in-flight task from a failed assertion leaks into another test.
        for task in weather_service._inflight_requests.values():
            if not task.done():
                task.cancel()
        weather_service._inflight_requests.clear()
        weather_service._weather_cache.clear()
        weather_service._rate_limit_cooldowns.clear()
        weather_service._met_cache.clear()
        weather_service._met_attempts.clear()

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
                stale = await weather_service.get_weather(1, 2)
                during_cooldown = await weather_service.get_weather(1, 2)
                return first, stale, during_cooldown

            first, fallback, during_cooldown = await self._with_handler(handler, call_rate_limited)
        self.assertEqual(len(self.calls), 3)
        self.assertEqual(fallback, first)
        self.assertEqual(during_cooldown, first)

    async def test_cold_cache_rate_limit_cools_down_without_repeated_upstream_calls(self):
        async def handler(request):
            return httpx.Response(429, request=request)

        async def retry_during_cooldown():
            with self.assertRaises(OpenMeteoStatusFailure):
                await weather_service.get_weather(1, 2)
            with self.assertRaises(OpenMeteoStatusFailure):
                await weather_service.get_weather(1, 2)

        await self._with_handler(handler, retry_during_cooldown)
        self.assertEqual(len(self.calls), 2)

    async def test_cold_cache_retries_after_rate_limit_cooldown_expires(self):
        now = [100.0]
        with patch.object(weather_service, "_monotonic", side_effect=lambda: now[0]):
            async def handler(request):
                if "open-meteo" in request.url.host:
                    count = len([r for r in self.calls if "open-meteo" in r.url.host])
                    if count == 1:
                        return httpx.Response(429, request=request)
                    return httpx.Response(200, json=VALID_RESPONSE, request=request)
                return httpx.Response(503, request=request)

            async def retry_after_cooldown():
                with self.assertRaises(OpenMeteoStatusFailure):
                    await weather_service.get_weather(1, 2)
                now[0] += weather_service.RATE_LIMIT_COOLDOWN_SECONDS
                return await weather_service.get_weather(1, 2)

            result = await self._with_handler(handler, retry_after_cooldown)
        self.assertEqual(len(self.calls), 3)
        self.assertEqual(result["temperature"], 30)
        self.assertNotIn((1.0, 2.0), weather_service._rate_limit_cooldowns)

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

    async def test_open_meteo_success_does_not_call_fallback(self):
        async def handler(request):
            return httpx.Response(200, json=VALID_RESPONSE, request=request)
        result = await self._with_handler(handler, lambda: weather_service.get_weather(1, 2))
        self.assertEqual(result["temperature"], 30)
        self.assertEqual(len(self.calls), 1)
        self.assertIn("open-meteo", self.calls[0].url.host)

    async def test_429_calls_and_normalizes_met_norway(self):
        met_body = {"properties": {"timeseries": [
            {"time": "2026-12-12T00:00:00Z", "data": {
                "instant": {"details": {"air_temperature": 18, "relative_humidity": 60,
                                          "wind_speed": 4}},
                "next_1_hours": {"summary": {"symbol_code": "partlycloudy_day"},
                                  "details": {"precipitation_amount": 0.2}},
                "next_6_hours": {"summary": {"symbol_code": "partlycloudy_day"},
                                  "details": {"precipitation_amount": 0.5}},
            }},
            {"time": "2026-12-12T06:00:00Z", "data": {
                "instant": {"details": {"air_temperature": 20}},
                "next_6_hours": {"summary": {"symbol_code": "clearsky_day"}, "details": {}}
            }}
        ]}}
        async def handler(request):
            if "open-meteo" in request.url.host:
                return httpx.Response(429, request=request)
            return httpx.Response(200, json=met_body, headers={
                "Expires": "Wed, 12 Dec 2026 03:00:00 GMT",
                "Last-Modified": "Wed, 12 Dec 2026 00:00:00 GMT",
            }, request=request)
        result = await self._with_handler(handler, lambda: weather_service.get_weather(1, 2))
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(result["temperature"], 18)
        self.assertEqual(result["humidity"], 60)
        self.assertEqual(result["wind_speed"], 4)
        self.assertEqual(result["precipitation"], 0.2)
        self.assertEqual(result["condition"], "Partly cloudy")
        self.assertIsNone(result["feels_like"])
        self.assertIsNone(result["forecast"][0]["precipitation_probability"])
        self.assertIn("github.com/mainalsushma-coder/ravel-travel", self.calls[1].headers["user-agent"])

    async def test_met_cache_reused_and_conditional_304_keeps_cached_document(self):
        now = [1000.0]
        met_body = {"properties": {"timeseries": [{"time": "2026-12-12T00:00:00Z", "data": {
            "instant": {"details": {"air_temperature": 16}},
            "next_1_hours": {"summary": {"symbol_code": "clearsky_day"}, "details": {}}
        }}]}}
        async def handler(request):
            if "open-meteo" in request.url.host:
                return httpx.Response(429, request=request)
            if len([r for r in self.calls if "met.no" in r.url.host]) == 1:
                return httpx.Response(200, json=met_body,
                    headers={"Expires": "Thu, 01 Jan 1970 00:00:00 GMT", "Last-Modified": "Wed, 12 Dec 2026 00:00:00 GMT"}, request=request)
            self.assertEqual(request.headers.get("if-modified-since"), "Wed, 12 Dec 2026 00:00:00 GMT")
            return httpx.Response(304, headers={"Expires": "Thu, 01 Jan 1970 00:00:00 GMT"}, request=request)
        with patch.object(weather_service, "_monotonic", side_effect=lambda: now[0]):
            async def twice():
                first = await weather_service.get_weather(1, 2)
                self.assertEqual(await weather_service.get_weather(1, 2), first)
                now[0] += weather_service.MET_MIN_INTERVAL_SECONDS
                weather_service._weather_cache.clear()
                weather_service._rate_limit_cooldowns.clear()
                second = await weather_service.get_weather(1, 2)
                return first, second
            first, second = await self._with_handler(handler, twice)
        self.assertEqual(first, second)
        self.assertEqual(len([r for r in self.calls if "met.no" in r.url.host]), 2)

    async def test_fallback_malformed_response_is_not_cached_and_both_fail_cold(self):
        async def handler(request):
            if "open-meteo" in request.url.host:
                return httpx.Response(429, request=request)
            return httpx.Response(200, json={"properties": {"timeseries": []}}, request=request)
        with self.assertRaises(OpenMeteoStatusFailure):
            await self._with_handler(handler, lambda: weather_service.get_weather(3, 4))
        self.assertFalse(weather_service._met_cache)

    async def test_provider_failures_use_stale_weather(self):
        weather_service._weather_cache[(3.0, 4.0)] = (0, {"temperature": 22})
        async def handler(request):
            return httpx.Response(429 if "open-meteo" in request.url.host else 503, request=request)
        result = await self._with_handler(handler, lambda: weather_service.get_weather(3, 4))
        self.assertEqual(result["temperature"], 22)


if __name__ == "__main__":
    unittest.main()
