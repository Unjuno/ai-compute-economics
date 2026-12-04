"""Offline source audit; Python 3.11+, standard library only.

Usage: python audit_sources.py --source-dir DIR [--pilot-dir DIR]
"""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
import csv
import datetime as dt
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import json
import math
from pathlib import Path
import statistics as st


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def quantile(values, q):
    a = sorted(values)
    index = (len(a)-1)*q
    low = int(index)
    high = min(low+1, len(a)-1)
    return a[low] + (a[high]-a[low])*(index-low)


def token_audit(source):
    payload = json.loads((source/'llm-api-price-history.json').read_text())
    rows = payload['rows']
    groups = defaultdict(list)
    for r in rows:
        if r['currency'] == 'USD' and not r['anomaly']:
            groups[(r['provider'],r['series'])].append(r)
    counts = Counter()
    repeated = stable = 0
    gaps, changed_gaps, calculated = [], [], []
    for key, series in groups.items():
        series.sort(key=lambda r:(r['timestamp'],r['id']))
        repeated += len(series)>1
        any_change = False
        for a,b in zip(series,series[1:]):
            gap = (dt.date.fromisoformat(b['date'])-dt.date.fromisoformat(a['date'])).days
            gaps.append(gap)
            if (a['input'],a['output']) == (b['input'],b['output']):
                continue
            any_change = True
            if a['promo'] or b['promo']:
                counts['promo'] += 1
                continue
            kind = 'cut' if a['input']>=b['input'] and a['output']>=b['output'] else 'rise' if a['input']<=b['input'] and a['output']<=b['output'] else 'mixed'
            counts[kind] += 1
            changed_gaps.append(gap)
            calculated.append((key[0],b['model'],a['archiveUrl'],b['archiveUrl'],a['input'],b['input'],a['output'],b['output'],kind))
        stable += len(series)>1 and not any_change
    published = [(r['provider'],r['model'],*r['archiveUrls'],*r['input'],*r['output'],r['kind']) for r in payload['changes']]
    by_id = {r['id']:r for r in rows}
    csv_rows = read_csv(source/'llm-api-price-history.csv')
    differences = []
    for r in csv_rows:
        target = by_id[r['id']]
        for a,b in [('provider','provider'),('series','series'),('date','date'),('timestamp','timestamp'),('currency','currency'),('archive_url','archiveUrl'),('page_url','pageUrl')]:
            if r[a] != target[b]: differences.append({'id':r['id'],'field':a})
        for a,b in [('input_per_1m','input'),('output_per_1m','output')]:
            if float(r[a]) != target[b]: differences.append({'id':r['id'],'field':a})
        for k in ['promo','anomaly']:
            if (r[k]=='true') != target[k]: differences.append({'id':r['id'],'field':k})
    return {'rows':len(rows),'csv_rows':len(csv_rows),'csv_json_differences':differences,
        'duplicate_ids':len(rows)-len(by_id),'usd_rows':sum(r['currency']=='USD' for r in rows),
        'eur_rows':sum(r['currency']=='EUR' for r in rows),'promo_rows':sum(r['promo'] for r in rows),
        'anomalous_rows':sum(r['anomaly'] for r in rows),'raw_provider_series_keys':len({(r['provider'],r['series']) for r in rows}),
        'eligible_usd_nonanomalous_rows':sum(map(len,groups.values())),'eligible_usd_series':len(groups),
        'recomputed_change_counts':dict(counts),'recomputed_changes_match_all_upstream_entries':Counter(calculated)==Counter(published),
        'repeated_series':repeated,'unchanged_repeated_series':stable,'adjacent_intervals':len(gaps),
        'observation_gap_median_days':st.median(gaps),'observation_gap_p90_days':quantile(gaps,.9),
        'observation_gap_p95_days':quantile(gaps,.95),'observation_gap_max_days':max(gaps),
        'observation_gap_zero_days':gaps.count(0),'observation_gap_over_90_days':sum(v>90 for v in gaps),
        'change_interval_median_days':st.median(changed_gaps),'change_interval_p90_days':quantile(changed_gaps,.9),
        'change_interval_max_days':max(changed_gaps),'quantile_method':'linear interpolation at (n-1)*q',
        'snapshots_used':len({(r['provider'],r['timestamp']) for r in rows}),
        'snapshot_status_counts':dict(Counter(r['status'] for r in payload['snapshots']))}


