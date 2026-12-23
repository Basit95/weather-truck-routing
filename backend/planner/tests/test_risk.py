from django.test import SimpleTestCase

from planner.risk import HIGH, NO_TRAVEL, RAIN_LIMITS, SEVERE, amount_level, assess, wind_level


class RiskTests(SimpleTestCase):
    def test_heavy_load_makes_wind_worse(self):
        self.assertEqual(wind_level(38, 40_000), HIGH)
        self.assertEqual(wind_level(38, 40_001), SEVERE)
        self.assertEqual(wind_level(45, 30_000), SEVERE)
        self.assertEqual(wind_level(45, 30_001), NO_TRAVEL)

    def test_rain_edges(self):
        self.assertEqual(amount_level(0.25, RAIN_LIMITS), HIGH)
        self.assertEqual(amount_level(1.00, RAIN_LIMITS), SEVERE)
        self.assertEqual(amount_level(1.01, RAIN_LIMITS), NO_TRAVEL)

    def test_worst_condition_decides(self):
        result = assess({"wind": 10, "rain": 0.3, "snow": 0}, 20_000)
        self.assertEqual(result["level"], HIGH)