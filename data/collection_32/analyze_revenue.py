"""Revenue per standardized capacity hour, not realized GPU-hour transaction price.
Use only same-scope reserved-service revenue and issuer's defined capacity denominator.
No market index, cash payment, physical utilization, or performance-adjusted causal claim.
"""
from pathlib import Path
import csv,json,hashlib,math,collections
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1]
sha=lambda b:hashlib.sha256(b).hexdigest()
inputs={}
def read(n):
 p=ROOT/n;inputs[n]=sha(p.read_bytes());return list(csv.DictReader(p.open()))
def write(n,r):
 p=OUT/n
 with p.open('w',newline='') as f:w=csv.DictWriter(f,list(r[0]),lineterminator='\n');w.writeheader();w.writerows(r)
 return {'file':n,'rows':len(r),'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())}
def clean(r):return {k:round(v,12) if isinstance(v,float) else v for k,v in r.items()}
P=read('data/collection_32/recognized_revenue_periods.csv')
assert len(P)==4
rows=[];results={}
for r in P:
 m=int(r['months']);R=int(r['reserved_revenue_usd']);O=int(r['ondemand_revenue_usd']);T=int(r['compute_revenue_usd'])
 assert R+O==T and R>0
 row={'period_id':r['period_id'],'period_start':r['period_start'],'period_end':r['period_end'],'months':m,'reserved_revenue_usd':R,'ondemand_revenue_usd':O,'reserved_revenue_share_pct':100*R/T,'reserved_revenue_per_month_usd':R/m,'available_gpu_hours':'','billable_gpu_hours':'','contracted_share_pct':'','recognized_reserved_usd_per_billable_capacity_hour':'','recognized_reserved_usd_per_available_capacity_hour':'','rated_tflops_per_avg_customer_gpu':'','recognized_reserved_usd_per_rated_tflops_capacity_hour':'','status':'missing_same_scope_capacity_hours','actual_invoice_rate_verified':False}
 if r['billable_gpu_hours']:
  A=int(r['available_gpu_hours']);B=int(r['billable_gpu_hours']);Q=int(r['customer_tflops'])
  assert 0<B<=A and Q>0
  # rounded average GPU count (one decimal) must reproduce nominal hours within rounding
  for field,value in [('deployed_gpu',A),('customer_gpu',B)]:
   assert abs(float(r[field])-value/(730*m))<=.0500001
  u=B/A;assert abs(100*u-float(r['reported_utilization_pct']))<=.0500001
  y=R/B;v=R/A;assert math.isclose(v,y*u)
  q=Q/(B/(730*m));z=R/(Q*730*m);assert math.isclose(y,q*z)
  row.update(available_gpu_hours=A,billable_gpu_hours=B,contracted_share_pct=100*u,recognized_reserved_usd_per_billable_capacity_hour=y,recognized_reserved_usd_per_available_capacity_hour=v,rated_tflops_per_avg_customer_gpu=q,recognized_reserved_usd_per_rated_tflops_capacity_hour=z,status='same_issuer_period_capacity_yield')
  results[r['period_id']]=(m,R,A,B,Q,y,u,q,z)
 rows.append(clean(row))
assert len(results)==3
changes=[]
for before,after in [('fy25','fy26'),('fy26','sep26q')]:
 m,R,A,B,Q,y,u,q,z=results[before];n,S,C,D,U,yy,uu,qq,zz=results[after]
 # monthly recognized reserved revenue = available capacity/month * contracted fraction * yield
 # yield = rated compute capacity per average contracted GPU * revenue per rated compute capacity hour.
 lg=lambda a,b:100*math.log(b/a)
 vals={'monthly_revenue_log_pp':lg(R/m,S/n),'available_capacity_per_month_log_pp':lg(A/m,C/n),'contracted_share_log_pp':lg(u,uu),'capacity_hour_yield_log_pp':lg(y,yy),'rated_compute_per_contracted_gpu_log_pp':lg(q,qq),'rated_compute_hour_yield_log_pp':lg(z,zz)}
 err=vals['monthly_revenue_log_pp']-sum(vals[k] for k in ('available_capacity_per_month_log_pp','contracted_share_log_pp','capacity_hour_yield_log_pp'))
 err2=vals['capacity_hour_yield_log_pp']-vals['rated_compute_per_contracted_gpu_log_pp']-vals['rated_compute_hour_yield_log_pp']
 assert max(abs(err),abs(err2))<1e-10
 changes.append(clean({'from_period':before,'to_period':after,**vals,'monthly_revenue_change_pct':100*((S/n)/(R/m)-1),'capacity_hour_yield_change_pct':100*(yy/y-1),'rated_compute_hour_yield_change_pct':100*(zz/z-1),'accounting_residual_log_pp':err,'rated_mix_identity_residual_log_pp':err2,'scope':'monthly averages; no causal allocation; issuer-rated compute precision not harmonized'}))
# Cross-filing contract context. HIVE B200 group is CP31 enrichment, not an extra contract.
contracts=read('data/collection_32/contract_updates.csv')
old=read('data/collection_31/contract_evidence.csv');old_by={r['record_id']:r for r in old}
assert len(old)==24 and len(contracts)==4
rates=[]
for r in contracts:
 N=int(r['gpu_count']);M=int(r['term_months']);V=int(r['contract_value_usd']);H=N*M*730
 if r['prior_record_id']:assert r['prior_record_id'] in old_by and old_by[r['prior_record_id']]['gpu']==r['gpu']
 p=V/H
 q=float(r['stated_rate_usd_gpu_hour']) if r['stated_rate_usd_gpu_hour'] else None
 rates.append(clean({'record_id':r['record_id'],'prior_record_id':r['prior_record_id'],'provider':r['provider'],'gpu':r['gpu'],'service_status':r['service_status'],'nominal_capacity_hours_730':H,'gross_contract_value_per_capacity_hour':p,'stated_unit_rate':q if q is not None else '', 'stated_rate_times_nominal_hours_usd':q*H if q is not None else '', 'reported_total_minus_stated_implied_total_usd':V-q*H if q is not None else '', 'reported_total_relative_to_stated_implied_pct':100*(V/(q*H)-1) if q is not None else '', 'status':'unreconciled_aggregate_vs_stated_rate' if q is not None else 'bundled_capacity_fee_context','actual_invoice_rate_verified':False,'count_as_additional_cp31_context':not bool(r['prior_record_id'])}))
assert len(rates)==4
B=read('data/collection_32/revenue_without_hours.csv')
assert len(B)==7 and all(not x['billable_gpu_hours'] for x in B)
# Explicit denominator refusal and inclusion counts; not an unweighted "market average".
readiness=[
 {'population':'Exascale reported periods','rows':4,'same_scope_revenue_and_standardized_capacity_hours':3,'actual_usage_hours_and_gpu_specific_payment':0,'rate_status':'three nonoverlap capacity yields; Sep25 quarter revenue only'},
 {'population':'HIVE and Axe revenue contexts','rows':7,'same_scope_revenue_and_standardized_capacity_hours':0,'actual_usage_hours_and_gpu_specific_payment':0,'rate_status':'missing denominator; do not divide by current fleet or one contract'},
 {'population':'CP31 contract evidence','rows':24,'same_scope_revenue_and_standardized_capacity_hours':0,'actual_usage_hours_and_gpu_specific_payment':0,'rate_status':'contract and fee context, not recognized revenue/actual consumption'},
 {'population':'CP32 new contract contexts (excluding one enriched CP31 row)','rows':3,'same_scope_revenue_and_standardized_capacity_hours':0,'actual_usage_hours_and_gpu_specific_payment':0,'rate_status':'bundled contracted fee context; no invoices'}
]
out=[write('capacity_revenue_yield.csv',rows),write('revenue_growth_accounting.csv',changes),write('contract_reconciliation.csv',rates),write('invoice_evidence_readiness.csv',readiness)]
m={'scope':'single-issuer same-period capacity revenue yield and additional contract context; actual paid GPU price not identified','period_rows':4,'same_scope_yield_rows':3,'revenue_without_matching_hours_rows':8,'independent_issuers_with_yield':1,'additional_contract_contexts':3,'enriched_prior_contract_contexts':1,'actual_invoice_verified_rows':0,'input_hashes':inputs,'outputs':out,'limits':'Exascale standardized contract hours are not metered use or actual invoiced hours; reserved services include managed infrastructure and mixed models. Monthly-average comparisons across annual/quarter periods not quarterly rate series. Rated Tflops are issuer theoretical values, precision/workload not harmonized; normalization is diagnostic, not task-quality adjustment or actual FLOPs. Recognized revenues not cash receipts. HIVE aggregate total versus unit-rate mismatch retained, not resolved by choosing one. New HIVE/Axe contracts not actual delivery/payment, GB vs B kept separate. CP31 sample unchanged.'}
(OUT/'analysis_manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print(json.dumps(m,indent=2))
for r in rows:print(r)
for r in changes:print(r)
for r in rates:print(r)
