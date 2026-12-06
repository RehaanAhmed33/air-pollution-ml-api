"""CPCB offline snapshot fallback tests; no external network requests."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pollution_sources import normalize_cpcb_csv_snapshot

class CsvFallbackTests(unittest.TestCase):
    def test_geocoded_file_preserves_distance_check(self):
        records = [{"state":"Telangana","city":"Hyderabad","station":"Test Station",
                    "latitude":"17.385","longitude":"78.4867","pollutant_id":"PM2.5",
                    "pollutant_avg":"20","pollutant_unit":"µg/m³","last_update":"26-11-2026 10:00"}]
        stations, needs_city = normalize_cpcb_csv_snapshot(records,17.385,78.4867,state_filter="Telangana")
        self.assertEqual(len(stations),1)
        self.assertEqual(stations[0]["distance_km"],0)
        self.assertFalse(needs_city)
        self.assertFalse(stations[0]["measurements"]["PM2_5_ugm3"]["forecast_eligible"])

    def test_city_only_does_not_invent_coordinates(self):
        records = [{"state":"Telangana","city":"Hyderabad","station":"Test Station",
                    "pollutant_id":"CO","pollutant_avg":"0.7", "pollutant_unit":"mg/m³",
                    "last_update":"26-11-2026 10:00"}]
        stations, needs_city = normalize_cpcb_csv_snapshot(records,17.385,78.4867,
                         state_filter="Telangana",city_filter="Hyderabad")
        self.assertEqual(len(stations),1)
        self.assertIsNone(stations[0]["distance_km"])
        self.assertIsNone(stations[0]["latitude"])
        self.assertEqual(stations[0]["measurements"]["CO_ugm3"]["value_ugm3"],700)
        self.assertFalse(stations[0]["measurements"]["CO_ugm3"]["forecast_eligible"])
        self.assertFalse(needs_city)

    def test_missing_city_filter_disables_unlocated_rows(self):
        r={"state":"Telangana","city":"Hyderabad","station":"Test Station",
           "pollutant_id":"PM10","pollutant_avg":"22"}
        stations, needs_city = normalize_cpcb_csv_snapshot([r],17.385,78.4867,state_filter="Telangana")
        self.assertEqual(stations,[])
        self.assertTrue(needs_city)

    def test_city_filter_is_strict(self):
        r={"state":"Telangana","city":"Hyderabad","station":"Test Station",
           "pollutant_id":"PM10","pollutant_avg":"22"}
        stations, needs_city = normalize_cpcb_csv_snapshot([r],17.385,78.4867,
                             state_filter="Telangana",city_filter="Delhi")
        self.assertEqual(stations,[])
        self.assertFalse(needs_city)

    def test_unknown_unit_not_silently_converted(self):
        r={"state":"Telangana","city":"Hyderabad","station":"Test Station",
           "pollutant_id":"PM10","pollutant_avg":"22"}
        stations, _ = normalize_cpcb_csv_snapshot([r],17.385,78.4867,
                       state_filter="Telangana", city_filter="Hyderabad")
        self.assertIsNone(stations[0]["measurements"]["PM10_ugm3"]["value_ugm3"])

if __name__ == '__main__': unittest.main()
