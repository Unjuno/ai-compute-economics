"""Extract primary disclosure facts and exact span receipts from captured files.
Annual and quarterly rows are kept at their stated grain, no inferred hours.
Usage: python build_revenue_evidence.py CACHE_ROOT
"""
import csv,json,gzip,hashlib,re,sys,collections
from pathlib import Path
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1];CACHE=Path(sys.argv[1])
sha=lambda b:hashlib.sha256(b).hexdigest()
receipts={}
for folder,source in [('revenue32_cache',OUT/'source_receipts.json'),('contract31_cache',ROOT/'data/collection_31/source_receipts.json')]:
 for r in json.loads(source.read_text()):
  if folder=='contract31_cache' and r['source_id'] not in ('hive','exascale'):continue
  assert r['status']=='captured'
  k=r['source_id'];p=CACHE/folder
  b=gzip.decompress((p/(k+'.html.gz')).read_bytes());t=(p/(k+'.txt')).read_bytes()
  assert sha(b)==r['raw_sha256'] and sha(t)==r['text_sha256']
  receipts[k]=(r,folder,t.decode())
assert len(receipts)==11
spans=[]
def span(id,src,anchor,length,required=()):
 r,folder,t=receipts[src];i=t.index(anchor);s=t[i:i+length]
 for q in required:assert q in s,(id,q)
 spans.append({'evidence_id':id,'source_id':src,'cache_folder':folder,'char_start':i,'char_end_exclusive':i+len(s),'span_sha256':sha(s.encode()),'source_url':r['url']})
 return s
def number(s):return float(s.replace(',','')) if '.' in s else int(s.replace(',',''))
# The source prints annual columns FY2025, FY2026 and quarterly columns
# September 2026, FY2026. Match both complete tables independently.
labels=[
 ('supplier_gpu','Average contracted GPU supply',' GPUs'),
 ('supplier_tflops','Average theoretical GPU compute power related to contracted GPU supply',' Tflops'),
 ('deployed_gpu','Average deployed GPU capacity',' GPUs'),
 ('deployed_tflops','Average theoretical GPU compute power related to deployed GPU capacity',' Tflops'),
 ('customer_gpu','Average customer-contracted GPU capacity',' GPUs'),
 ('customer_tflops','Average theoretical GPU compute power related to customer-contracted GPU capacity',' Tflops'),
 ('available_gpu_hours','Available GPU-hours',''),
 ('billable_gpu_hours','Billable GPU-hours',''),
 ('reported_utilization_pct','Utilization of deployed GPU capacity',' %'),
 ('remaining_contract_months','Weighted-average remaining customer contract term, as of period end',' months')
]
def kpi(id,src,anchor):
 s=span(id,src,anchor,1050)
 a,b={},{}
 for field,lab,suff in labels:
  pat=re.escape(lab)+r' ([\d,.]+)'+re.escape(suff)+r' ([\d,.]+)'+re.escape(suff)
  m=re.search(pat,s);assert m,(src,lab,s[:100])
  a[field]=number(m[1]);b[field]=number(m[2])
 return a,b
y25,y26=kpi('ex_annual_kpi','ex_annual','Average contracted GPU supply 935.3 GPUs')
p25,p26=kpi('ex_prospectus_kpi','ex_prospectus','Average contracted GPU supply 935.3 GPUs')
q26,qfy=kpi('ex_q1_kpi','ex_q1','Average contracted GPU supply 1,554.7 GPUs')
qdup,fydup=kpi('ex_cp31_kpi','exascale','Average contracted GPU supply 1,554.7 GPUs')
assert (y25,y26)==(p25,p26) and y26==qfy==fydup and q26==qdup
def rev(id,src,anchor):
 s=span(id,src,anchor,220)
 a,b={},{}
 for field,lab in [('reserved_revenue_usd','Reserved capacity arrangements'),('ondemand_revenue_usd','On-demand arrangements'),('compute_revenue_usd','Total')]:
  m=re.search(re.escape(lab)+r' (?:\$ )?([\d,]+) (?:\$ )?([\d,]+)',s);assert m,(src,lab)
  a[field]=number(m[1]);b[field]=number(m[2])
 for v in (a,b):assert v['reserved_revenue_usd']+v['ondemand_revenue_usd']==v['compute_revenue_usd']
 return a,b
