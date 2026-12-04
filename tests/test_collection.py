"""Collection gates: currencies, archive identity, rounding and raw-byte preservation."""
import copy
import gzip
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
from src import pipeline as p


def archive_payload():
    rows = []
    specs = [('paid', 'USD', 1, 2, False, False), ('eur', 'EUR', 1, 2, False, False),
             ('promo', 'USD', 1, 2, True, False), ('anomaly', 'USD', 1, 0, False, True),
             ('zero', 'USD', 0, 0, False, False)]
    for series, currency, a, b, promo, anomaly in specs:
        rows.append(dict(id='p-20250101000000-' + series, provider='p', model=series, series=series,
            date='2025-01-01', timestamp='20250101000000', currency=currency,
            input=a, output=b, cached=None, promo=promo, anomaly=anomaly,
            archiveUrl='https://web.archive.org/web/20250101000000id_/https://example.com/pricing',
            pageUrl='https://example.com/pricing', unitOriginal='per 1M tokens', note='', extractor='fixture'))
    return dict(license={'name': 'CC BY 4.0'}, version='2025-01-02', checked='2025-01-02',
        providers=[{'id': 'p'}], rows=rows, summary={'rows': 5, 'usdRows': 4})


class CollectionTests(unittest.TestCase):
    def test_currency_promotions_and_zero_prices_are_separate(self):
        rows, quality = p.broadrouter_rows(json.dumps(archive_payload()).encode())
        by_key = {r['series']: r for r in rows}
        self.assertEqual(quality['eligible_standard_usd_rows'], 2)
        self.assertEqual(quality['eligible_paid_standard_usd_rows'], 1)
        self.assertEqual(by_key['eur']['input_per_million_tokens'], '1')
        self.assertEqual(by_key['eur']['currency'], 'EUR')
        for key in ['eur', 'promo', 'anomaly', 'zero']:
            self.assertEqual(by_key[key]['eligible_paid_standard_usd'], 'false')
        self.assertEqual(by_key['zero']['price_status'], 'zero_listed')

    def test_capture_identity_and_declared_counts_are_checked(self):
        for mutation in ['date', 'duplicate', 'summary', 'boolean']:
            payload = archive_payload()
            if mutation == 'date': payload['rows'][0]['date'] = '2025-01-02'
            elif mutation == 'duplicate': payload['rows'].append(copy.deepcopy(payload['rows'][0]))
            elif mutation == 'summary': payload['summary']['rows'] += 1
            else: payload['rows'][0]['promo'] = 'false'
            with self.assertRaises(ValueError, msg=mutation):
                p.broadrouter_rows(json.dumps(payload).encode())

    def test_rounding_bound_preserves_source_values(self):
        payload = {'models': [{'gpu_id': 'fixture', 'series': [{'source': 'gpueconomy', 'weeks': [
            {'week_start': '2026-11-09', 'median_usd_per_gpu_hour': .15,
             'min_usd_per_gpu_hour': .155, 'providers': 1}]}]}]}
        row = p.gpu_history(json.dumps(payload).encode())[0]
        self.assertEqual(row['min_usd_per_gpu_hour'], .155)
        self.assertEqual(row['median_usd_per_gpu_hour'], .15)
        self.assertTrue(row['rounding_note'])
        payload['models'][0]['series'][0]['weeks'][0]['min_usd_per_gpu_hour'] = .1551
        with self.assertRaises(ValueError): p.gpu_history(json.dumps(payload).encode())

    def test_fractional_provider_count_is_rejected(self):
        with self.assertRaises(ValueError):
            p.gpu_index(b'week_start,usd_per_gpu_hour,providers,source\n2025-01-06,1,4.5,skypilot-catalog\n', historical=True)

    def test_import_preserves_raw_bytes_and_detects_corruption(self):
        raw = json.dumps(archive_payload(), indent=2).encode()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); source = root / 'input'; source.mkdir()
            (source / 'llm-api-price-history.json').write_bytes(raw)
            (root / 'data/events').mkdir(parents=True)
            shutil.copy(p.DATA / 'events/model_releases.csv', root / 'data/events/model_releases.csv')
            with patch.object(p, 'ROOT', root), patch.object(p, 'DATA', root / 'data'):
                p.collect_broadrouter(source); p.validate()
                manifest = json.loads((root / 'data/broadrouter/manifest.json').read_text())
                raw_path = root / manifest['raw_file']
                self.assertEqual(gzip.decompress(raw_path.read_bytes()), raw)
                self.assertEqual(manifest['collection_kind'], 'local_source_import')
                raw_path.write_bytes(gzip.compress(raw + b'\n', mtime=0))
                with self.assertRaisesRegex(ValueError, 'checksum'): p.validate()


if __name__ == '__main__': unittest.main()
