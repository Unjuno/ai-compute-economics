"""Contract-capacity fee evidence, not realized paid rates or a market index.
Python stdlib only. Comparison with frozen GetDeploying posted prices is
calendar-as-of context, not matched service/region/contract economics.
"""
import csv,gzip,io,json,hashlib,datetime as dt,math,calendar,collections
from pathlib import Path
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1]
D=dt.date.fromisoformat;DAY=dt.timedelta(days=1)
sha=lambda b:hashlib.sha256(b).hexdigest()
inputs={}
def read(n):
 p=ROOT/n;b=p.read_bytes();inputs[n]=sha(b)
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode('utf-8'))))
def write(n,rs):
 p=OUT/n
 with p.open('w',newline='') as f:w=csv.DictWriter(f,list(rs[0]),lineterminator='\n');w.writeheader();w.writerows(rs)
 b=p.read_bytes();return {'file':n,'rows':len(rs),'bytes':len(b),'sha256':sha(b)}
def f(x):return round(x,10) if isinstance(x,float) else x
def clean(r):return {k:f(v) for k,v in r.items()}
def addmonths(d,n):
 y,m=divmod(d.year*12+d.month-1+n,12);return dt.date(y,m+1,min(d.day,calendar.monthrange(y,m+1)[1]))
L=read('data/collection_31/contract_evidence.csv');assert len(L)==24
calc=[]
for r in L:
 k=r['evidence_class'][0];N=int(r['gpu_count']) if r['gpu_count'] else None
 M=int(r['term_months']) if r['term_months'] else None
 V=float(r['value_usd']) if r['value_usd'] else None
 lo=float(r['disclosed_rate_low_usd_gpu_hour']) if r['disclosed_rate_low_usd_gpu_hour'] else None
 hi=float(r['disclosed_rate_high_usd_gpu_hour']) if r['disclosed_rate_high_usd_gpu_hour'] else None
 basis=r['value_basis'];implied='';basis_months='';nominal_hours='';term_cash='';calrate='';recon='';method='not_identified'
 if N and M and V and basis in ('term_total','annualized_run_rate','monthly_full_utilization_fee'):
  basis_months=M if basis=='term_total' else 12 if basis=='annualized_run_rate' else 1
  nominal_hours=N*basis_months*730
  implied=V/nominal_hours
  term_cash=V if basis=='term_total' else ''
  method={'term_total':'nominal_total_per_reserved_capacity_hour','annualized_run_rate':'annualized_revenue_per_capacity_hour','monthly_full_utilization_fee':'full_utilization_monthly_cap_per_capacity_hour'}[basis]
  if basis=='term_total' and len(r['service_start'])==10:
   try:
    s=D(r['service_start']);e=addmonths(s,M);calrate=V/(N*(e-s).days*24)
   except ValueError:pass
 if k=='A':
  assert implied!='' and lo==hi
  recon=(V-N*M*730*lo)/(N*M*730*lo)*100
  assert abs(recon)<.02
  method='disclosed_unit_rate_with_total_crosscheck'
  mainlo=mainhi=lo
 elif k in ('B','C','G'):mainlo=mainhi=implied
 elif lo is not None:mainlo,mainhi=lo,hi;method='reported_context_rate'
 else:mainlo=mainhi=''
 calc.append(clean({'record_id':r['record_id'],'provider':r['provider'],'gpu':r['gpu'],'agreement_date':r['agreement_date'],'evidence_class':r['evidence_class'],'service_status':r['service_status'],'method':method,'value_basis_months':basis_months,'nominal_gpu_capacity_hours_730':nominal_hours,'implied_usd_per_capacity_hour_730':implied,'rate_low_usd_gpu_hour':mainlo,'rate_high_usd_gpu_hour':mainhi,'exact_calendar_term_rate_if_start_day_known':calrate,'contract_total_crosscheck_error_pct':recon,'actual_invoice_rate_verified':False,'included_in_contract_index':False}))
