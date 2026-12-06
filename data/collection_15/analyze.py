"""Exploratory event/non-event comparisons, no causal identification."""
import csv,gzip,json,statistics as s,datetime as dt,math,collections,hashlib
from pathlib import Path
p=Path(__file__).resolve().parent; root=p.parents[1]
def read(f):
 with (gzip.open(root/f,'rt') if f.endswith('.gz') else open(root/f)) as h:return list(csv.DictReader(h))
w=read('data/collection_14/weekly_price_event_panel.csv')
D=dt.date.fromisoformat
gpu=read('data/collection_03/gpu_getdeploying_weekly.csv.gz')
series={k:{D(x['week_ending']):float(x[k]) for x in w if x[k]} for k in ('token_index_75','gpu_h100_reconstructed_index','gpu_h100_observed_index')}
for slug in ('nvidia-h100','nvidia-a100','nvidia-h200','nvidia-b200','amd-mi300x'):
 a=[x for x in gpu if x['gpu_slug']==slug and x['billing_type']=='ON_DEMAND' and int(x['provider_count'])>=3 and float(x['provider_median_price'])>0]
 # exclude final potentially incomplete week; no filling
 series['getdeploying_'+slug]={D(x['date'])+dt.timedelta(days=6):float(x['provider_median_price']) for x in a if x['date']<'2026-11-30'}
 assert len(series['getdeploying_'+slug])==len([x for x in a if x['date']<'2026-11-30'])
out=[]
for name,v in series.items():
 for h in (0,1,2,4):
  groups=collections.defaultdict(list)
  for i,x in enumerate(w):
   if i==0 or i+h>=len(w):continue
   path=[D(y['week_ending']) for y in w[i-1:i+h+1]]
   if not all(d in v for d in path):continue
   # event week only; controls exclude both cohorts throughout window
   if int(x['open_event_records']) and not int(x['api_hosted_event_records']):group='open_only_start'
   elif all(not int(y['open_event_records']) and not int(y['api_hosted_event_records']) for y in w[i:i+h+1]):group='no_registered_event_window'
   else:continue
   groups[group].append(100*math.log(v[path[-1]]/v[path[0]]))
  a=groups['open_only_start'];b=groups['no_registered_event_window']
  out.append(dict(series=name,horizon=h,event_n=len(a),control_n=len(b),event_median_log_pct=s.median(a) if a else None,control_median_log_pct=s.median(b) if b else None,median_difference=s.median(a)-s.median(b) if a and b else None))
result={'scope':'descriptive; overlapping windows; controls may contain unregistered events; no p-values or causal claim','source_hashes':{f:hashlib.sha256((root/f).read_bytes()).hexdigest() for f in ('data/collection_14/weekly_price_event_panel.csv','data/collection_03/gpu_getdeploying_weekly.csv.gz')},'series_counts':{k:len(v) for k,v in series.items()},'results':out}
(p/'results.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
