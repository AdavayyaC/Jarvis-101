"""Current weather tool using Open-Meteo."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import requests

from .registry import register_tool

logger = logging.getLogger(__name__)
_TIMEOUT = 8


@register_tool(
    "get_weather",
    "Get current weather using the free Open-Meteo geocoding and forecast APIs.",
    {
        "type": "object",
        "properties": {"city": {"type": "string", "minLength": 1}},
        "required": ["city"],
        "additionalProperties": False,
    },
)
def get_weather(city: str, config: dict[str, Any]) -> str:
    """Look up a city and return its current Open-Meteo conditions."""
    city = city.strip()
    if not city or len(city) > 100:
        return "Please provide a valid city name."
    try:
        place_response = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": city, "count": 1, "language": "en", "format": "json"},
            timeout=_TIMEOUT,
        )
        place_response.raise_for_status()
        places = place_response.json().get("results", [])
        if not places:
            return f"I couldn't find a location for {city}."
        place = places[0]
        response = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "current": "temperature_2m,relative_humidity_2m,apparent_temperature,"
                "is_day,precipitation,weather_code,wind_speed_10m",
                "timezone": "auto",
            },
            timeout=_TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()
        current = data["current"]
        zone = ZoneInfo(data["timezone"])
    except (requests.RequestException, ValueError, KeyError, TypeError):
        logger.exception("Weather request failed")
        return "Sorry, I couldn't retrieve the weather right now."
    observed = datetime.fromisoformat(current["time"]).replace(tzinfo=zone)
    result = (
        f"{place['name']}: {current['temperature_2m']}°C, feels like "
        f"{current['apparent_temperature']}°C, humidity {current['relative_humidity_2m']}%, "
        f"wind {current['wind_speed_10m']} km/h, at {observed:%I:%M %p}."
    )
    logger.info("Retrieved weather for a requested location")
    return result
