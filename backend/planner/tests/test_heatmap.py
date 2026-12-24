from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.test import SimpleTestCase

from planner.planner import build_heatmap
from planner.risk import heat_scores, wind_level
from planner.services.weather import Forecast

START = datetime(2030, 1, 1, tzinfo=timezone.utc)


def calm_then_windy():
    """Wind is 10 mph for one day, then 50 mph."""
    hours = range(72)
    return Forecast(
        {
            "time": [(START + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M") for h in hours],
            "wind_speed_10m": [10 if h < 24 else 50 for h in hours],
            "wind_gusts_10m": [0] * 72,
            "rain": [0] * 72,
            "showers": [0] * 72,
            "snowfall": [0] * 72,
        }
    )


class HeatmapTests(SimpleTestCase):
    def test_score_always_agrees_with_the_risk_level(self):
        for load in (20_000, 35_000, 45_000):
            for mph in range(70):
                score = heat_scores({"wind": mph, "rain": 0, "snow": 0}, load)["wind"]
                self.assertEqual(int(score), wind_level(mph, load), (mph, load))

    @patch("planner.planner.get_forecasts")
    def test_has_every_hour_from_0_to_48(self, get_forecasts):
        get_forecasts.return_value = {(40.0, -100.0): calm_then_windy()}
        heatmap = build_heatmap([(40.0, -100.0)], START, load_lb=20_000)

        wind = heatmap["wind"][0]
        self.assertEqual(len(wind), 49)
        self.assertEqual(int(wind[0]), 0)  # Low at departure
        self.assertEqual(int(wind[30]), 3)  # Severe on the second day