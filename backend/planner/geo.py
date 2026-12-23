"""Small map-maths helpers. Points are always (lat, lng)."""

from math import asin, cos, radians, sin, sqrt

EARTH_RADIUS_MILES = 3958.8


def distance_miles(a, b):
    """Straight-line distance over the earth's surface (haversine formula)."""
    lat1, lng1, lat2, lng2 = map(radians, (*a, *b))
    h = (
        sin((lat2 - lat1) / 2) ** 2
        + cos(lat1) * cos(lat2) * sin((lng2 - lng1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_MILES * asin(sqrt(h))


def decode_polyline(text):
    """Turn the routing API's compressed shape string into a list of points."""
    points = []
    lat = lng = position = 0

    def next_number():
        nonlocal position
        result = shift = 0
        while True:
            chunk = ord(text[position]) - 63
            position += 1
            result |= (chunk & 31) << shift
            shift += 5
            if chunk < 32:
                break
        # The lowest bit says whether the number is negative.
        return ~(result >> 1) if result & 1 else result >> 1

    while position < len(text):
        lat += next_number()
        lng += next_number()
        points.append((lat / 1e6, lng / 1e6))
    return points