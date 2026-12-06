import unittest
import math
from pm25_alerts import assess_next_hour_pm25


class TestPm25RelativeAlerts(unittest.TestCase):
    def test_high_and_rising_flag(self):
        history = [30.0] * 166 + [35.0, 40.0, 40.0]
        a = assess_next_hour_pm25(65, 40, history)
        self.assertEqual(a['status'], 'Possible unusual PM2.5 increase')
        self.assertEqual(a['category'], 'watch')
        self.assertEqual(a['reference_hours'], 169)

    def test_high_but_falling(self):
        history = [20.0] * 168 + [80.0]
        a = assess_next_hour_pm25(65, 80, history)
        self.assertTrue(a['is_relative_high'])
        self.assertEqual(a['status'], 'Higher than recent usual, but decreasing')

    def test_rising_within_recent_range(self):
        history = [40.0] * 100 + [80.0] * 68 + [40.0]
        a = assess_next_hour_pm25(55, 40, history)
        self.assertFalse(a['is_relative_high'])
        self.assertEqual(a['status'], 'PM2.5 expected to increase')

    def test_ordinary(self):
        history = [40.0] * 168 + [40.0]
        a = assess_next_hour_pm25(42.0, 40.0, history)
        self.assertEqual(a['status'], 'No unusual increase detected')

    def test_too_little_history(self):
        with self.assertRaisesRegex(ValueError, 'At least 24'):
            assess_next_hour_pm25(45, 40, [40.0] * 12)

    def test_missing_or_invalid(self):
        for x in (float('nan'), -2, float('inf')):
            with self.assertRaises(ValueError):
                assess_next_hour_pm25(x, 40, [40.0] * 169)
        with self.assertRaises(ValueError):
            assess_next_hour_pm25(40, 40, [40.0] * 168 + [math.nan])

    def test_does_not_allow_wrong_current_anchor(self):
        with self.assertRaisesRegex(ValueError, 'most recent'):
            assess_next_hour_pm25(50, 30, [40.0] * 169)

    def test_high_level_is_not_a_causal_or_health_claim(self):
        a = assess_next_hour_pm25(65, 40, [30.0] * 168 + [40.0])
        self.assertNotIn('AQI', a['status'])
        self.assertNotIn('health', a['status'].lower())
        self.assertTrue(a['source'].startswith('Past Open-Meteo'))


if __name__ == '__main__':
    unittest.main()