C={r['record_id']:r for r in calc}
# Strict prior observation. Earliest calendar signing day for month-precision.
# For a within-week average, all calendar days must precede that day.
P=read('data/collection_03/gpu_getdeploying_weekly.csv.gz')
cmp=[]
for r in L:
 k=r['evidence_class'][0];z=C[r['record_id']]
 if k not in ('A','B','C','D','E','G'):continue
 if not r['agreement_date']:continue
 s=r['agreement_date'];anchor=D(s if len(s)==10 else s+'-01')
 slug='nvidia-'+r['gpu'].lower()
 specs=[('ON_DEMAND','')]
 if r['term_months'] and k not in ('D','E'):specs.append(('RESERVATION',r['term_months']))
 for b,m in specs:
  candidates=[]
  for v in P:
   if (v['gpu_slug'],v['billing_type'],v['reservation_months'])!=(slug,b,m) or v['date']=='2026-07-27' or not v['date']<'2026-11-30':continue
   d=D(v['date']);support=d if d<D('2026-07-27') else d+6*DAY
   if support<anchor:candidates.append((support,d,v))
  base={'record_id':r['record_id'],'gpu':r['gpu'],'anchor_date':str(anchor),'anchor_basis':'earliest possible signing day' if len(s)==7 else r['date_basis'],'billing_type':b,'reservation_months':m,'source_date':'','source_support_end':'','age_days':'','provider_count':'','offer_price_usd_gpu_hour':'','contract_rate_low':z['rate_low_usd_gpu_hour'],'contract_rate_high':z['rate_high_usd_gpu_hour'],'contract_minus_offer_low_pct':'','contract_minus_offer_high_pct':'','status':'no_prior_observation'}
  if candidates:
   end,d,v=max(candidates,key=lambda z:z[0]);age=(anchor-end).days
   base.update(source_date=str(d),source_support_end=str(end),age_days=age,provider_count=int(v['provider_count']),offer_price_usd_gpu_hour=float(v['provider_median_price']))
   status='stale_over_14_days' if age>14 else 'thin_fewer_than_3_providers' if int(v['provider_count'])<3 else 'context_only'
   base['status']=status
   if status=='context_only':
    p=base['offer_price_usd_gpu_hour'];assert p>0
    for x in ('low','high'):base['contract_minus_offer_'+x+'_pct']=100*(float(base['contract_rate_'+x])/p-1)
  cmp.append(clean(base))
# Internal HIVE comparison is a direct same-provider same-device date context,
# not 6 independent point observations or known weighted mean.
h=C['hive_h200_fixed'];q=C['hive_h200_od']['rate_low_usd_gpu_hour']
hive={'asof':'2026-04-30','provider':'HIVE','gpu':'H200','reported_fixed_contract_count':6,'approx_contracted_gpu_count':360,'fixed_term_min_months':6,'fixed_term_max_months':12,'fixed_low':h['rate_low_usd_gpu_hour'],'fixed_high':h['rate_high_usd_gpu_hour'],'ondemand':q,'discount_min_pct':100*(1-h['rate_high_usd_gpu_hour']/q),'discount_max_pct':100*(1-h['rate_low_usd_gpu_hour']/q),'limits':'Same provider/date/device, not matched utilization/service tier; not invoice records or observed individual contract rates.'}
out=[write('normalized_contract_rates.csv',calc),write('posted_context_comparisons.csv',cmp)]
m={'scope':'Purposive SEC primary disclosure sample; contract rates vs capacity-hour implied fees, not realized payments','records':len(L),'evidence_classes':dict(collections.Counter(r['evidence_class'] for r in L)),'direct_single_contract_rates':sum(r['evidence_class'].startswith('A_') for r in L),'comparison_status_counts':dict(collections.Counter(r['status'] for r in cmp)),'hive_same_provider_context':hive,'input_hashes':inputs,'outputs':out,'limits':'No probability sample, provider-adjusted trend, GPU-only allocation, invoice price or delivery-weighted volume. 730h/month convention; contract value includes service bundles, commitments, termination, prepayment and future service. Annualized revenue is not term cash. Exact calendar normalization only where day-level start. Posted quotes are different markets and scopes; compare prior support only, <=14 calendar days, >=3 provider labels, no matching on region/guarantee/prepayment. Month date anchored to earliest day, no inferred signing date. Not market discount estimates or causal effect.'}
(OUT/'analysis_manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print('counts',m['evidence_classes'],m['comparison_status_counts'])
for r in calc:print(r['record_id'],r['rate_low_usd_gpu_hour'],r['rate_high_usd_gpu_hour'],r['contract_total_crosscheck_error_pct'])
for r in cmp:
 if r['status']=='context_only':print('prior context',r['record_id'],r['billing_type'],r['reservation_months'],r['source_date'],r['offer_price_usd_gpu_hour'],r['contract_minus_offer_low_pct'])
print('HIVE',hive)
