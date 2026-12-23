"""Truck routes from Valhalla, an open-source routing engine."""

import json
from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass

from django.conf import settings

from ..geo import decode_polyline, distance_miles
from .http import ServiceError, get_json

ROUTES_WANTED = 3
EMPTY_TRUCK_LB = 35_000
LB_PER_METRIC_TON = 2204.62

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
    data = _request([origin, destination], load_lb, alternates=ROUTES_WANTED - 1)
    trips = [data["trip"]] + [a["trip"] for a in data.get("alternates", [])]

    routes = []
    for trip in trips:
        _add_if_useful(routes, _build_route(trip))

    # The API often returns fewer than three. In that case we ask for a route
    # that passes through a major road to the side of the direct line.
    for via in _detour_points(origin, destination):
        if len(routes) >= ROUTES_WANTED:
            break
        try:
            data = _request([origin, via, destination], load_lb)
        except ServiceError:
            continue  # no road there, for example in a lake. Try the next one.
        _add_if_useful(routes, _build_route(data["trip"]))

    routes = routes[:ROUTES_WANTED]
    return sorted(routes, key=lambda route: route.total_seconds)


def _request(stops, load_lb, alternates=0):
    locations = [{"lat": lat, "lon": lng} for lat, lng in stops]
    for middle_stop in locations[1:-1]:
        middle_stop.update(
            type="through",
            search_filter={"min_road_class": "primary"},
            search_cutoff=60_000,  # metres
        )
    weight_tons = (EMPTY_TRUCK_LB + load_lb) / LB_PER_METRIC_TON
    body = {
        "locations": locations,
        "costing": "truck",
        "costing_options": {"truck": {"weight": round(weight_tons, 1)}},
        "alternates": alternates,
        "units": "miles",
        "directions_type": "maneuvers",
    }
    # No spaces in the JSON: they become "+" in the URL and Valhalla cannot read that.
    compact = json.dumps(body, separators=(",", ":"))
    return get_json(settings.ROUTING_URL, {"json": compact}, "routing")


def _build_route(trip):
    points, miles, seconds = [], [], []
    miles_by_road = Counter()

    for leg in trip["legs"]:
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

    main_roads = [road for road, _ in miles_by_road.most_common(2)]
    name = "via " + " and ".join(main_roads) if main_roads else "Direct route"
    return Route(name, points, miles, seconds)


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


def _detour_points(origin, destination):
    """Points to the side of the halfway mark, nearer ones first."""
    (lat1, lng1), (lat2, lng2) = origin, destination
    middle_lat, middle_lng = (lat1 + lat2) / 2, (lng1 + lng2) / 2
    # Swapping the differences and flipping one sign turns the line by 90 degrees.
    side_lat, side_lng = -(lng2 - lng1), lat2 - lat1
    for offset in (0.12, -0.12, 0.22, -0.22):
        yield (middle_lat + side_lat * offset, middle_lng + side_lng * offset)