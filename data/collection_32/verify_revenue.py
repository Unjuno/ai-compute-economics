"""Independent receipt, scope and Decimal arithmetic verification.
Optional cache-root checks original bytes and all reviewed source span hashes.
Does not certify source authors' rate claims or independently observed payments.
"""
import csv,json,gzip,hashlib,argparse,math,datetime as dt
from decimal import Decimal as D
from pathlib import Path
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1]
ap=argparse.ArgumentParser();ap.add_argument('--cache-root',type=Path);args=ap.parse_args()
sha=lambda b:hashlib.sha256(b).hexdigest()
def read(p):return list(csv.DictReader(p.open()))
def loc(n):return read(OUT/n)
def near(a,b,tol=1e-8):
 assert math.isclose(float(a),float(b),abs_tol=tol,rel_tol=1e-10),(a,b)
for n in ('evidence_manifest.json','analysis_manifest.json'):
 m=json.loads((OUT/n).read_text())
 for p,h in m['input_hashes'].items():assert sha((ROOT/p).read_bytes())==h,p
 for x in m['outputs']:
  p=OUT/x['file'];assert sha(p.read_bytes())==x['sha256'] and p.stat().st_size==x['bytes'] and len(read(p))==x['rows']
R={x['source_id']:x for x in json.loads((OUT/'source_receipts.json').read_text())}
assert len(R)==9 and all(x['status']=='captured' and x['http_status']==200 for x in R.values())
R.update({x['source_id']:x for x in json.loads((ROOT/'data/collection_31/source_receipts.json').read_text()) if x['source_id'] in ('hive','exascale')})
S={r['evidence_id']:r for r in loc('source_spans.csv')};assert len(S)==25 and {r['source_id'] for r in S.values()}==set(R)
if args.cache_root:
 T={}
 for k,r in R.items():
  p=args.cache_root/('contract31_cache' if k in ('hive','exascale') else 'revenue32_cache')
  b=gzip.decompress((p/(k+'.html.gz')).read_bytes());t=(p/(k+'.txt')).read_bytes()
  assert len(b)==r['bytes'] and sha(b)==r['raw_sha256'] and sha(t)==r['text_sha256'];T[k]=t.decode()
 for r in S.values():
  s=T[r['source_id']];a,b=int(r['char_start']),int(r['char_end_exclusive'])
  assert 0<=a<b<=len(s) and sha(s[a:b].encode())==r['span_sha256'] and r['source_url']==R[r['source_id']]['url']
 # Independently check source-order facts rather than reusing extraction regex.
 for id,terms in {
  'ex_annual_kpi':['Available GPU-hours 7,154,000 10,114,880','Billable GPU-hours 6,610,880 9,205,008','532,238 Tflops 1,580,057 Tflops'],
  'ex_prospectus_kpi':['Available GPU-hours 7,154,000 10,114,880','Billable GPU-hours 6,610,880 9,205,008'],
  'ex_q1_kpi':['Available GPU-hours 3,264,560 10,114,880','Billable GPU-hours 2,540,400 9,205,008','1,834,656 Tflops 1,580,057 Tflops'],
  'ex_cp31_kpi':['Billable GPU-hours 2,540,400 9,205,008'],
  'ex_annual_revenue':['6,501,569','14,652,429','44,680','12,508'],
  'ex_prospectus_revenue':['6,501,569','14,652,429'],
  'ex_q1_revenue':['4,224,647','3,216,924','2,158','10,783'],
  'ex_hours_definition':['730 hours','on-demand GPU-hours'],
  'ex_theoretical_definition':['does not represent actual realized throughput'],
  'hive_b200_date':['February 13, 2026','$30 million','504','operational in May 2026'],
  'hive_b200_rate':['$2.90 per GPU-hour'],
  'hive_gb200_total':['$225 million','2,304 NVIDIA GB200 NVL72 GPUs'],
  'hive_gb300_update':['$350 million','2,016','first quarter of the 2027'],
  'axe_contract':['$260 million','2,304 NVIDIA B300 GPUs','storage'],
  'hive_revenue':['8,844 7,060 4,642 4,886 5,180']
 }.items():
  r=S[id];s=T[r['source_id']][int(r['char_start']):int(r['char_end_exclusive'])]
  assert all(t in s for t in terms),id
 print('PASS: 9 new + 2 inherited captured bodies, 25 source spans, selected source-order facts')
P={r['period_id']:r for r in loc('recognized_revenue_periods.csv')}
Y={r['period_id']:r for r in loc('capacity_revenue_yield.csv')}
expected={
 'fy25':(12,6501569,44680,7154000,6610880,532238),
 'fy26':(12,14652429,12508,10114880,9205008,1580057),
 'sep26q':(3,4224647,2158,3264560,2540400,1834656),
 'sep25q':(3,3216924,10783,None,None,None)}