r25,r26=rev('ex_annual_revenue','ex_annual','Reserved capacity arrangements $ 6,501,569')
r25b,r26b=rev('ex_prospectus_revenue','ex_prospectus','Reserved capacity arrangements $ 6,501,569')
rq26,rq25=rev('ex_q1_revenue','ex_q1','Reserved capacity arrangements $ 4,224,647')
rq26b,rq25b=rev('ex_cp31_revenue','exascale','Reserved capacity arrangements $ 4,224,647')
assert (r25,r26)==(r25b,r26b) and (rq26,rq25)==(rq26b,rq25b)
span('ex_hours_definition','ex_annual','Billable GPU-hours. The aggregate standardized',700,('730 hours','on-demand GPU-hours'))
span('ex_theoretical_definition','ex_annual','Average theoretical GPU compute power related to customer-contracted GPU capacity.',830,('does not represent actual realized throughput',))
span('ex_revenue_policy','ex_annual','Payment terms generally range from 0-6 months',550,('prepayments','time-elapsed output method'))
# Full FY26 overlaps QSep25. That quarter has no stated hour denominator.
periods=[]
for id,start,end,m,kpi0,rev0,ev,note in [
 ('fy25','2024-07-01','2025-06-30',12,y25,r25,'ex_annual_kpi;ex_annual_revenue;ex_prospectus_kpi;ex_prospectus_revenue','nonoverlap_primary'),
 ('fy26','2025-07-01','2026-06-30',12,y26,r26,'ex_annual_kpi;ex_annual_revenue;ex_prospectus_kpi;ex_prospectus_revenue;ex_q1_kpi;ex_cp31_kpi','nonoverlap_primary'),
 ('sep26q','2026-07-01','2026-09-30',3,q26,rq26,'ex_q1_kpi;ex_q1_revenue;ex_cp31_kpi;ex_cp31_revenue','nonoverlap_primary'),
 ('sep25q','2025-07-01','2025-09-30',3,{},rq25,'ex_q1_revenue;ex_cp31_revenue','overlaps_fy26_missing_hours')]:
 row={'period_id':id,'company':'Exascale','period_start':start,'period_end':end,'months':m,**{k:kpi0.get(k,'') for k,_,_ in labels},**rev0,'evidence_ids':ev,'scope':note}
 periods.append(row)
