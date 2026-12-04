"""Offline integration tests. Fixture data are never written to the real dataset."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
from src import pipeline as p

class IntegrationTests(unittest.TestCase):
    def test_end_to_end_and_corruption(self):
        sha = 'a' * 40
        stamp = '2025-01-20T01:00:00Z'
        payloads = {
            p.GPU+'price-index.csv': b'week_start,usd_per_gpu_hour,providers,vintage\n2026-09-07,1.5,3,final\n',
            p.GPU+'price-index-history.csv': b'week_start,usd_per_gpu_hour,providers,source\n2025-01-06,2,4,skypilot-catalog\n',
            p.GPU+'history.json': json.dumps({'models':[{'gpu_id':'fixture','series':[{'source':'gpueconomy','weeks':[{'week_start':'2026-09-07','median_usd_per_gpu_hour':2,'min_usd_per_gpu_hour':1,'providers':3}]}]}]}).encode(),
            p.GPU+'prices.csv': b'provider_id,gpu_id,price_type,region,usd_per_gpu_hour,source_url,scraped_at,status\nfixture,fixture,on_demand,us,1.5,https://example.com,2026-09-07T00:00:00Z,live\n',
            'https://api.github.com/repos/BerriAI/litellm/commits?path='+p.LITE_PATH+'&per_page=1':json.dumps([{'sha':sha,'commit':{'committer':{'date':stamp}}}]).encode(),
            p.LITE_RAW+sha+'/'+p.LITE_PATH:json.dumps({'fixture':{'mode':'chat','litellm_provider':'fixture','input_cost_per_token':1e-6,'output_cost_per_token':2e-6}}).encode(),
            p.LITE_RAW+sha+'/LICENSE':b'MIT License\nBerri AI\nPermission is hereby granted',
        }
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root/'data/events').mkdir(parents=True)
            shutil.copy(p.DATA/'events/model_releases.csv',root/'data/events/model_releases.csv')
            with patch.object(p,'ROOT',root), patch.object(p,'DATA',root/'data'), patch.object(p,'fetch',side_effect=payloads.__getitem__):
                p.collect_gpu()
                p.collect_tokens()
                p.validate()
                p.summarize()
                self.assertIn('2025-01-20',(root/'docs/status.md').read_text())
                p.collect_tokens()  # same commit: immutable snapshot, idempotent
                self.assertEqual(len(list((root/'data/tokens/snapshots').glob('*.gz'))),1)
                p.validate()
                (root/'data/gpu/latest_quotes.csv').write_text('corrupted')
                with self.assertRaises(ValueError): p.validate()

    def test_collection_fails_on_unknown_schema(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            with patch.object(p,'ROOT',root), patch.object(p,'DATA',root/'data'), patch.object(p,'fetch',return_value=b'a,b\n1,2\n'):
                with self.assertRaises(ValueError): p.collect_gpu()
                self.assertFalse((root/'data/gpu/manifest.json').exists())
