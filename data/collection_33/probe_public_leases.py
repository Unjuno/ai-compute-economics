"""Bounded read-only feasibility probe, not a historical lease sample.
Raw public responses remain local; no account IDs in output. Do not retry denied routes.
"""
import urllib.request,urllib.error,urllib.parse,json,hashlib,gzip,time,datetime as dt,sys
from pathlib import Path
OUT=Path(__file__).resolve().parent;CACHE=Path(sys.argv[1]);CACHE.mkdir(parents=True,exist_ok=True)
BASE='https://api.akashnet.net';UA='AIComputeEconomicsResearch/0.1'
def get(name,path):
 url=BASE+path;receipt=CACHE/(name+'.receipt.json');raw=CACHE/(name+'.json.gz')
 if receipt.exists():
  r=json.loads(receipt.read_text())
  if r['status']=='json':return r,json.loads(gzip.decompress(raw.read_bytes()))
  return r,None
 r={'probe_id':name,'endpoint_path':path.split('?')[0],'retrieved_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'status':'unavailable','http_status':None,'raw_sha256':'','bytes':0,'error_kind':''}
 try:
  time.sleep(1.2)
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':UA,'Accept':'application/json'}),timeout=10) as f:
   r['http_status']=f.status;b=f.read(2000001)
  if len(b)>2000000:raise ValueError('response exceeds limit')
  raw.write_bytes(gzip.compress(b,mtime=0));r.update(raw_sha256=hashlib.sha256(b).hexdigest(),bytes=len(b))
  j=json.loads(b);r['status']='json'
 except urllib.error.HTTPError as e:r['http_status']=e.code;r['error_kind']='http_error';j=None
 except Exception as e:r['error_kind']=type(e).__name__;j=None
 receipt.write_text(json.dumps(r,indent=2)+'\n')
 return r,j
rec=[];summary=[]
r,j=get('lease_list','/akash/market/v1beta5/leases/list?pagination.limit=3');rec.append(r)
if j:
 rows=j.get('leases',[])[:3]
 for i,row in enumerate(rows,1):
  l=row.get('lease',{});pay=row.get('escrow_payment',{});id=l.get('id',{})
  d={'sample_position':i,'state':l.get('state',''),'price_denom':l.get('price',{}).get('denom',''),'price_amount_field_present':bool(l.get('price',{}).get('amount')),'created_at_field_present':bool(l.get('created_at')),'closed_on_field_present':bool(l.get('closed_on')),'payment_state_fields':sorted(pay.get('state',{})),'deployment_response_fields':[],'gpu_resource_fields_present':False,'gpu_unit_values':[],'order_response_fields':[],'matched_gpu_paid_hour_verified':False,'scope':'bounded nonrandom current API sample; no history/price index inference'}
  if all(k in id for k in ('owner','dseq','gseq','oseq')):
   args={'id.'+k:id[k] for k in ('owner','dseq','gseq','oseq')}
   r0,z=get(f'order_{i}','/akash/market/v1beta5/orders/info?'+urllib.parse.urlencode(args));rec.append(r0)
   if z:d['order_response_fields']=sorted(z)
   # Stop this route on explicit access denial; no alternate host or retry.
   if r0.get('http_status') in (401,403,429):summary.append(d);break
   args={k:v for k,v in args.items() if k in ('id.owner','id.dseq')}
   r1,z=get(f'deployment_{i}','/akash/deployment/v1beta4/deployments/info?'+urllib.parse.urlencode(args));rec.append(r1)
   if z:
    d['deployment_response_fields']=sorted(z)
    def gpu(x):
     if isinstance(x,dict):return any(k=='gpu' or gpu(v) for k,v in x.items())
     if isinstance(x,list):return any(gpu(v) for v in x)
     return False
    d['gpu_resource_fields_present']=gpu(z)
    def units(x):
     if isinstance(x,dict):
      for k,v in x.items():
       if k=='gpu' and isinstance(v,dict):
        yield v.get('units',{}).get('val','')
       else:yield from units(v)
     elif isinstance(x,list):
      for v in x:yield from units(v)
    d['gpu_unit_values']=list(units(z))
   if r1.get('http_status') in (401,403,429):summary.append(d);break
  summary.append(d)
# Previous preliminary results not captured byte-for-byte. Record as observed
# access outcomes, not verified raw receipts. Do not call blocked query again.
m={'source':'https://api.akashnet.net','public_api_docs':'https://akash.network/docs/node-operators/architecture/api-layer/','preliminary_probes':[{'route':'/akash/market/v1/leases/list','result':'HTTP 501'},{'route':'/akash/market/v1beta5/leases/list?pagination.limit=3','result':'HTTP 200, three rows on primary and Polkachu'},{'route':'/akash/market/v1beta5/leases/list?pagination.limit=12&pagination.reverse=true&filters.state=closed','result':'HTTP 403; no retry'},{'route':'https://console-api.akash.network/v1/providers','result':'response exceeded preliminary 2MB cap; not parsed'}],'receipts':rec,'sample':summary,'verified_gpu_only_paid_hour_count':0,'limits':'No historical completeness or representative sample. Lease rate/escrow covers deployment bundle including other resources, not allocated GPU-only cash price or measured work. No actual payment/duration/identity match certified here. No private org API, denied route retry, or public address publication. Current retrieval outside frozen market study cutoff is feasibility only.'}
(OUT/'lease_probe.json').write_text(json.dumps(m,indent=2)+'\n')
print('receipts',[(r['probe_id'],r['status'],r['http_status']) for r in rec]);print('samples',summary)