assert set(P)==set(Y)==set(expected)
values={}
for id,(m,r,o,a,b,q) in expected.items():
 p=P[id];y=Y[id]
 for f,v in [('months',m),('reserved_revenue_usd',r),('ondemand_revenue_usd',o),('available_gpu_hours',a),('billable_gpu_hours',b),('customer_tflops',q)]:
  assert p[f]==(str(v) if v is not None else ''),(id,f,p[f],v)
 assert int(p['compute_revenue_usd'])==r+o and y['actual_invoice_rate_verified']=='False'
 assert set(p['evidence_ids'].split(';'))<=set(S)
 near(y['reserved_revenue_share_pct'],100*D(r)/D(r+o));near(y['reserved_revenue_per_month_usd'],D(r)/m)
 if b is None:
  for f in ('recognized_reserved_usd_per_billable_capacity_hour','recognized_reserved_usd_per_available_capacity_hour','contracted_share_pct','recognized_reserved_usd_per_rated_tflops_capacity_hour'):assert not y[f]
  continue
 u=D(b)/a;z=D(r)/b;v=D(r)/a;k=D(q)*730*m/b;w=D(r)/(D(q)*730*m)
 for f,v0 in [('contracted_share_pct',100*u),('recognized_reserved_usd_per_billable_capacity_hour',z),('recognized_reserved_usd_per_available_capacity_hour',v),('rated_tflops_per_avg_customer_gpu',k),('recognized_reserved_usd_per_rated_tflops_capacity_hour',w)]:near(y[f],v0)
 assert abs(D(p['deployed_gpu'])-D(a)/(730*m))<=D('.05') and abs(D(p['customer_gpu'])-D(b)/(730*m))<=D('.05')
 near(z*u,v);near(k*w,z)
 values[id]=(D(r)/m,D(a)/m,u,z,k,w)
ds=[(dt.date.fromisoformat(P[id]['period_start']),dt.date.fromisoformat(P[id]['period_end'])) for id in ('fy25','fy26','sep26q')]
assert all(x[1]+dt.timedelta(days=1)==z[0] for x,z in zip(ds,ds[1:]))
assert ds[1][0]<=dt.date.fromisoformat(P['sep25q']['period_start'])<=dt.date.fromisoformat(P['sep25q']['period_end'])<=ds[1][1]
G=loc('revenue_growth_accounting.csv');assert len(G)==2
for r in G:
 a,b=values[r['from_period']],values[r['to_period']]
 z=[100*float((v/u).ln()) for u,v in zip(a,b)]
 for f,v in zip(('monthly_revenue_log_pp','available_capacity_per_month_log_pp','contracted_share_log_pp','capacity_hour_yield_log_pp','rated_compute_per_contracted_gpu_log_pp','rated_compute_hour_yield_log_pp'),z):near(r[f],v)
 near(z[0],sum(z[1:4]));near(z[3],sum(z[4:]))
 for f,i in [('monthly_revenue_change_pct',0),('capacity_hour_yield_change_pct',3),('rated_compute_hour_yield_change_pct',5)]:near(r[f],100*(b[i]/a[i]-1))
C={r['record_id']:r for r in loc('contract_updates.csv')};Q={r['record_id']:r for r in loc('contract_reconciliation.csv')}
assert len(C)==len(Q)==4 and set(C)==set(Q)
for id,r in C.items():
 q=Q[id];N=D(r['gpu_count']);M=D(r['term_months']);V=D(r['contract_value_usd']);H=N*M*730
 near(q['nominal_capacity_hours_730'],H);near(q['gross_contract_value_per_capacity_hour'],V/H)
 assert set(r['evidence_ids'].split(';'))<=set(S) and q['actual_invoice_rate_verified']=='False'
 if r['prior_record_id']:
  assert r['prior_record_id']=='hive_b200' and q['count_as_additional_cp31_context']=='False'
  z=D(r['stated_rate_usd_gpu_hour']);near(q['stated_rate_times_nominal_hours_usd'],z*H);near(q['reported_total_minus_stated_implied_total_usd'],V-z*H);near(q['reported_total_relative_to_stated_implied_pct'],100*(V/(z*H)-1))
  assert q['status']=='unreconciled_aggregate_vs_stated_rate'
 else:
  assert q['count_as_additional_cp31_context']=='True' and not q['stated_unit_rate'] and not q['reported_total_minus_stated_implied_total_usd']
B=loc('revenue_without_hours.csv');assert len(B)==7 and all(not r['billable_gpu_hours'] and r['rate_status']=='missing_same_scope_hours' for r in B)
assert [int(r['reported_revenue_usd']) for r in B if r['company']=='HIVE']==[5180000,4886000,4642000,7060000,8844000]
assert all(int(x['actual_usage_hours_and_gpu_specific_payment'])==0 for x in loc('invoice_evidence_readiness.csv'))
print('PASS: 4 Exascale period rows/3 yields, 2 exact accounting comparisons, 1 enriched + 3 new contract contexts, 8 revenue rows with missing hours, no verified invoice rates')
