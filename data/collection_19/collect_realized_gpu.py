"""Collect and validate Huang (2026) realized rental aggregates (CC BY 4.0).
Only author-derived observed model/month data; no third-party OCPI or fitted data.
Python 3.11+ stdlib. Use: python3 data/collection_19/collect_realized_gpu.py CACHE_DIR
"""
import csv,io,json,hashlib,zipfile,urllib.request,math,collections,sys
from pathlib import Path
OUT=Path(__file__).resolve().parent;CACHE=Path(sys.argv[1]).resolve();CACHE.mkdir(parents=True,exist_ok=True)
URL='https://zenodo.org/api/records/22053861/files/gpu-rental-value-curves-v1.6.1.zip/content'
ZIP='gpu-rental-value-curves-v1.6.1.zip'
EXPECTED='c69b3bce8b85a5739cc3b2b1126f3b446e4a75a7e33aa7d88c4d9bf6d4d7aa3c'
def sha(b):return hashlib.sha256(b).hexdigest()
f=CACHE/ZIP
if not f.exists():
 with urllib.request.urlopen(urllib.request.Request(URL,headers={'User-Agent':'AIComputeEconomicsResearch/0.1'}),timeout=30) as resp:b=resp.read(10_000_001)
 f.write_bytes(b)
b=f.read_bytes();assert sha(b)==EXPECTED and hashlib.md5(b).hexdigest()=='30dc239dd5d6ea393ba885879600462f'
with zipfile.ZipFile(io.BytesIO(b)) as z:
 raw=z.read('release/data/value_curves_realized.csv');lic=z.read('release/LICENSE')
assert b'Creative Commons Attribution 4.0 International' in lic and b'THIRD-PARTY DATA EXCEPTION' in lic
rs=list(csv.DictReader(io.StringIO(raw.decode())))
assert len(rs)==185
assert len({(r['gpu_name'],r['calendar_month']) for r in rs})==len(rs)
target=[r for r in rs if '2024-06'<=r['calendar_month']<='2026-07']
# Recalculate observed gross less power; verify reported occupancy bounds.
for r in rs:
 price=float(r['rental_usd_per_gpu_hour']);occ=float(r['utilization'])
 gross=float(r['gross_usd_per_gpu_month']);power=float(r['power_cost_usd_per_gpu_month']);net=float(r['net_usd_per_gpu_month'])
 assert price>0 and 0<=occ<=1 and power>=0
 assert math.isclose(gross,.75*price*occ*730,rel_tol=1e-8,abs_tol=1e-6),(r,gross,.75*price*occ*730)
 assert math.isclose(net,gross-power,rel_tol=1e-8,abs_tol=1e-6)
# Store observed quantities, not fitted cash-flow paths. July 2026 may be partial
# (underlying source ends July 28). Keep with explicit partial-month flag.
by=collections.defaultdict(list)
for r in target:by[r['gpu_name']].append(r)
rows=[]
for name,rr in sorted(by.items()):
 rr.sort(key=lambda x:x['calendar_month']);base=float(rr[0]['rental_usd_per_gpu_hour'])
 for r in rr:
  rows.append({'gpu_name':name,'calendar_month':r['calendar_month'],'rental_usd_per_gpu_hour':r['rental_usd_per_gpu_hour'],'utilization_share':r['utilization'],'gross_after_fee_usd_per_gpu_month':r['gross_usd_per_gpu_month'],'power_cost_usd_per_gpu_month':r['power_cost_usd_per_gpu_month'],'net_before_other_costs_usd_per_gpu_month':r['net_usd_per_gpu_month'],'price_index_first_target_month_100':100*float(r['rental_usd_per_gpu_hour'])/base,'partial_month_possible':r['calendar_month']=='2026-07'})
s=io.StringIO(newline='');w=csv.DictWriter(s,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows);p=OUT/'realized_gpu_monthly.csv';p.write_bytes(s.getvalue().encode())
(OUT/'SOURCE_LICENSE.txt').write_bytes(lic)
m={'source':'Huang, J. (2026). GPU Rental Value Curves: replication data for Underwriting GPU Depreciation. v1.6.1. DOI 10.5281/zenodo.22053861. CC BY 4.0.','source_url':URL,'source_zip_sha256':EXPECTED,'source_zip_md5':'30dc239dd5d6ea393ba885879600462f','source_table_sha256':sha(raw),'source_license_sha256':sha(lic),'source_rows':len(rs),'target_rows':len(rows),'coverage':{k:{'rows':len(v),'first':v[0]['calendar_month'],'last':v[-1]['calendar_month']} for k,v in by.items()},'output_sha256':sha(p.read_bytes()),'exclusions':'Only value_curves_realized.csv author-derived observed aggregates; no raw machine data, fitted paths, or third-party OCPI. July 2026 underlying data ends July 28; flag partial month. One marketplace; not hyperscaler contracts. Source model labels not pooled.'}
(OUT/'manifest.json').write_text(json.dumps(m,indent=2)+'\n');print(json.dumps(m,indent=2))
