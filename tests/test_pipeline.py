import datetime as dt
import json
import unittest
from src.pipeline import gpu_index, gpu_history, token_rows, numeric, unique, read_csv, csv_bytes

class PipelineTests(unittest.TestCase):
    def test_index_separation(self):
        b = b'week_start,usd_per_gpu_hour,providers,source\n2025-01-06,2.1,4,skypilot-catalog\n'
        self.assertEqual(len(gpu_index(b,historical=True)),1)
        with self.assertRaises(ValueError): gpu_index(b,historical=False)
    def test_invalid_index(self):
        for b in [b'week_start,usd_per_gpu_hour,providers,vintage\n2026-09-07,-1,3,final\n', b'week_start,usd_per_gpu_hour,providers,vintage\n2026-09-08,1,3,final\n']:
            with self.assertRaises(ValueError): gpu_index(b,historical=False)
    def test_gpu_history(self):
        p = {'models':[{'gpu_id':'fixture','series':[{'source':'gpueconomy','weeks':[{'week_start':'2026-09-07','median_usd_per_gpu_hour':2,'min_usd_per_gpu_hour':1,'providers':3}]}]}]}
        self.assertEqual(gpu_history(json.dumps(p).encode())[0]['gpu_id'],'fixture')
        p['models'][0]['series'][0]['source']='unknown'
        with self.assertRaises(ValueError): gpu_history(json.dumps(p).encode())
    def test_tokens_units_and_exclusions(self):
        p = {'a':{'mode':'chat','litellm_provider':'fixture','input_cost_per_token':1e-6,'output_cost_per_token':4e-6},'b':{'mode':'embedding'},'c':{'mode':'chat','litellm_provider':'fixture','input_cost_per_token':1e-6}}
        rows, exclusions = token_rows(json.dumps(p).encode(),'a'*40,'2025-01-01T00:00:00Z')
        self.assertEqual(rows[0]['input_usd_per_million_tokens'],'1')
        self.assertEqual(rows[0]['output_usd_per_million_tokens'],'4')
        self.assertEqual(sum(exclusions.values()),2)
    def test_zero_token_is_valid(self):
        self.assertEqual(numeric(0),0)
        for val in [-1,float('inf'),float('nan'),True,None]:
            with self.assertRaises(ValueError): numeric(val)
    def test_duplicate(self):
        with self.assertRaises(ValueError): unique([{'k':'x'},{'k':'x'}],['k'])
    def test_csv_validation(self):
        with self.assertRaises(ValueError): read_csv(b'a,a\n1,2\n')
        with self.assertRaises(ValueError): read_csv(b'a,b\n1\n')
        self.assertEqual(read_csv(csv_bytes(['a'],[{'a':'x'}]))[1],[{'a':'x'}])
    def test_timestamp_and_commit(self):
        with self.assertRaises(ValueError): token_rows(b'{}','main','2025-01-01T00:00:00Z')
        with self.assertRaises(ValueError): token_rows(b'{}','a'*40,'2025-01-01T00:00:00')

if __name__ == '__main__': unittest.main()