def gpu_audit(source):
    history = json.loads((source/'history.json').read_text())
    source_rows = defaultdict(list)
    for model in history['models']:
        for series in model['series']: source_rows[series['source']].extend(series['weeks'])
    rounding_differences = [Decimal(str(r['min_usd_per_gpu_hour']))-Decimal(str(r['median_usd_per_gpu_hour'])) for rows in source_rows.values() for r in rows if Decimal(str(r['min_usd_per_gpu_hour']))>Decimal(str(r['median_usd_per_gpu_hour']))]
    index = read_csv(source/'price-index.csv')
    receipts = []
    previous = None
    chained = 100.0
    for published in index:
        iso = dt.date.fromisoformat(published['week_start']).isocalendar()
        name = f'{iso.year}-W{iso.week:02d}.csv'
        path = source/'receipts'/name
        rows = [r for r in read_csv(path) if r['included']=='true']
        price = st.median(Decimal(r['usd_per_gpu_hour']) for r in rows).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
        current = {(r['provider_id'],r['region']):float(r['usd_per_gpu_hour']) for r in rows}
        if len(current)!=len(rows): raise ValueError('Duplicate receipt provider/region')
        matched = None
        if previous is not None:
            common = previous.keys() & current.keys()
            matched = len(common)
            chained *= math.exp(st.mean(math.log(current[k]/previous[k]) for k in common))
        receipts.append({'file':name,'week_start':published['week_start'],'vintage':published['vintage'],
            'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'bytes':path.stat().st_size,
            'median_matches':price==Decimal(published['usd_per_gpu_hour']),
            'counts_match':len(rows)==int(published['quotes']) and len({r['provider_id'] for r in rows})==int(published['providers']),
            'matched_pairs':matched,'recomputed_unrounded_index':chained,'published_index':float(published['index_base100']),
            'index_matches_published_precision':abs(chained-float(published['index_base100']))<=.0500001})
        previous = current
    return {'models':len(history['models']),'model_week_points':sum(map(len,source_rows.values())),
        'model_week_coverage':{k:{'points':len(rs),'earliest':min(r['week_start'] for r in rs),'latest':max(r['week_start'] for r in rs)} for k,rs in source_rows.items()},
        'minimum_above_rounded_median_rows':len(rounding_differences),
        'maximum_rounding_difference_usd_per_gpu_hour':float(max(rounding_differences,default=Decimal(0))),
        'all_minimum_median_differences_within_half_cent':all(v<=Decimal('.005') for v in rounding_differences),
        'reconstructed_index_weeks':len(read_csv(source/'price-index-history.csv')),
        'direct_index_weeks':len(index),'final_direct_index_weeks':sum(r['vintage']=='final' for r in index),
        'receipt_results':receipts,'all_receipt_checks_pass':all(r['median_matches'] and r['counts_match'] and r['index_matches_published_precision'] for r in receipts)}


def reconcile_pilot(source,pilot):
    result = {}
    for name,raw in [('h100_reconstructed.csv','price-index-history.csv'),('h100_observed.csv','price-index.csv')]:
        rows = read_csv(pilot/name)
        target = {r['week_start']:r for r in read_csv(source/raw)}
        diff = []
        for r in rows:
            t = target.get(r['week_start'])
            if t is None: diff.append({'week_start':r['week_start'],'field':'missing'}); continue
            for k in ['usd_per_gpu_hour','index_base100','providers']:
                if float(r[k])!=float(t[k]): diff.append({'week_start':r['week_start'],'field':k,'pilot':r[k],'upstream':t[k]})
        result[name] = {'pilot_rows':len(rows),'source_rows':len(target),'differences':diff}
    d = json.loads((source/'llm-api-price-history.json').read_text())
    providers = {r['name']:r['id'] for r in d['providers']}
    matched,unmatched = [],[]
    for r in read_csv(pilot/'token_change_examples.csv'):
        candidates = [c for c in d['changes'] if c['provider']==providers[r['provider']] and c['model'].casefold()==r['model'].casefold() and c['between']==[r['before_capture'],r['after_capture']] and c['input']==[float(r['input_before']),float(r['input_after'])] and c['output']==[float(r['output_before']),float(r['output_after'])]]
        if not candidates: unmatched.append(r)
        else: matched.append({'pilot_model':r['model'],'archiveUrls':[c['archiveUrls'] for c in candidates]})
    result['token_change_examples.csv'] = {'pilot_rows':len(matched)+len(unmatched),'matched':len(matched),'unmatched':unmatched,'matches':matched}
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--source-dir',type=Path,default=Path(__file__).resolve().parent)
    p.add_argument('--pilot-dir',type=Path)
    args = p.parse_args()
    summary = {'gpu':gpu_audit(args.source_dir),'tokens':token_audit(args.source_dir)}
    (args.source_dir/'audit_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    (args.source_dir/'receipt_validation.json').write_text(json.dumps(summary['gpu']['receipt_results'],indent=2)+'\n')
    (args.source_dir/'token_independent_validation.json').write_text(json.dumps(summary['tokens'],indent=2)+'\n')
    if args.pilot_dir:
        (args.source_dir/'pilot_reconciliation.json').write_text(json.dumps(reconcile_pilot(args.source_dir,args.pilot_dir),indent=2)+'\n')
    print(json.dumps({'gpu_receipts_pass':summary['gpu']['all_receipt_checks_pass'],
        'token_changes_equal':summary['tokens']['recomputed_changes_match_all_upstream_entries'],
        'token_csv_json_equal':not summary['tokens']['csv_json_differences']}))


if __name__=='__main__': main()
