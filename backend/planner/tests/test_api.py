from datetime import timedelta
from unittest.mock import patch

from django.test import SimpleTestCase
from django.utils import timezone

from planner.services.http import ServiceError


class PlanApiTests(SimpleTestCase):
    def setUp(self):
        self.trip = {
            "origin_lat": 32.7767,
            "origin_lng": -96.797,
            "destination_lat": 35.4676,
            "destination_lng": -97.5164,
            "departure": (timezone.now() + timedelta(hours=2)).isoformat(),
            "load_lb": 42_000,
            "interval_miles": 25,
        }

    def post(self, body):
        return self.client.post("/api/plan", body, content_type="application/json")

    @patch("planner.views.plan_trip")
    def test_good_input_reaches_the_planner(self, plan_trip):
        plan_trip.return_value = {"routes": []}
        response = self.post(self.trip)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(plan_trip.call_args.kwargs["interval_miles"], 25)

    def test_bad_input_gets_a_clear_message(self):
        cases = [
            ({"load_lb": -5}, "Load lb"),
            ({"interval_miles": 30}, "Interval miles"),
            ({"departure": "2020-01-01T00:00:00Z"}, "past"),
        ]
        for change, expected in cases:
            with self.subTest(change=change):
                response = self.post({**self.trip, **change})
                self.assertEqual(response.status_code, 400)
                self.assertIn(expected, response.json()["error"])

    @patch("planner.views.plan_trip", side_effect=ServiceError("Weather is down."))
    def test_outside_api_down_gives_502(self, plan_trip):
        response = self.post(self.trip)
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["error"], "Weather is down.")