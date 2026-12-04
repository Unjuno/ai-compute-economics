import unittest, datetime as dt
from analysis.pilot import *

class PilotTest(unittest.TestCase):
    def test_coverage(self):
        r=gpu_panel(read(DATA/'h100_reconstructed.csv'),'skypilot-catalog')
        o=gpu_panel(read(DATA/'h100_observed.csv'),'gpueconomy')
        self.assertEqual((len(r),len(o)),(99,13))
        self.assertEqual(stats(r)['missing_weeks'],0)
        self.assertEqual(stats(o)['completed_weeks'],12)
    def test_event_and_no_future_imputation(self):
        p=gpu_panel(read(DATA/'h100_reconstructed.csv'),'skypilot-catalog')
        r=gpu_event(p,{'announcement_date':'2025-01-20','model':'R1','event_id':'r1'})
        self.assertAlmostEqual(r[-1]['index_change_pct'],-14.1)
        self.assertEqual(gpu_event(p,{'announcement_date':'2025-01-06','model':'x','event_id':'x'})[0]['status'],'insufficient_coverage')
    def test_token_interval(self):
        rows=read(DATA/'token_change_examples.csv')
        r=next(x for x in rows if x['model']=='Codestral')
        self.assertEqual(relation(r,dt.date(2025,1,20),42),'possible_overlap_only')
        r=next(x for x in rows if x['model']=='DeepSeek R1')
        self.assertEqual(relation(r,dt.date(2025,1,20),42),'possible_overlap_only') # March 4 = 43 days
        r=next(x for x in rows if x['model']=='o3')
        self.assertEqual(relation(r,dt.date(2025,4,29),42),'confirmed_in_window')
    def test_mixed_source_rejected(self):
        rows=read(DATA/'h100_reconstructed.csv')
        rows[0]['source']='gpueconomy'
        with self.assertRaises(ValueError): gpu_panel(rows,'skypilot-catalog')
    def test_price_direction(self):
        rows=read(DATA/'token_change_examples.csv')
        for r in rows: token_validate(r)
        rows[0]['kind']='cut'
        with self.assertRaises(ValueError): token_validate(rows[0])
