import unittest
from unittest.mock import patch

import httpx

from app.services import destination_service, weather_service
from app.services.provider_errors import (
    GeoapifyFailure, InvalidProviderResponse, OpenMeteoStatusFailure,
    ProviderNetworkFailure,
)


class ProviderErrorTests(unittest.IsolatedAsyncioTestCase):
    async def _with_mock_response(self, module, handler, call):
        client_class = httpx.AsyncClient
        with patch.object(module.httpx, "AsyncClient", side_effect=lambda **kwargs: client_class(
            transport=httpx.MockTransport(handler), **kwargs
        )):
            return await call()

    async def test_geoapify_http_status_is_identified_and_logs_no_key_or_url(self):
        async def handler(request):
            self.assertIn("apiKey=test-key", str(request.url))
            return httpx.Response(403, request=request)

        with patch.object(destination_service, "GEOAPIFY_API_KEY", "test-key"):
            with self.assertLogs(destination_service.logger, level="ERROR") as captured:
                with self.assertRaises(GeoapifyFailure):
                    await self._with_mock_response(destination_service, handler,
                                                   lambda: destination_service.get_destination_coordinates("Goa"))
        logged = " ".join(captured.output)
        self.assertIn("Geoapify", logged)
        self.assertIn("403", logged)
        self.assertNotIn("test-key", logged)
        self.assertNotIn("apiKey", logged)
        self.assertNotIn("api.geoapify.com", logged)

    async def test_geoapify_timeout_and_connection_errors_name_provider(self):
        failures = (
            httpx.ReadTimeout("sensitive-url https://example.invalid/?apiKey=secret"),
            httpx.ConnectError("sensitive-url https://example.invalid/?apiKey=secret"),
            httpx.ProxyError("sensitive-url https://example.invalid/?apiKey=secret"),
            httpx.RemoteProtocolError("sensitive-url https://example.invalid/?apiKey=secret"),
        )
        for failure in failures:
            async def handler(request, error=failure):
                raise error

            with self.subTest(failure=type(failure).__name__), \
                 patch.object(destination_service, "GEOAPIFY_API_KEY", "secret"):
                with self.assertLogs(destination_service.logger, level="ERROR") as captured:
                    with self.assertRaises(ProviderNetworkFailure):
                        await self._with_mock_response(destination_service, handler,
                                                       lambda: destination_service.get_destination_coordinates("Goa"))
                logged = " ".join(captured.output)
                self.assertIn("Geoapify", logged)
                self.assertNotIn("secret", logged)
                self.assertNotIn("example.invalid", logged)

    async def test_geoapify_top_level_shape_and_empty_results_are_distinct(self):
        async def malformed_handler(request):
            return httpx.Response(200, json={"unexpected": []}, request=request)

        with patch.object(destination_service, "GEOAPIFY_API_KEY", "test-key"):
            with self.assertLogs(destination_service.logger, level="ERROR") as captured:
                with self.assertRaises(InvalidProviderResponse):
                    await self._with_mock_response(destination_service, malformed_handler,
                                                   lambda: destination_service.get_destination_coordinates("Goa"))
            self.assertIn("Geoapify", " ".join(captured.output))

            async def empty_handler(request):
                return httpx.Response(200, json={"results": []}, request=request)

            with self.assertRaisesRegex(ValueError, "Destination not found"):
                await self._with_mock_response(destination_service, empty_handler,
                                               lambda: destination_service.get_destination_coordinates("Goa"))

    async def test_open_meteo_status_and_transport_errors_name_provider(self):
        async def status_handler(request):
            return httpx.Response(503, request=request)

        with self.assertLogs(weather_service.logger, level="ERROR") as captured:
            with self.assertRaises(OpenMeteoStatusFailure):
                await self._with_mock_response(weather_service, status_handler,
                                               lambda: weather_service.get_weather(1, 2))
        self.assertIn("Open-Meteo", " ".join(captured.output))
        self.assertIn("503", " ".join(captured.output))

        for failure in (httpx.ConnectTimeout("failure"), httpx.ProxyError("failure"),
                        httpx.RemoteProtocolError("failure")):
            async def network_handler(request, error=failure):
                raise error

            with self.subTest(failure=type(failure).__name__), \
                 self.assertLogs(weather_service.logger, level="ERROR") as captured:
                with self.assertRaises(ProviderNetworkFailure):
                    await self._with_mock_response(weather_service, network_handler,
                                                   lambda: weather_service.get_weather(1, 2))
            self.assertIn("Open-Meteo", " ".join(captured.output))
            self.assertNotIn("api.open-meteo.com", " ".join(captured.output))

    async def test_open_meteo_malformed_and_missing_fields_are_identified(self):
        invalid_documents = ([], {"current": {}, "daily": {}},
                             {"current": {"temperature_2m": 20}, "daily": {}})
        for document in invalid_documents:
            async def handler(request, body=document):
                return httpx.Response(200, json=body, request=request)

            with self.subTest(document=document), \
                 self.assertLogs(weather_service.logger, level="ERROR") as captured:
                with self.assertRaises(InvalidProviderResponse):
                    await self._with_mock_response(weather_service, handler,
                                                   lambda: weather_service.get_weather(1, 2))
            self.assertIn("Open-Meteo", " ".join(captured.output))

    async def test_get_weather_parses_successful_mock_response(self):
        response_body = {
            "timezone": "Asia/Kolkata",
            "current": {"temperature_2m": 30, "apparent_temperature": 33,
                        "relative_humidity_2m": 70, "wind_speed_10m": 8,
                        "precipitation": 0, "weather_code": 1, "is_day": 1},
            "daily": {"time": ["2026-12-12"], "weather_code": [0],
                      "temperature_2m_max": [31], "temperature_2m_min": [24],
                      "precipitation_probability_max": [5]},
        }

        async def handler(request):
            return httpx.Response(200, json=response_body, request=request)

        result = await self._with_mock_response(weather_service, handler,
                                                lambda: weather_service.get_weather(15.5, 73.8))
        self.assertEqual(result["temperature"], 30)
        self.assertEqual(result["condition"], "Mainly clear")
        self.assertEqual(result["timezone"], "Asia/Kolkata")
        self.assertEqual(result["forecast"][0]["temperature_max"], 31)


if __name__ == "__main__":
    unittest.main()
