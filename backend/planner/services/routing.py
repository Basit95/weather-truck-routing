"""Truck routes from Valhalla, an open-source routing engine."""

import json
from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass, field

from django.conf import settings
from django.core.cache import cache

from ..geo import decode_polyline, distance_miles
from .http import ServiceError, get_json

ROUTES_WANTED = 3
EMPTY_TRUCK_LB = 35_000
LB_PER_METRIC_TON = 2204.62
CACHE_SECONDS = 60 * 60

# The public Valhalla server refuses requests over 1,500 km (932 miles).
MAX_REQUEST_MILES = 925
# How far to the side a detour goes, as a share of the trip. Nearer ones first.
DETOURS = (0.12, -0.12, 0.22, -0.22)

# A detour that takes over 1.6x the fastest time is not a sensible option.
MAX_TIME_RATIO = 1.6
# Two routes that share more than 90% of their road count as the same route.
MAX_OVERLAP = 0.9


@dataclass
class Route:
    name: str
    points: list  # (lat, lng) along the road
    miles: list  # miles driven when reaching each point
    seconds: list  # driving time when reaching each point
    roads: list = field(default_factory=list)  # road names, longest first

    @property
    def total_miles(self):
        return self.miles[-1]

    @property
    def total_seconds(self):
        return self.seconds[-1]

    def position_at(self, mile):
        """Point and driving time after `mile` miles, between two known points."""
        after = min(bisect_right(self.miles, mile), len(self.miles) - 1)
        before = after - 1
        gap = self.miles[after] - self.miles[before]
        part = min((mile - self.miles[before]) / gap, 1) if gap else 0

        def between(a, b):
            return a + (b - a) * part

        (lat1, lng1), (lat2, lng2) = self.points[before], self.points[after]
        point = (between(lat1, lat2), between(lng1, lng2))
        return point, between(self.seconds[before], self.seconds[after])


def get_routes(origin, destination, load_lb):
    """Up to three different truck routes, fastest first."""
    cache_key = f"routes:{origin}:{destination}:{load_lb}".replace(" ", "")
    routes = cache.get(cache_key)
    if routes is None:
        routes = _find_routes(origin, destination, load_lb)
        cache.set(cache_key, routes, CACHE_SECONDS)
    return routes


def _find_routes(origin, destination, load_lb):
    start, end = _location(origin), _location(destination)
    routes = []

    if distance_miles(origin, destination) <= MAX_REQUEST_MILES:
        data = _request([start, end], load_lb, alternates=ROUTES_WANTED - 1)
        for option in [data, *data.get("alternates", [])]:
            _add_if_useful(routes, _build_route(option["trip"]["legs"]))
        offsets = DETOURS
    else:
        offsets = (0, *DETOURS)

    # The API often returns fewer than three. In that case we ask for routes that
    # pass through major roads to the side of the direct line.
    for offset in offsets:
        if len(routes) >= ROUTES_WANTED:
            break
        waypoints = [
            _location(point, waypoint=True)
            for point in _waypoints(origin, destination, offset)
        ]
        try:
            legs = _drive([start, *waypoints, end], load_lb)
        except ServiceError:
            continue  # no road there, for example in a lake. Try the next one.
        _add_if_useful(routes, _build_route(legs))

    if not routes:
        raise ServiceError("No truck route was found between these places.")
    _make_names_unique(routes)
    return sorted(routes, key=lambda route: route.total_seconds)


def _location(point, waypoint=False):
    location = {"lat": point[0], "lon": point[1]}
    if waypoint:
        location.update(
            type="through",
            search_filter={"min_road_class": "primary"},
            search_cutoff=60_000,  # metres
        )
    return location


