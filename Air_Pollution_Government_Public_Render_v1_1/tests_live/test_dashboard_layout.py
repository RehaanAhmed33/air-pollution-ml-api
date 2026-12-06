"""Check demo layout does not foreground unrelated external forecasts."""
from pathlib import Path
import unittest

SRC = Path(__file__).resolve().parents[1] / "simple_location_dashboard.py"

class TestMainScreenOrder(unittest.TestCase):
    def test_sections_in_requested_order(self):
        s = SRC.read_text(encoding="utf-8")
        titles = [
            "1. Our XGBoost — next-hour PM2.5 prediction",
            "2. Pollutant values for the selected location",
            "3. PM2.5 increase/decrease graph",
            "4. Historical XGBoost predictions and accuracy (optional)",
            "5. Open-Meteo next-hour forecast (comparison only)",
        ]
        idx = [s.index(x) for x in titles]
        self.assertEqual(idx, sorted(idx))

    def test_compact_source_disclosure_remains(self):
        s = SRC.read_text(encoding="utf-8")
        self.assertIn("Experimental prediction using modelled environmental data", s)
        self.assertNotIn("Neither should be called validated live station forecasting", s)

    def test_other_forecasts_start_collapsed(self):
        s = SRC.read_text(encoding="utf-8")
        self.assertIn("Historical XGBoost predictions and accuracy (optional)', expanded=False", s)
        self.assertIn("Open-Meteo next-hour forecast (comparison only)', expanded=False", s)
