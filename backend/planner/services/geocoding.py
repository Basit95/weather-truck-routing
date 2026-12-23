"""Place search for the origin and destination boxes (Open-Meteo geocoding)."""

from django.conf import settings
from django.core.cache import cache

from .http import get_json


def search_places(query):
    # The API only understands a city name or ZIP code, so for "Dallas, Texas"
    # we search "Dallas" and use "Texas" to put the right match first.
    name, _, state = (part.strip().lower() for part in query.partition(","))

    cache_key = f"places:{name}".replace(" ", "_")
    results = cache.get(cache_key)
    if results is None:
        params = {"name": name, "count": 10, "language": "en", "countryCode": "US"}
        data = get_json(settings.GEOCODING_URL, params, "place search", timeout=10)
        results = data.get("results", [])
        cache.set(cache_key, results, 24 * 3600)

    if state:
        results = sorted(
            results, key=lambda r: not r.get("admin1", "").lower().startswith(state)
        )

    return [
        {
            "label": ", ".join(filter(None, [r["name"], r.get("admin1")])),
            "county": r.get("admin2", ""),
            "lat": r["latitude"],
            "lng": r["longitude"],
        }
        for r in results[:6]
    ]