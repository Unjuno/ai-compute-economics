"""Bounded public aggregate strata (H100 SXM and A100 SXM4 only).
Read-only, 60-day chunks, sequential 1.5s spacing, split sample cap.
Usage: python collect_h100_a100_strata.py CACHE START_DAY END_DAY
No individual host data, no authentication, no raw data redistribution here.
"""
from pathlib import Path
import urllib.request,urllib.parse,urllib.error,datetime as dt,hashlib,json,gzip,sys,time
CACHE=Path(sys.argv[1]);CACHE.mkdir(exist_ok=True,parents=True)
D=dt.date.fromisoformat;DAY=dt.timedelta(days=1);UTC=dt.timezone.utc
BASE='https://500.farm/vastai/grafana.v2/api/datasources/proxy/uid/EdgV2xcnz/api/v1/query_range'
METRICS={'count':'vastai_v2_gpu_count','p50':'vastai_v2_ondemand_price_median_dollars'}
# Preserve source strata, including source instance/job for duplication audit.
def query(k):return 'avg_over_time('+METRICS[k]+'{gpu_name=~"H100 SXM|A100 SXM4",verified="yes",rented=~"yes|no",datacenter=~"yes|no",gpu_count_range=~"1-3|4-7|8[+]"}[1d])'
sha=lambda b:hashlib.sha256(b).hexdigest()
def utc(d):return int(dt.datetime.combine(d,dt.time(),tzinfo=UTC).timestamp())
def run(k,a,b):
 name=f'{k}_{a}_{b}';p=CACHE/(name+'.receipt.json');f=CACHE/(name+'.json.gz')
 if p.exists():
  r=json.loads(p.read_text())
  if r['status']=='success':assert sha(gzip.decompress(f.read_bytes()))==r['sha256'];return
  if r['status']=='split_422':
   m=a+DAY*((b-a).days//2);run(k,a,m);run(k,m+DAY,b)
  return
 q=query(k);u=BASE+'?'+urllib.parse.urlencode({'query':q,'start':utc(a+DAY),'end':utc(b+DAY),'step':86400})
 r={'kind':k,'first_day':str(a),'last_day':str(b),'query':q,'url':u,'retrieved_utc':dt.datetime.now(UTC).isoformat(),'http_status':None,'status':'failed','sha256':'','bytes':0,'series':0,'points':0,'error':''}
 try:
  time.sleep(1.5)
  with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'AIComputeEconomicsResearch/0.1','Accept':'application/json'}),timeout=30) as z:
   r['http_status']=z.status;bb=z.read(6_000_001)
  assert len(bb)<=6_000_000
  f.write_bytes(gzip.compress(bb,mtime=0));r.update(sha256=sha(bb),bytes=len(bb))
  j=json.loads(bb);assert j['status']=='success' and j['data']['resultType']=='matrix'
  R=j['data']['result']
  for s in R:
   m=s['metric'];assert m['gpu_name'] in ('H100 SXM','A100 SXM4') and m['rented'] in ('yes','no') and m['verified']=='yes' and m['datacenter'] in ('yes','no') and m['gpu_count_range'] in ('1-3','4-7','8+')
   for ts,v in s['values']:assert utc(a+DAY)<=ts<=utc(b+DAY) and ts%86400==0
  r.update(status='success',series=len(R),points=sum(len(s['values']) for s in R))
 except urllib.error.HTTPError as e:
  r['http_status']=e.code;r['error']=str(e)
  if e.code==422 and (b-a).days>=7:
   r['status']='split_422';p.write_text(json.dumps(r,indent=2)+'\n');print(name,'split_422',flush=True);m=a+DAY*((b-a).days//2);run(k,a,m);run(k,m+DAY,b);return
 except Exception as e:r['error']=repr(e)
 p.write_text(json.dumps(r,indent=2)+'\n');print(name,r['status'],r['http_status'],r['points'],r['error'][:80],flush=True)
a0,b=map(D,sys.argv[2:4]);assert D('2024-06-01')<=a0<=b<=D('2026-11-29')
for k in METRICS:
 a=a0
 while a<=b:
  z=min(a+59*DAY,b);run(k,a,z);a=z+DAY
