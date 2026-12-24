from datetime import datetime, timedelta, timezone

from django.test import SimpleTestCase

from planner.planner import explain_choice, ranking_key
from planner.services.weather import Forecast


def summary(no_travel=0, severe=0, high=0, average=0.0, hours=10.0):
    return {
        "miles_by_level": [0, 0, high, severe, no_travel],
        "average_risk": average,
        "hours": hours,
    }


class RankingTests(SimpleTestCase):
    def assertBetter(self, a, b):
        self.assertLess(ranking_key(a), ranking_key(b))

    def test_no_travel_is_worse_than_any_severe_miles(self):
        self.assertBetter(summary(severe=300), summary(no_travel=10))

    def test_severe_then_high_then_average_then_time(self):
        self.assertBetter(summary(severe=5, high=90), summary(severe=10, high=0))
        self.assertBetter(summary(high=5, average=2), summary(high=10, average=1))
        self.assertBetter(summary(average=0.2, hours=12), summary(average=0.6, hours=9))
        self.assertBetter(summary(hours=9), summary(hours=10))

class ReasonTests(SimpleTestCase):
    def test_reason_compares_with_the_fastest_route(self):
        options = [
            {"name": "via US 75", "summary": summary(hours=4)},
            {"name": "via US 81", "summary": summary(hours=5)},
            {"name": "via I 35", "summary": summary(severe=50, hours=3)},
        ]
        self.assertEqual(
            explain_choice(options), "It has fewer Severe miles than the route via I 35."
        )

class ForecastTests(SimpleTestCase):
    def test_wind_is_blended_and_rain_uses_the_hour_that_is_ending(self):
        start = datetime(2030, 1, 1, tzinfo=timezone.utc)
        forecast = Forecast(
            {
                "time": ["2030-01-01T00:00", "2030-01-01T01:00"],
                "wind_speed_10m": [20, 40],
                "wind_gusts_10m": [30, 50],
                "rain": [0.0, 0.3],
                "showers": [0.0, 0.1],
                "snowfall": [0.0, 0.0],
            }
        )
        weather = forecast.at(start + timedelta(minutes=15))
        self.assertEqual(weather["wind"], 25)
        self.assertEqual(weather["rain"], 0.4)