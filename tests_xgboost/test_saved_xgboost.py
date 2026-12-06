import tempfile
import unittest
from pathlib import Path
import pandas as pd
from historical_xgboost_service import load_saved_xgboost,closest_historical_site,historical_window,find_prediction_files

class XGBoostHistoricalTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        self.folder=self.root/'historical_results'
        self.folder.mkdir()
    def create(self, data, name='test_predictions_with_baselines.csv'):
        p=self.folder/name
        pd.DataFrame(data).to_csv(p,index=False)
        return p
    def test_saved_xgb_is_displayed_not_random_forest(self):
        file=self.create({'site':['28.6139_77.2090'],'Latitude':[28.6139],'Longitude':[77.209],
                          'Datetime':['2025-10-01 04:00:00'],'target_time':['2025-10-01 05:00:00'],
                          'actual':[42],'predicted':[111.0],'xgb_predicted':[43.0]})
        df=load_saved_xgboost(file)
        self.assertEqual(df.iloc[0]['xgb_predicted'],43.)
        site=closest_historical_site(df,28.61,77.21)
        self.assertEqual(site['site'],'28.6139_77.2090')
        self.assertEqual(len(historical_window(df,site['site'])),1)
        found,_=find_prediction_files(self.root)
        self.assertEqual(found,file)
    def test_random_forest_only_not_accepted(self):
        file=self.create({'site':['28.6139_77.2090'],'target_time':['2025-10-01 05:00:00'],'predicted':[42]})
        with self.assertRaises(ValueError): load_saved_xgboost(file)
        found,_=find_prediction_files(self.root)
        self.assertIsNone(found)
    def test_wrong_one_hour_alignment_rejected(self):
        file=self.create({'site':['28.6139_77.2090'],'Datetime':['2025-10-01 01:00:00'],
                          'target_time':['2025-10-01 05:00:00'],'xgb_predicted':[42]})
        with self.assertRaisesRegex(ValueError,'one hour'):load_saved_xgboost(file)
    def test_extrapolation_blocked(self):
        f=self.create({'site':['28.6139_77.2090'],'target_time':['2025-10-01 05:00:00'],'xgb_predicted':[42]})
        df=load_saved_xgboost(f)
        self.assertIsNone(closest_historical_site(df,17.385,78.4867))
    def test_no_invalid_predictions(self):
        f=self.create({'site':['28.6139_77.2090']*3,
                       'target_time':['2025-10-01 05:00:00','2025-10-01 06:00:00','2025-10-01 07:00:00'],
                       'xgb_predicted':[42,-1,float('nan')]})
        df=load_saved_xgboost(f)
        self.assertEqual(len(df),1)
    def test_duplicate_rows_rejected(self):
        f=self.create({'site':['28.6139_77.2090']*2,'target_time':['2025-10-01 05:00:00']*2,'xgb_predicted':[42,43]})
        with self.assertRaisesRegex(ValueError,'duplicate'):load_saved_xgboost(f)
    def test_split_file_merge(self):
        xgb=self.create({'site':['28.6139_77.2090'],'target_time':['2025-10-01 05:00:00'],'xgb_predicted':[42]},'xgboost_test_predictions.csv')
        base=self.create({'site':['28.6139_77.2090'],'target_time':['2025-10-01 05:00:00'],'actual':[43],'Latitude':[28.6139],'Longitude':[77.209]},'test_predictions_final.csv')
        df=load_saved_xgboost(xgb,base)
        self.assertEqual(float(df.iloc[0]['actual']),43.)
        self.assertEqual(float(df.iloc[0]['xgb_predicted']),42.)
        out,companion=find_prediction_files(self.root)
        self.assertEqual((out,companion),(xgb,base))

if __name__=='__main__': unittest.main()