# Additional rate evidence: preserve CP31 original row, not a new independent sale.
span('hive_b200_date','hive_q2','On February 13, 2026, BUZZ signed',820,('$30 million','two-year','504','operational in May 2026'))
span('hive_b200_rate','hive_release','Bell B200 Cluster Operational:',430,('504 NVIDIA B200','$2.90 per GPU-hour','May 2026'))
span('hive_b200_cp31_total','hive','with the most recent contracted cluster of 504',260,('$30 million',))
span('hive_gb200_date','hive_q2','On June 18, 2026, the Company announced that BUZZ entered',750,('Cohere Inc.','Merritt'))
span('hive_gb200_total','hive_q2_release','An approximately $225 million',260,('2,304 NVIDIA GB200 NVL72 GPUs',))
span('hive_gb300_initial','hive_august','On August 17, 2026, the Company announced',1050,('2,016','fourth quarter','350 million'))
span('hive_gb300_update','hive_q2','On August 17, 2026, the Company announced that BUZZ entered',1000,('2,016','first quarter of the 2027','350 million','10%'))
span('hive_revenue','hive_q2','CONSOLIDATED RESULTS OF OPERATIONS ON A QUARTERLY BASIS',380,('in thousands','High performance computing hosting 8,844 7,060 4,642 4,886 5,180'))
span('hive_arr','hive_q2_release','HIVE reports approximately $40 million of currently live',520,('$185 million','not equivalent to current recognized revenue'))
span('axe_contract','axe_q2','On April 22, 2026, we announced',920,('$260 million','2,304 NVIDIA B300 GPUs','36 months','storage'))
span('axe_revenue','axe_q3','We recognized revenue of $10.5 million',600,('$7.2 million','fixed term contracts'))
span('axe_scope','axe_q3','overage charges based on GPU-hours',800,('variable consideration was immaterial','storage services'))
span('axe_georgia','axe_q3','On September 30, 2026, the Company acquired the Cluster',400,('$124.4 million','not yet placed in service'))
span('axe_distinct_contracts','axe_q3','enterprise engagement of approximately $260 million',310,('$364.6 million','Georgia'))
contracts=[
 {'record_id':'hive_b200_cp31_completion','prior_record_id':'hive_b200','provider':'HIVE','gpu':'B200','date':'2026-02-13','date_basis':'signed_group','gpu_count':504,'term_months':24,'contract_value_usd':30000000,'stated_rate_usd_gpu_hour':2.90,'service_status':'reported_live_2026-05','evidence_ids':'hive_b200_date;hive_b200_rate;hive_b200_cp31_total','limits':'same CP31 context enriched, not additional independent contract; stated rates and approximate aggregate TCV inconsistent under homogeneous 730h/month assumption; no individual allocation'},
 {'record_id':'hive_gb200','prior_record_id':'','provider':'HIVE','gpu':'GB200 NVL72','date':'2026-06-18','date_basis':'announcement_by_date','gpu_count':2304,'term_months':36,'contract_value_usd':225000000,'stated_rate_usd_gpu_hour':'','service_status':'contracted_future_capacity_in_november_release','evidence_ids':'hive_gb200_date;hive_gb200_total;hive_arr','limits':'bundle and projected revenue; not delivered; do not substitute B200'},
 {'record_id':'hive_gb300','prior_record_id':'','provider':'HIVE','gpu':'GB300 NVL72','date':'2026-08-17','date_basis':'announcement_by_date','gpu_count':2016,'term_months':60,'contract_value_usd':350000000,'stated_rate_usd_gpu_hour':'','service_status':'start_expectation_revised_2026q4_to_2027q1','evidence_ids':'hive_gb300_initial;hive_gb300_update;hive_arr','limits':'future deployment, 10% deposit agreed not confirmed paid; do not substitute B300'},
 {'record_id':'axe_april_b300','prior_record_id':'','provider':'Axe Compute','gpu':'B300','date':'2026-04-22','date_basis':'announcement_by_date','gpu_count':2304,'term_months':36,'contract_value_usd':260000000,'stated_rate_usd_gpu_hour':'','service_status':'initial_target_2026q3_not_independently_confirmed','evidence_ids':'axe_contract;axe_distinct_contracts;axe_scope','limits':'GPU and high-speed storage bundle; separate Georgia cluster engagement, no allocated actual hours or paid rate'}
]
# Quarterly recognized revenue only: actual numerator, absent corresponding GPU hours.
blocked=[]
for end,v in [('2025-09-30',5180000),('2025-12-31',4886000),('2026-03-31',4642000),('2026-06-30',7060000),('2026-09-30',8844000)]:
 # Source table values in thousand USD.
 blocked.append({'company':'HIVE','period_end':end,'period_months':3,'reported_revenue_usd':v,'revenue_scope':'HPC hosting all modes','billable_gpu_hours':'','rate_status':'missing_same_scope_hours','evidence_ids':'hive_revenue'})
for end,m,v in [('2026-09-30',3,7200000),('2026-09-30',9,10500000)]:
 blocked.append({'company':'Axe Compute','period_end':end,'period_months':m,'reported_revenue_usd':v,'revenue_scope':'approx fixed-term compute service revenue','billable_gpu_hours':'','rate_status':'missing_same_scope_hours','evidence_ids':'axe_revenue;axe_scope'})
def write(n,rows):
 p=OUT/n
 with p.open('w',newline='') as f:w=csv.DictWriter(f,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
 return {'file':n,'rows':len(rows),'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())}
outputs=[write('source_spans.csv',spans),write('recognized_revenue_periods.csv',periods),write('contract_updates.csv',contracts),write('revenue_without_hours.csv',blocked)]
manifest={'new_filing_pages':9,'reused_cp31_filing_pages':2,'source_spans':len(spans),'input_hashes':{'data/collection_32/source_receipts.json':sha((OUT/'source_receipts.json').read_bytes()),'data/collection_31/source_receipts.json':sha((ROOT/'data/collection_31/source_receipts.json').read_bytes())},'outputs':outputs,'limits':'Manual source selection and case mapping; duplicate issuer documents are not independent confirmations. Exascale metrics are standardized contracted capacity, not measured execution time. No individual invoices or paid GPU prices.'}
(OUT/'evidence_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print('evidence',len(spans),len(periods),len(contracts),len(blocked))
