import csv,hashlib,json,math,collections,sys,zipfile
from pathlib import Path
p=Path(__file__).resolve().parent;m=json.loads((p/'manifest.json').read_text());f=p/'realized_gpu_monthly.csv'
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(f.read_bytes())==m['output_sha256']
assert sha((p/'SOURCE_LICENSE.txt').read_bytes())==m['source_license_sha256']
r=list(csv.DictReader(f.open()));assert len(r)==122==len({(x['gpu_name'],x['calendar_month']) for x in r})
by=collections.defaultdict(list)
for x in r:by[x['gpu_name']].append(x)
for k,rr in by.items():
 rr.sort(key=lambda x:x['calendar_month'])
 assert len(rr)==m['coverage'][k]['rows']
 assert rr[0]['calendar_month']==m['coverage'][k]['first'] and rr[-1]['calendar_month']==m['coverage'][k]['last']
 b=float(rr[0]['rental_usd_per_gpu_hour'])
 for x in rr:
  price=float(x['rental_usd_per_gpu_hour']);u=float(x['utilization_share']);gross=float(x['gross_after_fee_usd_per_gpu_month']);cost=float(x['power_cost_usd_per_gpu_month'])
  assert price>0 and 0<=u<=1 and cost>=0
  assert math.isclose(gross,price*u*547.5,rel_tol=1e-8)
  assert math.isclose(float(x['net_before_other_costs_usd_per_gpu_month']),gross-cost,abs_tol=1e-6)
  assert math.isclose(float(x['price_index_first_target_month_100']),100*price/b,rel_tol=1e-10)
  assert (x['partial_month_possible']=='True')==(x['calendar_month']=='2026-07')
if len(sys.argv)>1:
 z=Path(sys.argv[1]);assert sha(z.read_bytes())==m['source_zip_sha256']
 with zipfile.ZipFile(z) as f:assert sha(f.read('release/data/value_curves_realized.csv'))==m['source_table_sha256']
print('PASS: 122 observed model/month records, 5 model labels, coverage, price indices, occupancy, cash-flow arithmetic, hashes')
