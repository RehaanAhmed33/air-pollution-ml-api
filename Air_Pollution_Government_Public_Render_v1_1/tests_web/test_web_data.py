"""Offline tests for the web data layer. MySQL is simulated; CSV files are real."""
import unittest
from unittest import mock

import pandas as pd

import web_data as wd


class FakeDB:
    """Routes SQL text to canned rows so station logic can be tested without MySQL."""

    def __init__(self):
        self.stations = [
            {'id': 1, 'country': 'India', 'state': 'Telangana', 'city': 'Hyderabad', 'name': 'Site A',
             'latitude': 17.4, 'longitude': 78.5},
            {'id': 2, 'country': 'India', 'state': 'Delhi', 'city': 'Delhi', 'name': 'Site B',
             'latitude': None, 'longitude': None},
        ]
        self.stats = [
            {'station_id': 1, 'pollutant': 'PM2.5', 'n': 2, 'mean_value': 40.0,
             'earliest': '2026-01-01 00:00:00', 'latest': '2026-01-02 00:00:00'},
            {'station_id': 1, 'pollutant': 'PM10', 'n': 1, 'mean_value': 80.0,
             'earliest': '2026-01-01 00:00:00', 'latest': '2026-01-01 00:00:00'},
        ]

    def query(self, con, sql, params=()):
        if sql.strip().startswith('SELECT id, country'):
            return self.stations
        if 'GROUP BY station_id, pollutant' in sql:
            return self.stats
        raise AssertionError('Unexpected SQL in test: ' + sql[:60])


class TestHelpers(unittest.TestCase):
    def test_plain_handles_nan_and_numpy(self):
        import numpy as np
        out = wd.plain({'a': float('nan'), 'b': np.float64(2.5), 'c': np.int64(3), 'd': pd.NaT})
        self.assertEqual(out, {'a': None, 'b': 2.5, 'c': 3, 'd': None})

    def test_parse_datetime_end_of_day_and_invalid(self):
        self.assertEqual(wd.parse_datetime('2026-01-05', end_of_day=True).hour, 23)
        with self.assertRaises(ValueError):
            wd.parse_datetime('05/01/2026')

    def test_aggregation_refuses_unsupported_granularity(self):
        rows = [{'source_time': '2026-01-01 00:00:00', 'pollutant': 'PM2.5', 'avg_numeric': 30.0}]
        out = wd.aggregate_readings(rows, 'daily')
        self.assertFalse(out['supported'])
        self.assertIn('Only 1 source timestamp', out['reason'])

    def test_aggregation_supported_with_two_timestamps(self):
        rows = [{'source_time': '2026-01-01 00:00:00', 'pollutant': 'PM2.5', 'avg_numeric': 30.0},
                {'source_time': '2026-01-01 06:00:00', 'pollutant': 'PM2.5', 'avg_numeric': 50.0}]
        out = wd.aggregate_readings(rows, 'daily')
        self.assertTrue(out['supported'])
        self.assertAlmostEqual(out['points'][0]['value'], 40.0)
        self.assertEqual(out['points'][0]['count'], 2)

    def test_raw_aggregation_keeps_null_numeric_out(self):
        rows = [{'source_time': '2026-01-01 00:00:00', 'pollutant': 'PM2.5', 'avg_numeric': None}]
        self.assertFalse(wd.aggregate_readings(rows, 'raw')['supported'])


class TestStationCatalog(unittest.TestCase):
    def test_catalog_marks_missing_coordinates_and_units(self):
        fake = FakeDB()
        with mock.patch.object(wd, 'query', side_effect=fake.query):
            stations = wd.station_catalog(con=None)
        by_id = {s['id']: s for s in stations}
        self.assertTrue(by_id[1]['has_coordinates'])
        self.assertIsNone(by_id[2]['latitude'])
        self.assertFalse(by_id[2]['has_coordinates'])
        self.assertEqual(by_id[1]['pollutants']['PM2.5']['n'], 2)
        self.assertEqual(by_id[2]['pollutants'], {})

    def test_summary_csv_states_units_not_recorded(self):
        fake = FakeDB()
        with mock.patch.object(wd, 'query', side_effect=fake.query):
            text = wd.summary_csv(con=None)
        self.assertTrue(text.startswith('note,'))
        self.assertIn('units not recorded', text)


class TestAnomalyRecords(unittest.TestCase):
    """Uses the real existing anomaly CSV files shipped in the project."""

    def test_episode_and_observation_counts_match_project_summary(self):
        episodes = wd.list_anomalies(limit=10000)
        self.assertEqual(episodes['total'], 385, 'Project summary states 385 episodes')
        obs = wd._observations()
        flagged = obs[obs['anomaly_new'].astype(str).str.lower() == 'true']
        self.assertEqual(len(flagged), 407, 'Project summary states 407 flagged observations')

    def test_filtering_by_direction_and_search(self):
        spikes = wd.list_anomalies(direction='Pollution spike', limit=10000)
        self.assertTrue(all(e['direction'] == 'Pollution spike' for e in spikes['episodes']))
        self.assertEqual(len(spikes['episodes']), 142)
        found = wd.list_anomalies(query_text='12.9716', limit=10000)
        self.assertGreater(found['matched'], 0)
        self.assertIsNotNone(found['episodes'][0]['latitude'])

    def test_episode_detail_and_missing_episode(self):
        detail = wd.anomaly_detail(2)
        self.assertEqual(detail['episode']['episode_id'], 2)
        self.assertGreater(len(detail['observations']), 0)
        with self.assertRaises(LookupError):
            wd.anomaly_detail(999999)

    def test_anomaly_summary_is_labelled_as_candidates(self):
        summary = wd.anomaly_summary()
        self.assertIn('Candidate flags', summary['status_note'])


class TestSystemStatus(unittest.TestCase):
    def test_included_research_artifacts_are_discoverable(self):
        status = wd.system_status()
        by_id = {a['id']: a for a in status['artifacts']}
        self.assertTrue(by_id['anomaly_review']['available'])
        self.assertTrue(by_id['shap']['available'])
        self.assertTrue(by_id['kmeans']['available'])
        self.assertTrue(by_id['xgboost_model']['available'])
        self.assertNotIn('SHAP explanation outputs', status['missing'])


if __name__ == '__main__':
    unittest.main()
