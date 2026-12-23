from datetime import datetime, timedelta, timezone

from django.test import SimpleTestCase

from planner.planner import place_checkpoints
from planner.services.routing import Route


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