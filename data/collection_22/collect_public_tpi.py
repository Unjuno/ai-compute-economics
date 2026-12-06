#!/usr/bin/env python3
"""Acquire the anonymous data requests used by tokenpriceindex.com's public UI.

Research-only collection. Data are CC BY-NC 4.0 according to /data; this script
is not permission to redistribute raw data or to treat the series as verified
market-effective history. Output belongs in a cache outside the public repo.
No credentials, cookies, guessed entity names, or write endpoints are used.

Use --verify-only to recheck an existing cache without network requests.
"""
import argparse
import collections
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import re
import urllib.parse
import urllib.request

ORIGIN = 'https://tokenpriceindex.com'
QUERIES = {
    'TPISnapshot': {'sort': 'week_ending', 'limit': 500},
    'PriceEvent': {'q': json.dumps({'status': 'published'}, separators=(',', ':')), 'sort': '-effective_date', 'limit': 500},
    'ModelSpec': {'q': json.dumps({'is_index_member': True, 'is_active': True}, separators=(',', ':')), 'sort': '-launched_date', 'limit': 200},
}


def get(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=25) as response:
        body = response.read()
        return body, {
            'url': url, 'method': 'GET', 'status': response.status,
            'content_type': response.headers.get('Content-Type'),
            'fetched_at_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
            'length_bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest(),
        }


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + '\n')


def collect(out):
    body, receipt = get(ORIGIN + '/data')
    asset = re.search(r'<script[^>]+src=[\"\x27](/assets/index-[^\"\x27]+\.js)', body.decode())
    if not asset:
        raise ValueError('Public JS asset changed: inspect the public page before proceeding.')
    js, js_receipt = get(ORIGIN + asset.group(1))
    text = js.decode()
    app_match = re.search(r'appId:al\("app_id",\{defaultValue:"([a-z0-9]+)"\}', text)
    if not app_match or 'requiresAuth:!1' not in text:
        raise ValueError('Anonymous public client configuration changed; manual review required.')
    for entity in QUERIES:
        if f'entities.{entity}.' not in text:
            raise ValueError('Requested entity is not present in the public UI asset.')
    app = app_match.group(1)
    (out / 'public_data_page.html').write_bytes(body)
    (out / 'public_frontend.js').write_bytes(js)
    dump(out / 'public_data_page.receipt.json', receipt)
    dump(out / 'public_frontend.receipt.json', js_receipt)
    for entity, params in QUERIES.items():
        url = ORIGIN + f'/api/apps/{app}/entities/{entity}?' + urllib.parse.urlencode(params)
        raw, meta = get(url, {'X-App-Id': app, 'Accept': 'application/json'})
        data = json.loads(raw)
        if not isinstance(data, list) or len(data) >= params['limit']:
            raise ValueError(f'{entity}: unexpected schema or query cap reached; do not assume completeness.')
        meta['row_count'] = len(data)
        meta['authentication'] = 'none; X-App-Id is the identifier exposed in public JS'
        (out / (entity + '.json')).write_bytes(raw)
        dump(out / (entity + '.receipt.json'), meta)


def verify(out):
    datasets = {}
    for name in QUERIES:
        raw = (out / (name + '.json')).read_bytes()
        receipt = json.loads((out / (name + '.receipt.json')).read_text())
        assert hashlib.sha256(raw).hexdigest() == receipt['sha256'], name
        datasets[name] = json.loads(raw)
        assert len(datasets[name]) == receipt['row_count'], name
    snapshots = sorted(datasets['TPISnapshot'], key=lambda row: row['week_ending'])
    events = datasets['PriceEvent']
    members = datasets['ModelSpec']
    dates = [row['week_ending'] for row in snapshots]
    assert len(dates) == len(set(dates)), 'Duplicate snapshot dates'
    weekly = [row for row in snapshots if row['week_ending'] >= '2026-05-15']
    intervals = [(dt.date.fromisoformat(b['week_ending']) - dt.date.fromisoformat(a['week_ending'])).days for a, b in zip(weekly, weekly[1:])]
    assert set(intervals) <= {7}, 'Formal weekly cadence has gaps or duplicate intervals'
    prices = []
    for model in members:
        records = [row for row in events if row['model_id'] == model['model_id'] and row['effective_date'] <= snapshots[-1]['week_ending']]
        if not records:
            raise ValueError('Active member has no published price observation')
        latest_date = max(row['effective_date'] for row in records)
        rates = {(row['input_per_mtok'], row['output_per_mtok']) for row in records if row['effective_date'] == latest_date}
        if len(rates) != 1:
            raise ValueError('Conflicting latest prices; semantic review required')
        pin, pout = rates.pop()
        prices.append(0.7 * pin + 0.3 * pout)
    assert all(price > 0 for price in prices)
    gm = math.exp(sum(math.log(price) for price in prices) / len(prices))
    difference = abs(gm - snapshots[-1]['tpi_value'])
    counts = collections.Counter((row['model_id'], row['effective_date'], row['event_type']) for row in events)
    result = {
        'snapshot_rows': len(snapshots), 'unique_snapshot_dates': len(set(dates)),
        'first_date': dates[0], 'last_date': dates[-1],
        'pre_formal_rows': len(snapshots) - len(weekly), 'formal_weekly_rows': len(weekly),
        'formal_interval_days': dict(collections.Counter(intervals)),
        'price_event_rows': len(events), 'missing_source_url': sum(not row.get('source_url') for row in events),
        'event_types': dict(collections.Counter(row['event_type'] for row in events)),
        'extra_rows_on_model_date_type_keys': sum(count - 1 for count in counts.values() if count > 1),
        'active_members': len(members), 'current_recomputed_geometric_mean': gm,
        'current_snapshot_value': snapshots[-1]['tpi_value'], 'absolute_difference': difference,
        'four_decimal_rounding_tolerance': 0.00005, 'current_arithmetic_pass': difference <= 0.00005,
        'limitation': 'Counts and latest arithmetic only. Historical composition, provenance and market-effective dates are not validated by these checks.',
    }
    dump(out / 'computed_checks.json', result)
    print(json.dumps(result, ensure_ascii=False))
    if not result['current_arithmetic_pass']:
        raise ValueError('Latest published index differs beyond four-decimal rounding')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if not args.verify_only:
        collect(args.out)
    verify(args.out)
