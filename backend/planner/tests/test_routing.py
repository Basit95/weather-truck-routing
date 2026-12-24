from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.test import SimpleTestCase

from planner.geo import distance_miles
from planner.planner import place_checkpoints
from planner.services.routing import (
    MAX_REQUEST_MILES,
    Route,
    _drive,
    _location,
    _make_names_unique,
    _waypoints,
)


class CheckpointTests(SimpleTestCase):
    def test_every_25_miles_plus_start_and_end(self):
        # A 60 mile road at 60 mph, so one mile takes one minute.
        marks = range(61)
        route = Route(
            name="via I 80",
            points=[(40.0, -100 + mile * 0.0188) for mile in marks],
            miles=[float(mile) for mile in marks],
            seconds=[mile * 60 for mile in marks],
        )
        departure = datetime(2030, 1, 1, 6, tzinfo=timezone.utc)

        stops = place_checkpoints(route, departure, 25)

        self.assertEqual([stop["mile"] for stop in stops], [0, 25, 50, 60])
        self.assertEqual(stops[1]["eta"], departure + timedelta(minutes=25))


class RouteNameTests(SimpleTestCase):
    def test_second_route_with_the_same_name_shows_its_own_road(self):
        first = Route("via I 80 and I 76", [], [], [], ["I 80", "I 76"])
        second = Route("via I 80 and I 76", [], [], [], ["I 80", "I 76", "US 20"])
        _make_names_unique([first, second])
        self.assertEqual(first.name, "via I 80 and I 76")
        self.assertEqual(second.name, "via I 80 and I 76, US 20")


class LongTripTests(SimpleTestCase):
    los_angeles, new_york = (34.05, -118.24), (40.71, -74.0)

    def test_every_part_is_short_enough_for_the_routing_api(self):
        for offset in (0, 0.12, -0.12, 0.22, -0.22):
            points = _waypoints(self.los_angeles, self.new_york, offset)
            stops = [self.los_angeles, *points, self.new_york]
            for a, b in zip(stops, stops[1:]):
                self.assertLess(distance_miles(a, b), MAX_REQUEST_MILES)

    @patch("planner.services.routing._request")
    def test_a_long_drive_is_split_and_joined(self, request):
        request.side_effect = [{"trip": {"legs": ["west"]}}, {"trip": {"legs": ["east"]}}]
        stops = [self.los_angeles, (38.0, -97.0), self.new_york]
        legs = _drive([_location(stop) for stop in stops], load_lb=0)
        self.assertEqual(legs, ["west", "east"])