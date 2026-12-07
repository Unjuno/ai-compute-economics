"""Curated SEC-disclosed contract evidence; amounts/rates not invoices.
Manually reviewed factual fields linked to exact captured source spans.
Usage: python build_contract_ledger.py CACHE
"""
import csv,json,hashlib,gzip,sys,io,datetime as dt,math
from pathlib import Path
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1];CACHE=Path(sys.argv[1]);sha=lambda b:hashlib.sha256(b).hexdigest()
receipts={r['source_id']:r for r in json.loads((OUT/'source_receipts.json').read_text())}
texts={}
for k,r in receipts.items():
 assert r['status']=='captured'
 b=gzip.decompress((CACHE/(k+'.html.gz')).read_bytes());t=(CACHE/(k+'.txt')).read_bytes()
 assert sha(b)==r['raw_sha256'] and sha(t)==r['text_sha256'];texts[k]=t.decode()
spans=[]
def evidence(id,src,anchor,size,required):
 s=texts[src];a=s.find(anchor);assert a>=0,(id,anchor)
 t=s[a:a+size]
 for q in required:assert q in t,(id,q,t[:100])
 spans.append({'evidence_id':id,'source_id':src,'char_start':a,'char_end_exclusive':a+len(t),'span_sha256':sha(t.encode()),'source_url':receipts[src]['url']})
 return id
