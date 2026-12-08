"""Export the fixed CP49 derived daily/period facts; no network or raw replay."""
from pathlib import Path
import argparse
import csv
import hashlib
import io
import json

HERE=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def encoded(x):return (json.dumps(x,sort_keys=True,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
def csv_bytes(rows):
    s=io.StringIO(newline='');w=csv.DictWriter(s,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader()
    for row in rows:
        w.writerow({k:json.dumps(v,separators=(',',':')) if isinstance(v,(list,dict)) else v for k,v in row.items()})
    return s.getvalue().encode()
def build():
    raw=(HERE/'baseline_receipt.json').read_bytes();r=json.loads(raw);m=r['metadata']
    assert r['status']=='captured' and r['kind']=='ad_hoc' and r['week_label_utc'] is None
    summary={'schema_version':1,'checkpoint':49,'scope':'Ad-hoc same-source GPU count and offer-price context',
             'receipt_sha256':sha(raw),'started_utc':r['started_utc'],'finished_utc':r['finished_utc'],
             'requested_closed_utc_days':7,'http_requests':len(r['requests']),
             'daily_model_state_rows':len(m['daily']),'period_model_state_rows':len(m['periods']),
             'metric_counts':{k:{'series':v['series'],'points':v['points']} for k,v in m['metrics'].items()},
             'coverage':m['coverage'],'all_possible_count_strata_present':m['all_possible_count_strata_present'],
             'missing_possible_stratum_days':sum(len(x['missing_count_strata']) for x in m['daily']),
             'periods':m['periods'],'scheduled_weekly_receipts':0,
             'gates':{'bounded_capture_and_replay':'PASS','market_complete_coverage':'NOT_ESTABLISHED','paid_price':'NOT_ESTABLISHED','causal_effect':'NOT_ESTABLISHED'},
             'limits':m['limits']}
    out={'gpu_daily.csv':csv_bytes(m['daily']),'gpu_periods.csv':csv_bytes(m['periods']),'summary.json':encoded(summary)}
    inputs=[]
    for path in [HERE/'baseline_receipt.json',HERE/'gpu_source.json',*sorted((HERE/'captured_software').glob('*')),*sorted((HERE/'captured_configs').glob('*'))]:
        b=path.read_bytes();inputs.append({'file':str(path.relative_to(HERE)),'bytes':len(b),'sha256':sha(b)})
    manifest={'schema_version':1,'inputs':inputs,'outputs':[{'file':n,'bytes':len(b),'sha256':sha(b)} for n,b in out.items()],
              'reproduction':'Fixed observed-support derived facts; optional raw cache independently verifies original extraction'}
    out['manifest.json']=encoded(manifest);return out
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--check',action='store_true');a=p.parse_args()
    for name,b in build().items():
        target=HERE/name
        if a.check:assert target.read_bytes()==b,name
        else:target.write_bytes(b)
    print(json.dumps({'status':'PASS','mode':'check' if a.check else 'build','outputs':4}))
