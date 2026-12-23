"""
Hourly forecasts from Open-Meteo.

Many route points are close together, so points are first rounded to a grid and
each grid cell is fetched once. One request can carry 100 cells.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from django.conf import settings
from django.core.cache import cache

from .http import ServiceError, get_json

CELLS_PER_REQUEST = 100
CACHE_SECONDS = 30 * 60
HOURLY_FIELDS = "wind_speed_10m,wind_gusts_10m,rain,showers,snowfall"


class Forecast:
    """The hourly weather for one grid cell."""

    def __init__(self, hourly):
        first_hour = datetime.fromisoformat(hourly["time"][0])
        self.start = first_hour.replace(tzinfo=timezone.utc)
        self.wind = hourly["wind_speed_10m"]
        self.gust = hourly["wind_gusts_10m"]
        self.rain = hourly["rain"]
        self.showers = hourly["showers"]
        self.snow = hourly["snowfall"]

    def at(self, moment):
        """Weather at an exact time, which can be between two forecast hours."""
        hours = (moment - self.start).total_seconds() / 3600
        if hours < 0:
            # A negative index would silently read from the end of the list.
            raise ServiceError("The forecast does not cover that time.")
        before = int(hours)
        after = before + 1
        part = hours - before
        try:
            # Wind is a reading taken on the hour, so blend the two readings.
            wind = self.wind[before] * (1 - part) + self.wind[after] * part
            gust = self.gust[before] * (1 - part) + self.gust[after] * part
            # Rain and snow are totals for the hour that ENDS at the timestamp,
            # so 14:20 belongs to the 15:00 value. Open-Meteo reports ordinary
            # rain and rain showers separately, and a truck gets both.
            rain = self.rain[after] + self.showers[after]
            snow = self.snow[after]
        except (IndexError, TypeError) as error:
            # Never treat missing weather as good weather.
            raise ServiceError(
                "The forecast does not reach that far ahead. Choose an earlier departure."
            ) from error
        return {
            "wind": round(wind, 1),
            "gust": round(gust, 1),
            "rain": round(rain, 3),
            "snow": round(snow, 3),
        }


def cell_for(point):
    """Round a point to 0.1 degree, about 6 miles."""
    lat, lng = point
    return (round(lat, 1), round(lng, 1))


def get_forecasts(cells, start, end):
    """Forecasts covering start..end, as {cell: Forecast}."""
    first_day = start.date()
    last_day = (end + timedelta(hours=1)).date()

    def cache_key(cell):
        return f"weather:{cell[0]},{cell[1]}:{first_day}:{last_day}"

    cells = list(dict.fromkeys(cells))  # removes duplicates, keeps the order
    cached = cache.get_many([cache_key(cell) for cell in cells])
    forecasts = {c: cached[cache_key(c)] for c in cells if cache_key(c) in cached}

    missing = [cell for cell in cells if cell not in forecasts]
    batches = [
        missing[i : i + CELLS_PER_REQUEST]
        for i in range(0, len(missing), CELLS_PER_REQUEST)
    ]
    # The batches wait on the network, so running them side by side saves time.
    with ThreadPoolExecutor(max_workers=4) as pool:
        for batch in pool.map(lambda b: _fetch(b, first_day, last_day), batches):
            forecasts.update(batch)
            cache.set_many({cache_key(c): f for c, f in batch.items()}, CACHE_SECONDS)
    return forecasts


def _fetch(cells, first_day, last_day):
    params = {
        "latitude": ",".join(str(lat) for lat, _ in cells),
        "longitude": ",".join(str(lng) for _, lng in cells),
        "hourly": HOURLY_FIELDS,
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timezone": "GMT",
        "start_date": first_day.isoformat(),
        "end_date": last_day.isoformat(),
    }
    data = get_json(settings.WEATHER_URL, params, "weather")
    # One location comes back as an object, several come back as a list.
    places = data if isinstance(data, list) else [data]
    return {cell: Forecast(place["hourly"]) for cell, place in zip(cells, places)}