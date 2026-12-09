"""Independent factual receipt and capacity-hour arithmetic validation."""
import csv,json,gzip,hashlib,math,datetime as dt,calendar,argparse,collections
from decimal import Decimal as F
from pathlib import Path
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1]
ap=argparse.ArgumentParser();ap.add_argument('--cache-root',type=Path);args=ap.parse_args()
sha=lambda b:hashlib.sha256(b).hexdigest()
def read(p):
 return list(csv.DictReader(gzip.open(p,'rt') if p.suffix=='.gz' else p.open()))
def loc(n):return read(OUT/n)
def near(x,y,tol=2e-7):assert math.isclose(float(x),float(y),abs_tol=tol,rel_tol=1e-10),(x,y)
m=json.loads((OUT/'analysis_manifest.json').read_text())
for n,h in m['input_hashes'].items():assert sha((ROOT/n).read_bytes())==h
for x in m['outputs']:
 p=OUT/x['file'];assert sha(p.read_bytes())==x['sha256'] and p.stat().st_size==x['bytes'] and len(read(p))==x['rows']
receipts={r['source_id']:r for r in json.loads((OUT/'source_receipts.json').read_text())}
S={r['evidence_id']:r for r in loc('source_spans.csv')}
assert len(receipts)==11 and len(S)==26
if args.cache_root:
 p=args.cache_root/'contract31_cache';T={}
 for k,r in receipts.items():
  b=gzip.decompress((p/(k+'.html.gz')).read_bytes());t=(p/(k+'.txt')).read_bytes()
  assert r['status']=='captured' and r['http_status']==200 and len(b)==r['bytes'] and sha(b)==r['raw_sha256'] and sha(t)==r['text_sha256'];T[k]=t.decode()
 for r in S.values():
  a,b=int(r['char_start']),int(r['char_end_exclusive']);t=T[r['source_id']]
  assert 0<=a<b<=len(t) and sha(t[a:b].encode())==r['span_sha256']
 print('PASS: 11 filing bodies and 26 exact source spans')
L={r['record_id']:r for r in loc('contract_evidence.csv')};C={r['record_id']:r for r in loc('normalized_contract_rates.csv')}
assert len(L)==len(C)==24 and set(L)==set(C)
for id,r in L.items():
 c=C[id];k=r['evidence_class'][0];assert c['evidence_class']==r['evidence_class']
 assert set(r['evidence_ids'].split(';'))<=set(S)
 assert c['actual_invoice_rate_verified']==c['included_in_contract_index']=='False'
 basis=r['value_basis']
 if r['gpu_count'] and r['term_months'] and r['value_usd'] and basis!='none':
  N=F(r['gpu_count']);M=F(r['term_months']);V=F(r['value_usd'])
  q=M if basis=='term_total' else F(12) if basis=='annualized_run_rate' else F(1)
  h=N*q*730;p=V/h
  near(c['nominal_gpu_capacity_hours_730'],h);near(c['implied_usd_per_capacity_hour_730'],p)
  if k=='A':
   stated=F(r['disclosed_rate_low_usd_gpu_hour']);near(c['contract_total_crosscheck_error_pct'],100*(V/(h*stated)-1))
   assert abs(float(c['contract_total_crosscheck_error_pct']))<.02
  else:near(c['rate_low_usd_gpu_hour'],p);near(c['rate_high_usd_gpu_hour'],p)
  if basis=='term_total' and len(r['service_start'])==10:
   d=dt.date.fromisoformat(r['service_start']);y,mo=divmod(d.year*12+d.month-1+int(M),12)
   e=dt.date(y,mo+1,min(d.day,calendar.monthrange(y,mo+1)[1]))
   near(c['exact_calendar_term_rate_if_start_day_known'],V/(N*24*(e-d).days))
 else:
  assert not c['implied_usd_per_capacity_hour_730']
 if k in ('A','D','E','F','H','I'):
  for x in ('low','high'):near(c['rate_'+x+'_usd_gpu_hour'],r['disclosed_rate_'+x+'_usd_gpu_hour'])
 if k=='X':assert not c['rate_low_usd_gpu_hour'] and not c['rate_high_usd_gpu_hour']
assert sum(not r['rate_low_usd_gpu_hour'] for r in C.values())==4
P=read(ROOT/'data/collection_03/gpu_getdeploying_weekly.csv.gz');D=dt.date.fromisoformat
rows=loc('posted_context_comparisons.csv');assert len(rows)==30
expected=set()
for id,r in L.items():
 k=r['evidence_class'][0]
 if k not in ('A','B','C','D','E','G') or not r['agreement_date']:continue
 expected.add((id,'ON_DEMAND',''))
 if r['term_months'] and k not in ('D','E'):expected.add((id,'RESERVATION',r['term_months']))
assert {(r['record_id'],r['billing_type'],r['reservation_months']) for r in rows}==expected
for r in rows:
 src=L[r['record_id']];date=D(r['anchor_date']);assert r['anchor_date']==(src['agreement_date'] if len(src['agreement_date'])==10 else src['agreement_date']+'-01')
 q=[]
 for v in P:
  if v['gpu_slug']!='nvidia-'+r['gpu'].lower() or v['billing_type']!=r['billing_type'] or v['reservation_months']!=r['reservation_months'] or v['date']=='2026-07-27' or v['date']>='2026-11-30':continue
  d=D(v['date']);end=d if d<D('2026-07-27') else d+dt.timedelta(days=6)
  if end<date:q.append((end,v))
 if not q:assert r['status']=='no_prior_observation' and not r['source_date'];continue
 end,v=max(q,key=lambda x:x[0]);assert r['source_date']==v['date'] and r['source_support_end']==str(end)
 age=(date-end).days;assert int(r['age_days'])==age and int(r['provider_count'])==int(v['provider_count'])
 near(r['offer_price_usd_gpu_hour'],v['provider_median_price'])
 status='stale_over_14_days' if age>14 else 'thin_fewer_than_3_providers' if int(v['provider_count'])<3 else 'context_only'
 assert r['status']==status
 if status=='context_only':
  for s in ('low','high'):near(r['contract_minus_offer_'+s+'_pct'],100*(F(r['contract_rate_'+s])/F(r['offer_price_usd_gpu_hour'])-1))
 else:assert not r['contract_minus_offer_low_pct']
assert dict(collections.Counter(r['status'] for r in rows))==m['comparison_status_counts']=={'context_only':10,'no_prior_observation':17,'thin_fewer_than_3_providers':3}
h=m['hive_same_provider_context'];near(h['discount_min_pct'],100*(1-F('1.85')/F('3.99')));near(h['discount_max_pct'],100*(1-F('1.45')/F('3.99')))
print('PASS: 24 distinct disclosure contexts, 2 direct contract-total checks, 4 unidentifiable rates, 30 prior posted comparison candidates/10 supported, HIVE range')
