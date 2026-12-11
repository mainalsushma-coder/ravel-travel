
import httpx
import logging
import asyncio
import time
from app.services.provider_errors import (
    InvalidProviderResponse, OpenMeteoStatusFailure, ProviderNetworkFailure,
)

logger = logging.getLogger(__name__)


WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
CACHE_TTL_SECONDS = 30 * 60
RATE_LIMIT_COOLDOWN_SECONDS = 5 * 60
COORDINATE_PRECISION = 2
MAX_CACHE_ENTRIES = 1024

# Values retain their original fetch time after expiry so a rate limit can
# still use the last known good response. Invalid responses are never stored.
_weather_cache = {}
_rate_limit_cooldowns = {}
_inflight_requests = {}
_monotonic = time.monotonic


def _clear_inflight(cache_key, task):
    if _inflight_requests.get(cache_key) is task:
        _inflight_requests.pop(cache_key, None)


def get_weather_description(code: int) -> str:
    descriptions = {
        0: "Clear sky",
        1: "Mainly clear",
        2: "Partly cloudy",
        3: "Overcast",
        45: "Foggy",
        48: "Depositing rime fog",
        51: "Light drizzle",
        53: "Moderate drizzle",
        55: "Dense drizzle",
        61: "Slight rain",
        63: "Moderate rain",
        65: "Heavy rain",
        71: "Slight snowfall",
        73: "Moderate snowfall",
        75: "Heavy snowfall",
        80: "Rain showers",
        81: "Moderate rain showers",
        82: "Violent rain showers",
        95: "Thunderstorm",
        96: "Thunderstorm with hail",
        99: "Heavy thunderstorm with hail",
    }

    return descriptions.get(code, "Weather information unavailable")


async def get_weather(latitude: float, longitude: float):
    key = (round(float(latitude), COORDINATE_PRECISION),
           round(float(longitude), COORDINATE_PRECISION))
    cached = _weather_cache.get(key)
    if cached is not None and _monotonic() - cached[0] < CACHE_TTL_SECONDS:
        return cached[1]

    cooldown_until = _rate_limit_cooldowns.get(key)
    if cooldown_until is not None:
        if cooldown_until > _monotonic():
            if cached is not None:
                return cached[1]
            raise OpenMeteoStatusFailure(
                "Open-Meteo request is cooling down after rate limit"
            )
        _rate_limit_cooldowns.pop(key, None)

    task = _inflight_requests.get(key)
    if task is None:
        task = asyncio.create_task(_fetch_weather(latitude, longitude, key))
        _inflight_requests[key] = task
        task.add_done_callback(lambda completed: _clear_inflight(key, completed))
    return await asyncio.shield(task)


async def _fetch_weather(latitude: float, longitude: float, cache_key):

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": (
            "temperature_2m,"
            "relative_humidity_2m,"
            "apparent_temperature,"
            "is_day,"
            "precipitation,"
            "weather_code,"
            "wind_speed_10m"
        ),
        "daily": (
            "weather_code,"
            "temperature_2m_max,"
            "temperature_2m_min,"
            "precipitation_probability_max"
        ),
        "forecast_days": 4,
        "timezone": "auto",
    }

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(WEATHER_URL, params=params)
            response.raise_for_status()
            data = response.json()
    except httpx.HTTPStatusError as exc:
        logger.error("Open-Meteo HTTP status failure: %s", exc.response.status_code)
        if exc.response.status_code == 429:
            _rate_limit_cooldowns[cache_key] = _monotonic() + RATE_LIMIT_COOLDOWN_SECONDS
            cached = _weather_cache.get(cache_key)
            if cached is not None:
                return cached[1]
        raise OpenMeteoStatusFailure("Open-Meteo request failed") from None
    except httpx.TransportError as exc:
        logger.error("Open-Meteo network failure: %s", type(exc).__name__)
        raise ProviderNetworkFailure("Open-Meteo network failure") from None
    except (httpx.DecodingError, ValueError) as exc:
        logger.error("Open-Meteo returned invalid response: %s", type(exc).__name__)
        raise InvalidProviderResponse("Open-Meteo response invalid") from None

    try:
        if not isinstance(data, dict):
            raise TypeError
        current = data["current"]
        daily = data["daily"]
        if not isinstance(current, dict) or not isinstance(daily, dict):
            raise TypeError
        fields = (current["temperature_2m"], current["apparent_temperature"],
                  current["relative_humidity_2m"], current["wind_speed_10m"],
                  current["precipitation"], current["weather_code"], current["is_day"],
                  daily["time"], daily["weather_code"], daily["temperature_2m_max"],
                  daily["temperature_2m_min"], daily["precipitation_probability_max"])
        if any(not isinstance(value, list) for value in fields[7:]) or not all(
            len(value) == len(fields[7]) for value in fields[8:]
        ):
            raise TypeError
    except (KeyError, TypeError, IndexError):
        logger.error("Open-Meteo returned invalid response shape")
        raise InvalidProviderResponse("Open-Meteo response invalid") from None

    result = {
        "temperature": current["temperature_2m"],
        "feels_like": current["apparent_temperature"],
        "humidity": current["relative_humidity_2m"],
        "wind_speed": current["wind_speed_10m"],
        "precipitation": current["precipitation"],
        "weather_code": current["weather_code"],
        "condition": get_weather_description(current["weather_code"]),
        "is_day": bool(current["is_day"]),
        "timezone": data.get("timezone"),
        "forecast": [
            {
                "date": daily["time"][i],
                "condition": get_weather_description(
                    daily["weather_code"][i]
                ),
                "temperature_max": daily["temperature_2m_max"][i],
                "temperature_min": daily["temperature_2m_min"][i],
                "precipitation_probability": (
                    daily["precipitation_probability_max"][i]
                ),
            }
            for i in range(len(daily["time"]))
        ],
    }
    if cache_key not in _weather_cache and len(_weather_cache) >= MAX_CACHE_ENTRIES:
        _weather_cache.pop(next(iter(_weather_cache)))
    _weather_cache[cache_key] = (_monotonic(), result)
    _rate_limit_cooldowns.pop(cache_key, None)
    return result
