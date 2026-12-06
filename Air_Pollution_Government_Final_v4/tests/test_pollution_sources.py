"""Offline tests: no CPCB or Open-Meteo keys and no live requests needed."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pollution_sources import (
    _unit_conversion, normalize_cpcb_records, fetch_cpcb_nearby,
    fetch_modelled_air_quality,
)


def cpcb_row(pollutant, value, unit, time="26-11-2026 10:00:00", **kwargs):
    return {
        "state": "Telangana",
        "city": "Hyderabad",
        "station": "Example Station - Hyderabad",
        "latitude": "17.385",
        "longitude": "78.4867",
        "pollutant_id": pollutant,
        "pollutant_avg": value,
        "pollutant_unit": unit,
        "last_update": time,
        **kwargs,
    }


class PollutionSourceTests(unittest.TestCase):

    def test_unit_conversion(self):
        self.assertEqual(_unit_conversion(0.6, "mg/m³", "CO_ugm3"), (600., "CO_mg_to_ug_conversion"))
        self.assertEqual(_unit_conversion(42, "μg/m³", "PM2_5_ugm3"), (42., "concentration_unit_compatible"))
        self.assertEqual(_unit_conversion(42, "AQI", "PM2_5_ugm3")[0], None)
        self.assertEqual(_unit_conversion(0.6, "mg/m³", "NO2_ugm3")[0], None)
        self.assertEqual(_unit_conversion("NA", "µg/m³", "PM10_ugm3")[0], None)

    def test_nearby_station_grouping(self):
        data = [
            cpcb_row("PM2.5", "41", "µg/m³"),
            cpcb_row("CO", "0.8", "mg/m3"),
            cpcb_row("PM10", "NA", "µg/m³"),
            cpcb_row("PM2.5", "32", "µg/m³", time="25-11-2026 10:00:00"),
            cpcb_row("O3", "49", "µg/m³", latitude="28.6", longitude="77.2"),
        ]
        stations = normalize_cpcb_records(data, 17.385, 78.4867)
        self.assertEqual(len(stations), 1)
        pm = stations[0]["measurements"]["PM2_5_ugm3"]
        self.assertEqual(pm["value_ugm3"], 41)
        self.assertFalse(pm["forecast_eligible"])
        self.assertEqual(stations[0]["measurements"]["CO_ugm3"]["value_ugm3"], 800)
        self.assertIsNone(stations[0]["measurements"]["PM10_ugm3"]["value_ugm3"])
        self.assertFalse(stations[0]["station_operator_verified"])

    @patch("pollution_sources.requests.get")
    def test_cpcb_pagination(self, get):
        p1 = Mock()
        p1.raise_for_status.return_value = None
        p1.json.return_value = {"records": [cpcb_row("PM2.5", "30", "µg/m³")], "total": 2}
        p2 = Mock()
        p2.raise_for_status.return_value = None
        p2.json.return_value = {"records": [cpcb_row("PM10", "55", "µg/m³")], "total": 2}
        get.side_effect = [p1, p2]
        results = fetch_cpcb_nearby(17.385, 78.4867, api_key="TEST_SECRET",
                                    page_size=1, max_pages=3)
        self.assertEqual(len(results), 1)
        self.assertIn("PM10_ugm3", results[0]["measurements"])
        self.assertEqual(get.call_args_list[1].kwargs["params"]["offset"], 1)

    @patch("pollution_sources.requests.get")
    def test_state_city_filters_are_sent(self, get):
        r = Mock()
        r.status_code = 200
        r.raise_for_status.return_value = None
        r.json.return_value = {"records": [cpcb_row("PM2.5", 27, "µg/m³")], "total": 1}
        get.return_value = r
        stations = fetch_cpcb_nearby(17.385, 78.4867, api_key="SECRET",
                                    state_filter="Telangana", city_filter="Hyderabad")
        self.assertEqual(len(stations), 1)
        params = get.call_args.kwargs["params"]
        self.assertEqual(params["filters[state]"], "Telangana")
        self.assertEqual(params["filters[city]"], "Hyderabad")

    @patch("pollution_sources.requests.get", side_effect=requests.ConnectTimeout("https://example?api-key=SECRET"))
    def test_connect_timeout_is_sanitized(self, get):
        with self.assertRaisesRegex(RuntimeError, "connection timed out") as ctx:
            fetch_cpcb_nearby(17.385, 78.4867, api_key="SECRET", state_filter="Telangana")
        self.assertNotIn("SECRET", str(ctx.exception))

    @patch("pollution_sources.requests.get")
    def test_filter_ignored_is_rejected(self, get):
        r = Mock()
        r.status_code = 200
        r.raise_for_status.return_value = None
        r.json.return_value = {"records": [cpcb_row("PM2.5", 27, "µg/m³", state="Delhi")], "total": 1}
        get.return_value = r
        with self.assertRaisesRegex(RuntimeError, "did not apply"):
            fetch_cpcb_nearby(17.385, 78.4867, api_key="SECRET", state_filter="Telangana")

    def test_no_key_fails_closed(self):
        with patch.dict(os.environ, {"DATA_GOV_IN_API_KEY": "", "DATAGOV_API_KEY": ""}):
            with self.assertRaisesRegex(ValueError, "API_KEY"):
                fetch_cpcb_nearby(17.385, 78.4867)

    @patch("pollution_sources.requests.get", side_effect=requests.Timeout("https://example?api-key=SECRET"))
    def test_cpcb_error_does_not_leak_key(self, get):
        with self.assertRaises(RuntimeError) as exc:
            fetch_cpcb_nearby(17.385, 78.4867, api_key="SECRET")
        self.assertNotIn("SECRET", str(exc.exception))

    @patch("pollution_sources.requests.get")
    def test_cpcb_truncation_raises(self, get):
        get.return_value.raise_for_status.return_value = None
        get.return_value.json.return_value = {"records": [cpcb_row("PM2.5", 10, "µg/m³")], "total": 999}
        with self.assertRaisesRegex(RuntimeError, "page limit"):
            fetch_cpcb_nearby(17.385, 78.4867, api_key="TEST", page_size=1, max_pages=1)

    @patch("pollution_sources.requests.get")
    def test_cpcb_bad_schema_raises(self, get):
        get.return_value.raise_for_status.return_value = None
        get.return_value.json.return_value = {"error": "invalid_key"}
        with self.assertRaisesRegex(RuntimeError, "records list"):
            fetch_cpcb_nearby(17.385, 78.4867, api_key="TEST")

    @patch("pollution_sources.requests.get")
    def test_modelled_source_is_never_a_station(self, get):
        get.return_value.raise_for_status.return_value = None
        get.return_value.json.return_value = {
            "latitude": 17.4, "longitude": 78.5,
            "current": {"time": "2026-11-26T11:00", "pm2_5": 20, "carbon_monoxide": 640},
            "current_units": {"pm2_5": "μg/m³", "carbon_monoxide": "μg/m³"},
        }
        result = fetch_modelled_air_quality(17.385, 78.4867)
        self.assertEqual(result["forecast_use"], "DISPLAY_ONLY")
        self.assertFalse(any(r["forecast_eligible"] for r in result["measurements"]))
        self.assertIn("NOT", result["source"])
        self.assertEqual(result["measurements"][0]["value_ugm3"], 20)

if __name__ == "__main__":
    unittest.main()
