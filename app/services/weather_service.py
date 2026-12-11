
import httpx
import logging
import asyncio
import time
import os
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from app.services.provider_errors import (
    InvalidProviderResponse, OpenMeteoStatusFailure, ProviderNetworkFailure,
)

logger = logging.getLogger(__name__)


WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
MET_NORWAY_URL = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
MET_NORWAY_USER_AGENT = os.getenv(
    "MET_NORWAY_USER_AGENT", "RAVEL/1.0 https://github.com/mainalsushma-coder/ravel-travel"
)
CACHE_TTL_SECONDS = 30 * 60
RATE_LIMIT_COOLDOWN_SECONDS = 5 * 60
MET_MIN_INTERVAL_SECONDS = 3 * 60 * 60
COORDINATE_PRECISION = 2
MAX_CACHE_ENTRIES = 1024

# Values retain their original fetch time after expiry so a rate limit can
# still use the last known good response. Invalid responses are never stored.
_weather_cache = {}
_met_cache = {}
_met_attempts = {}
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
            try:
                return await _get_met_weather(latitude, longitude, key)
            except Exception:
                raise OpenMeteoStatusFailure("Weather providers unavailable") from None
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
            try:
                return await _get_met_weather(latitude, longitude, cache_key)
            except Exception as fallback_exc:
                logger.error("MET Norway fallback failed: %s", type(fallback_exc).__name__)
                if cached is not None:
                    return cached[1]
                raise OpenMeteoStatusFailure("Weather providers unavailable") from None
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


def _met_code(symbol):
    """Map MET symbol families to the closest existing WMO condition code."""
    if not isinstance(symbol, str):
        return None
    name = symbol.split("_")[0]
    return {
        "clearsky": 0, "fair": 1, "partlycloudy": 2, "cloudy": 3,
        "fog": 45, "lightrain": 61, "rain": 63, "heavyrain": 65,
        "lightsleet": 51, "sleet": 53, "heavysleet": 55,
        "lightsnow": 71, "snow": 73, "heavysnow": 75,
        "lightrainshowers": 80, "rainshowers": 81,
        "heavyrainshowers": 82, "thunderstorm": 95,
        "lightrainandthunder": 95, "rainandthunder": 95,
        "heavyrainandthunder": 96, "lightsnowandthunder": 95,
        "snowandthunder": 96, "heavysnowandthunder": 99,
    }.get(name)


def _normalize_met(data):
    try:
        series = data["properties"]["timeseries"]
        if not isinstance(series, list) or not series:
            raise TypeError
        entries = []
        for item in series:
            instant = item["data"]["instant"]["details"]
            stamp = datetime.fromisoformat(item["time"].replace("Z", "+00:00"))
            entries.append((stamp, item, instant))
        now = datetime.now(timezone.utc)
        current = min(entries, key=lambda e: abs((e[0] - now).total_seconds()))
        stamp, item, details = current
        next_data = item["data"].get("next_1_hours") or item["data"].get("next_6_hours") or {}
        symbol = (next_data.get("summary") or {}).get("symbol_code")
        code = _met_code(symbol)
        if not isinstance(details.get("air_temperature"), (int, float)) or code is None:
            raise TypeError
        timezone_name = "UTC"
        grouped = {}
        for forecast_time, forecast_item, forecast_details in entries:
            day = forecast_time.date().isoformat()
            group = grouped.setdefault(day, {"temps": [], "codes": []})
            temperature = forecast_details.get("air_temperature")
            if isinstance(temperature, (int, float)):
                group["temps"].append(temperature)
            period = forecast_item["data"].get("next_6_hours") or forecast_item["data"].get("next_1_hours") or {}
            period_code = _met_code((period.get("summary") or {}).get("symbol_code"))
            if period_code is not None:
                group["codes"].append(period_code)
        forecast = []
        for day, group in list(grouped.items())[:4]:
            if not group["temps"]:
                continue
            day_code = group["codes"][0] if group["codes"] else None
            forecast.append({"date": day, "condition": get_weather_description(day_code) if day_code is not None else "Weather information unavailable",
                             "temperature_max": max(group["temps"]), "temperature_min": min(group["temps"]),
                             "precipitation_probability": None})
        precip = ((item["data"].get("next_1_hours") or {}).get("details") or {}).get("precipitation_amount")
        return {"temperature": details["air_temperature"], "feels_like": None,
                "humidity": details.get("relative_humidity"), "wind_speed": details.get("wind_speed"),
                "precipitation": precip, "weather_code": code,
                "condition": get_weather_description(code), "is_day": None,
                "timezone": timezone_name, "forecast": forecast,
                "source": "MET Norway Locationforecast",
                "source_url": "https://api.met.no/weatherapi/locationforecast/2.0/documentation",
                "attribution": "Weather data © MET Norway, licensed under CC BY 4.0",
                "attribution_url": "https://creativecommons.org/licenses/by/4.0/"}
    except (KeyError, TypeError, ValueError, AttributeError):
        raise InvalidProviderResponse("MET Norway response invalid") from None


def _header_time(value):
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.timestamp()
    except (TypeError, ValueError, OverflowError):
        return None


async def _get_met_weather(latitude, longitude, cache_key):
    cached = _met_cache.get(cache_key)
    now = _monotonic()
    if cached and cached["expires"] > now:
        return cached["result"]
    if cached and now - cached["fetched"] < MET_MIN_INTERVAL_SECONDS:
        return cached["result"]
    attempted = _met_attempts.get(cache_key)
    if attempted is not None and now - attempted < MET_MIN_INTERVAL_SECONDS:
        if cached:
            return cached["result"]
        raise ProviderNetworkFailure("MET Norway request is cooling down")
    headers = {"User-Agent": MET_NORWAY_USER_AGENT}
    if cached and cached.get("last_modified"):
        headers["If-Modified-Since"] = cached["last_modified"]
    try:
        _met_attempts[cache_key] = now
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(MET_NORWAY_URL, params={"lat": round(latitude, 4), "lon": round(longitude, 4)}, headers=headers)
        if response.status_code == 304 and cached:
            result = cached["result"]
        else:
            response.raise_for_status()
            result = _normalize_met(response.json())
        expires_at = _header_time(response.headers.get("Expires"))
        remaining = max(0, expires_at - time.time()) if expires_at else MET_MIN_INTERVAL_SECONDS
        _met_cache[cache_key] = {"result": result, "fetched": now,
                                 "expires": now + max(remaining, MET_MIN_INTERVAL_SECONDS),
                                 "last_modified": response.headers.get("Last-Modified") or (cached or {}).get("last_modified")}
        _weather_cache[cache_key] = (now, result)
        return result
    except (httpx.HTTPError, ValueError, InvalidProviderResponse):
        raise
