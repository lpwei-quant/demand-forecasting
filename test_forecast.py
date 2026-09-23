import csv
import json
import unittest
from datetime import datetime,timedelta
import numpy as np
import pandas as pd
from build import ROOT,FEATURES,features,metrics,block_interval

class ForecastChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw=pd.read_csv(ROOT/'data/raw/hour.csv')
        cls.frame=features(cls.raw)

    def test_future_targets_cannot_change_origin_features(self):
        altered=self.raw.copy()
        altered.loc[pd.to_datetime(altered.dteday)>='2012-10-10','cnt']=999999
        result=features(altered)
        pd.testing.assert_frame_equal(self.frame.loc['2012-10-10',FEATURES],result.loc['2012-10-10',FEATURES])

    def test_lags_match_clock_time_from_independent_mapping(self):
        mapping={}
        with (ROOT/'data/raw/hour.csv').open(newline='',encoding='utf-8') as f:
            for row in csv.DictReader(f):
                ts=datetime.fromisoformat(row['dteday'])+timedelta(hours=int(row['hr']))
                mapping[ts]=int(row['cnt'])
        for lag in [24,168]:
            expected=[mapping.get(t.to_pydatetime()-timedelta(hours=lag),np.nan) for t in self.frame.index]
            np.testing.assert_allclose(self.frame[f'lag{lag}'],expected,equal_nan=True)

    def test_saved_forecasts_dates_and_metrics(self):
        with (ROOT/'results/test_predictions.csv').open(newline='',encoding='utf-8') as handle:
            rows=list(csv.DictReader(handle))
        ae=[];be=[];sq=[];total=0
        for r in rows:
            stamp=datetime.fromisoformat(r['timestamp'])
            origin=datetime.fromisoformat(r['forecast_origin'])
            self.assertEqual(origin,stamp.replace(hour=0,minute=0,second=0))
            self.assertGreaterEqual(stamp,datetime(2012,10,1))
            self.assertLess(stamp,datetime(2013,1,1))
            y,p,b=map(float,[r['actual'],r['prediction'],r['baseline']])
            ae.append(abs(y-p));be.append(abs(y-b));sq.append((y-p)**2);total+=y
        summary=json.loads((ROOT/'results/summary.json').read_text(encoding='utf-8'))
        self.assertEqual(len(rows),summary['test']['n'])
        self.assertAlmostEqual(sum(ae)/len(ae),summary['test']['mae'],places=10)
        self.assertAlmostEqual(sum(ae)/total,summary['test']['wape'],places=10)
        self.assertAlmostEqual((sum(sq)/len(sq))**.5,summary['test']['rmse'],places=10)
        self.assertAlmostEqual(1-sum(ae)/sum(be),summary['relative_mae_reduction'],places=10)

    def test_no_forbidden_features_and_source_accounting(self):
        self.assertFalse({'casual','registered','cnt','temp','atemp','hum','windspeed','weathersit'} & set(FEATURES))
        self.assertEqual(len(self.frame),17544)
        self.assertEqual(int(self.frame.cnt.notna().sum()),17379)
        self.assertEqual(int(self.frame.cnt.isna().sum()),165)
        summary=json.loads((ROOT/'results/summary.json').read_text(encoding='utf-8'))
        for c in summary['coverage']:
            self.assertLessEqual(c['eligible_hours'],c['observed_hours'])
            self.assertLessEqual(c['observed_hours'],c['grid_hours'])

    def test_block_bootstrap_known_constant_difference(self):
        result=block_interval(np.full(30,-5.0),reps=50)
        self.assertEqual(result['lower'],-5)
        self.assertEqual(result['upper'],-5)
        with self.assertRaises(ValueError):
            metrics([0,0],[1,2])

if __name__=='__main__':
    unittest.main()