def _waypoints(origin, destination, offset):
    """
    Points on a curve from origin to destination.

    The offset says how far the middle of the curve is to the side: 0.12 is 12%
    of the trip. A long trip gets more points, so every part of it is short
    enough for the routing API.
    """
    (lat1, lng1), (lat2, lng2) = origin, destination
    # Swapping the differences and flipping one sign turns the line by 90 degrees.
    side_lat, side_lng = -(lng2 - lng1), lat2 - lat1

    # 1.2 leaves room, because a curve is longer than the straight line.
    parts = int(distance_miles(origin, destination) * 1.2 / MAX_REQUEST_MILES) + 1
    parts = max(parts, 2)
    points = []
    for number in range(1, parts):
        part = number / parts
        bulge = offset * 4 * part * (1 - part)  # 0 at both ends, full in the middle
        lat = lat1 + (lat2 - lat1) * part + side_lat * bulge
        lng = lng1 + (lng2 - lng1) * part + side_lng * bulge
        points.append((lat, lng))
    return points


def _drive(stops, load_lb):
    """The legs of a drive through all stops, in several requests if it is long."""
    pairs = list(zip(stops, stops[1:]))
    length = sum(
        distance_miles((a["lat"], a["lon"]), (b["lat"], b["lon"])) for a, b in pairs
    )
    if length <= MAX_REQUEST_MILES:
        return _request(stops, load_lb)["trip"]["legs"]

    legs = []
    for pair in pairs:
        legs += _request(pair, load_lb)["trip"]["legs"]
    return legs


def _request(locations, load_lb, alternates=0):
    weight_tons = (EMPTY_TRUCK_LB + load_lb) / LB_PER_METRIC_TON
    body = {
        "locations": list(locations),
        "costing": "truck",
        "costing_options": {"truck": {"weight": round(weight_tons, 1)}},
        "alternates": alternates,
        "units": "miles",
        "directions_type": "maneuvers",
    }
    # No spaces in the JSON: they become "+" in the URL and Valhalla cannot read that.
    compact = json.dumps(body, separators=(",", ":"))
    return get_json(settings.ROUTING_URL, {"json": compact}, "routing")


def _build_route(legs):
    points, miles, seconds = [], [], []
    miles_by_road = Counter()

    for leg in legs:
        shape = decode_polyline(leg["shape"])
        if not points:
            points, miles, seconds = [shape[0]], [0.0], [0.0]

        # A maneuver is one stretch of the drive with its own time, so the ETA
        # stays right when the truck is slow in the city and fast on the highway.
        for step in leg["maneuvers"]:
            part = shape[step["begin_shape_index"] : step["end_shape_index"] + 1]
            gaps = [distance_miles(a, b) for a, b in zip(part, part[1:])]
            part_miles = sum(gaps)
            for point, gap in zip(part[1:], gaps):
                share = gap / part_miles if part_miles else 0
                points.append(point)
                miles.append(miles[-1] + gap)
                seconds.append(seconds[-1] + step["time"] * share)

            if step.get("street_names"):
                miles_by_road[step["street_names"][0]] += part_miles

    roads = [road for road, _ in miles_by_road.most_common()]
    name = "via " + " and ".join(roads[:2]) if roads else "Direct route"
    return Route(name, points, miles, seconds, roads)


def _make_names_unique(routes):
    """Two routes can share their main roads. Name the later one after its own road."""
    used_names, used_roads = set(), set()
    for route in routes:
        if route.name in used_names:
            own_road = next((r for r in route.roads if r not in used_roads), None)
            route.name += f", {own_road}" if own_road else " (other way)"
        used_names.add(route.name)
        used_roads.update(route.roads)


def _add_if_useful(routes, new):
    if new.total_miles == 0:
        return
    if routes and new.total_seconds > routes[0].total_seconds * MAX_TIME_RATIO:
        return
    if any(_overlap(new, route) > MAX_OVERLAP for route in routes):
        return
    routes.append(new)


def _overlap(a, b):
    """How much of the shorter route is also on the other one, from 0 to 1."""
    # Rounding to 2 decimals puts points into boxes of roughly half a mile.
    boxes_a = {(round(lat, 2), round(lng, 2)) for lat, lng in a.points}
    boxes_b = {(round(lat, 2), round(lng, 2)) for lat, lng in b.points}
    return len(boxes_a & boxes_b) / min(len(boxes_a), len(boxes_b))