"""Bounded, public 500.farm Grafana query; no login or private machine data.
Aggregate verified GPU counts by literal model and rental state, V2 only.
UTC midnight query label is prior day. Query daily means in 30-day chunks.
Usage: python collect_market_counts.py CACHE START_DAY END_DAY (inclusive)
"""
from pathlib import Path
import urllib.request,urllib.parse,urllib.error,datetime as dt,hashlib,json,gzip,sys,time,math
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
CACHE=Path(sys.argv[1]);CACHE.mkdir(parents=True,exist_ok=True)
D=dt.date.fromisoformat;DAY=dt.timedelta(days=1);UTC=dt.timezone.utc
base='https://500.farm/vastai/grafana.v2/api/datasources/proxy/uid/EdgV2xcnz/api/v1/query_range'
q='sum by (gpu_name,rented) (avg_over_time(vastai_v2_gpu_count{gpu_name=~"H100 SXM|A100 SXM4|RTX 3090|RTX 4090|RTX 5090",verified="yes",rented=~"yes|no",datacenter=~"yes|no",gpu_count_range=~"1-3|4-7|8[+]"}[1d]))'
sha=lambda b:hashlib.sha256(b).hexdigest()
def utc(d):return int(dt.datetime.combine(d,dt.time(),tzinfo=UTC).timestamp())
def collect(a,b):
 n=f'{a}_{b}';p=CACHE/(n+'.receipt.json');raw=CACHE/(n+'.json.gz')
 if p.exists():
  r=json.loads(p.read_text())
  if r['status']=='success':
   assert sha(gzip.decompress(raw.read_bytes()))==r['sha256'];return r
  if r['status']=='split_422':
   m=a+DAY*((b-a).days//2)
   return [collect(a,m),collect(m+DAY,b)]
  # Preserve original failures and allow one explicit retry only on new run.
  return r
 u=base+'?'+urllib.parse.urlencode({'query':q,'start':str(utc(a+DAY)),'end':str(utc(b+DAY)),'step':'86400'})
 r={'first_day':str(a),'last_day':str(b),'query':q,'url':u,'retrieved_utc':dt.datetime.now(UTC).isoformat(),'http_status':None,'status':'failed','sha256':'','bytes':0,'series':0,'points':0,'error':''}
 try:
  time.sleep(1.4)
  with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'AIComputeEconomicsResearch/0.1','Accept':'application/json'}),timeout=24) as f:
   r['http_status']=f.status;bb=f.read(3_000_001)
  assert len(bb)<=3_000_000
  raw.write_bytes(gzip.compress(bb,mtime=0));r.update(sha256=sha(bb),bytes=len(bb))
  j=json.loads(bb);assert j['status']=='success' and j['data']['resultType']=='matrix'
  R=j['data']['result'];seen=set()
  for s in R:
   m=s['metric'];k=(m['gpu_name'],m['rented']);assert k not in seen and k[0] in ('H100 SXM','A100 SXM4','RTX 3090','RTX 4090','RTX 5090') and k[1] in ('yes','no');seen.add(k)
   for ts,v in s['values']:
    assert utc(a+DAY)<=ts<=utc(b+DAY) and ts%86400==0
  r.update(status='success',series=len(R),points=sum(len(s['values']) for s in R))
 except urllib.error.HTTPError as e:
  r['http_status']=e.code;r['error']=str(e)
  if e.code==422 and (b-a).days>=7:
   r['status']='split_422';p.write_text(json.dumps(r,indent=2)+'\n')
   print(n,'split 422',flush=True);m=a+DAY*((b-a).days//2);return [collect(a,m),collect(m+DAY,b)]
 except Exception as e:r['error']=repr(e)
 p.write_text(json.dumps(r,indent=2)+'\n');print(n,r['status'],r['http_status'],r['points'],r['error'][:100],flush=True);return r
a,b=map(D,sys.argv[2:4])
assert D('2024-06-01')<=a<=b<=D('2026-11-29')
while a<=b:
 z=min(a+29*DAY,b);collect(a,z);a=z+DAY