evidence('boost_units','boostrun','Notes to the Consolidated Financial Statements (Amounts in thousands',110,['Amounts in thousands'])
evidence('boost_b300','boostrun','On March 15, 2026, subsequent',1080,['1,280 GPUs','36-month','$116,052','$3.45 per GPU hour','30%'])
evidence('boost_h200','boostrun','On March 16, 2026, the Company entered',700,['256 GPUs','12-month','$3,700','$1.65 per GPU hour','100%'])
evidence('boost_managed','boostrun','On November 6, 2025, the Company entered',610,['1152 B300 GPUs','two-year','$63,577','$12,715','$2,649 million'])
evidence('wf_h200_16','whitefiber_2025q3','On November 6, 2024, we entered',550,['16 H200 GPUs','six-month','$160,000','November 7, 2024'])
evidence('wf_h200_64','whitefiber_2025q3','On November 14, 2024, we entered',800,['64 H200 GPUs','month-to-month','$1.2 million','December 2024'])
evidence('wf_dna','whitefiber_2025q3','On December 30, 2024, we entered',650,['576 H200 GPUs','25-month','$20.2 million'])
evidence('wf_dna_end','whitefiber_2025annual','terminated the MSA and all related purchase orders with DNA Fund',380,['$7.3 million','collected $2.1 million'])
evidence('wf_h200_32','whitefiber_2025q3','On January 6, 2025, we entered',680,['32 H200 GPUs','six-month','$300,000','early termination penalty'])
evidence('wf_h200_24','whitefiber_2025q3','In January 2025, we entered into a Master Services Agreement',800,['24 H200 GPUs','12-month','$450,000','ceased operations'])
evidence('wf_h200_40','whitefiber_2025q3','On January 30, 2025, we entered',640,['40 H200 GPUs','12 month','$750,000','reduce the number of H200 GPUs from 40 to 8'])
evidence('wf_h200_40_update','whitefiber_2026q2','On January 30, 2025, we entered',660,['$0.8 million','terminated in January 2026'])
evidence('wf_b200_464','whitefiber_2025q3','In January 2025, the Company entered into a new agreement',720,['464 GPUs','18 months','$15 million','August 20, 2025','B200 GPUs'])
evidence('wf_b300_128','whitefiber_2026q2','In July 2026, we entered into a service order',510,['128 B300 GPUs','36 months','$16.0 million'])
evidence('wf_b300_128_update','whitefiber_2026q3','In July 2026, we entered into a service order',480,['128 B300 GPUs','fourth quarter of 2026'])
evidence('wf_h100_servers','whitefiber_2026q2','In March 2026, we entered into another service order',520,['256 H100 GPU servers','24 months','$50.2 million'])
evidence('wf_h200_servers','whitefiber_2026q2','In February 2026, we entered into another service order',490,['10 H200 GPU servers','14 months','$1.3 million'])
evidence('wf_hyperbolic_value','whitefiber_2026q2','total contract value of approximately $17 million',190,['commenced in June 2026'])
evidence('wf_hyperbolic_count','whitefiber_2026q3','In May 2026, we entered into a two-year cloud services agreement',250,['512 H200 GPUs','commenced in May 2026'])
evidence('hive_rates','hive','As of April 30, 2026, approximately 360',850,['360','6 different contracts','6 to 12 months','$1.45/hour','$1.85/hour','$3.99','$2.90 per hour'])
evidence('ex_fluxion','exascale','On October 12, 2026, we entered into a Compute Service Agreement',550,['96 GPUs','36-month','$13.0 million','December 31, 2026'])
evidence('ex_sunon','exascale','On November 10, 2026, we entered into a Compute Service Agreement',800,['96 NVIDIA B300 GPUs','36-month','$319,434','actual utilization','January 31, 2027'])
evidence('soluna_hpe','soluna','initial pre-payment of $10.3 million',650,['$34 million','36-month','March 26, 2025','breach','H100 GPUs'])
evidence('chrono','chronoscale','6,144 GPUs. Our services are priced',250,['fixed, per-GPU per-hour','paid monthly','subject to change'])
evidence('cw','coreweave','Committed contracts generally have a fixed price',600,['dollar per contracted GPU per hour','reserved usage commitments'])
evidence('nidar','nidar_projection','5,832 H100s and 8,192 B200s',450,['$1.60','$3.3 per GPU hour','2,048 H200 GPUs','$2.2 per GPU per hour'])
# id, seller, gpu, agreement date (month precision preserved), date_basis,
# service start, count GPUs (blank when servers only), count servers, term months,
# USD value (whole USD), value basis, disclosed unit low/high, prepay fraction,
# class, service status as described, evidence ids, qualification
R=[
('br_b300','Boost Run','B300','2026-03-15','signed','2026-04-21',1280,160,36,116052000,'term_total',3.45,3.45,.30,'A_disclosed_single_contract_rate','scheduled_start_not_payment_verified','boost_b300;boost_units','Initial term only; exclude optional years; 30% prepay included not additional.'),
('br_h200','Boost Run','H200','2026-03-16','signed','2026-04-11',256,32,12,3700000,'term_total',1.65,1.65,1.,'A_disclosed_single_contract_rate','scheduled_start_not_payment_verified','boost_h200;boost_units','100% prepay required; entitlement not confirmation of collection.'),
('br_b300_managed','Boost Run','B300','2025-11-06','signed','2026-02',1152,'',24,63577000,'term_total','','',12715000/63577000,'B_implied_capacity_fee','delivery_acceptance_expected','boost_managed;boost_units','Managed services bundled; total stated in thousands; inconsistent monthly-fee text says 2649 million; do not reconstruct monthly cash flow.'),
('wf_h200_16','WhiteFiber','H200','2024-11-06','signed','2024-11-07',16,'',6,160000,'term_total','','','','B_implied_capacity_fee','concluded_2025-05','wf_h200_16','Approximate initial contract value; no billing/actual hours.'),
('wf_h200_64','WhiteFiber','H200','2024-11-14','signed','2024-11-15',64,'',1,1200000,'annualized_run_rate','','','','C_annualized_capacity_fee','concluded_2024-12','wf_h200_64','Month-to-month; annualized revenue not twelve-month commitment.'),
('wf_dna_576','WhiteFiber','H200','2024-12-30','signed','2025-02',576,'',25,20200000,'term_total','','','','B_implied_capacity_fee','terminated_2025-11','wf_dna;wf_dna_end','Original order only; later orders excluded to avoid overlapping numerator; termination/receivables.'),
('wf_h200_32','WhiteFiber','H200','2025-01-06','signed','2025-01-08',32,'',6,300000,'term_total','','','','B_implied_capacity_fee','early_termination_2025-04','wf_h200_32','Remaining value paid as termination penalty; not delivered GPU-hours.'),
('wf_h200_24','WhiteFiber','H200','2025-01','signed_month','2025-01-27',24,'',12,450000,'term_total','','','','B_implied_capacity_fee','ceased_2025-03','wf_h200_24','Two associated orders combined by filer; not actual payment.'),
('wf_h200_40','WhiteFiber','H200','2025-01-30','signed','2025-01-24',40,'',12,750000,'term_total','','','','B_implied_capacity_fee','amended_2025-10_terminated_2026-01','wf_h200_40;wf_h200_40_update','Use earlier more precise 750000; later 0.8m rounded disclosure; reported deployment before contract date retained.'),
('wf_b200_464','WhiteFiber','B200','2025-01','signed_month','2025-08-20',464,'',18,15000000,'annualized_run_rate','','','','C_annualized_capacity_fee','deployed_2025-08','wf_b200_464','Deployed B200 confirmed later; replaces earlier H100 expansion, not additive.'),
('wf_b300_128','WhiteFiber','B300','2026-07','signed_month','2026-Q4',128,'',36,16000000,'term_total','','','','B_implied_capacity_fee','targeted_start_2026q4','wf_b300_128;wf_b300_128_update','Revenue opportunity and target start; no completed delivery or payment proof.'),
('wf_hyperbolic','WhiteFiber','H200','2026-05','signed_month','2026-05_or_06',512,'',24,17000000,'term_total','','','','B_implied_capacity_fee','revenue_start_month_conflict','wf_hyperbolic_value;wf_hyperbolic_count','Join same named agreement across filings; Q2 says June, Q3 May; no exact service date.'),
('hive_h200_fixed','HIVE','H200','2026-04-30','portfolio_observed_asof','',360,'','', '', 'none',1.45,1.85,'','D_portfolio_rate_range','six_contracts_6_to_12_months','hive_rates','Approximate aggregate GPUs; six contracts not individually allocated; no contract-level dates or weighted mean.'),
('hive_h200_od','HIVE','H200','2026-04-30','portfolio_observed_asof','', '', '', '', '', 'none',3.99,3.99,'','E_reported_ondemand','reported_renting','hive_rates','Same provider/device/day comparison; no individual invoices or exact tiers.'),
('hive_b200','HIVE','B200','','after_2026-04-30_unspecified','', '', '',24,'','none',2.90,2.90,'','F_rate_missing_count_date','reported_signed','hive_rates','No specific GPU count or signing date; not date-joined.'),
('ex_fluxion','Exascale','B300','2026-10-12','signed','2026-12-31',96,12,36,13000000,'term_total','','','','B_implied_capacity_fee','future_start_after_cutoff','ex_fluxion','Future service as of study cutoff; signed contract not realized fee.'),
('ex_sunon','Sunon','B300','2026-11-10','signed','2027-01-31',96,12,36,319434,'monthly_full_utilization_fee','','','','G_utilization_contingent','future_start_after_cutoff','ex_sunon','Capacity fee at full utilization; prorated actual utilization; deposit applied to final months, not extra.'),
('wf_h100_servers','WhiteFiber','H100','2026-03','signed_month','2026-Q2','',256,24,50200000,'term_total','','','','X_missing_gpu_denominator','deployed_2026q2','wf_h100_servers','Source says 256 GPU servers, not 256 GPUs; GPU count per server unverified.'),
('wf_h200_servers','WhiteFiber','H200','2026-02','signed_month','2026-03','',10,14,1300000,'term_total','','','','X_missing_gpu_denominator','deployed_2026-03','wf_h200_servers','Source says 10 GPU servers; no GPU count verified.'),
('soluna_hpe','HPE','H100','2024-06','signed_month','', '', '',36,34000000,'term_total','','',10300000/34000000,'X_missing_gpu_denominator','terminated_for_cause_2025-03-26','soluna_hpe','Initial prepayment reported; total commitment includes broader services; no count.'),
('chronoscale','ChronoScale','H100','2026-03-01','renewal_effective','2026-03-01',6144,'',12,'','none','','','','X_missing_price','fixed_rate_billed_monthly','chrono','Renewal context per filing; rate undisclosed, do not infer from company revenue.'),
('nidar_h100','Nidar','H100','2025-04_to_09','award_period','',5832,'',36,'','none',1.60,1.60,'','H_government_projection_context','management_projection_exhibit','nidar','Government AI Mission; approximate quoted award rate, not commercial benchmark.'),
('nidar_b200','Nidar','B200','2025-04_to_09','award_period','',8192,'',36,'','none',3.30,3.30,'','H_government_projection_context','management_projection_exhibit','nidar','Government AI Mission; delivery forecast and terms not independently verified.'),
('nidar_h200','Nidar','H200','2025-04_to_09','award_period','',2048,'','','','none',2.20,2.20,'','I_private_projection_context','management_projection_exhibit','nidar','Reported private order in projection slide; precise date/term missing; not same evidence as filed agreement.'),
]
cols=['record_id','provider','gpu','agreement_date','date_basis','service_start','gpu_count','server_count','term_months','value_usd','value_basis','disclosed_rate_low_usd_gpu_hour','disclosed_rate_high_usd_gpu_hour','prepaid_fraction','evidence_class','service_status','evidence_ids','limits']
rows=[dict(zip(cols,r)) for r in R]
def write(n,rows):
 p=OUT/n
 with p.open('w',newline='') as f:w=csv.DictWriter(f,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
write('source_spans.csv',spans);write('contract_evidence.csv',rows)
print('records',len(rows),'spans',len(spans))
