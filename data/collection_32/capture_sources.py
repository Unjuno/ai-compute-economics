"""Capture selected public SEC filing bodies, hash and retain locally.
No credential, no private documents, one request at a time. No raw redistribution.
Usage: python capture_filings.py CACHE
"""
import urllib.request,urllib.error,time,sys,json,gzip,hashlib,datetime as dt,re
from pathlib import Path
from html.parser import HTMLParser
OUT=Path(__file__).resolve().parent;CACHE=Path(sys.argv[1]);CACHE.mkdir(parents=True,exist_ok=True)
BASE='https://www.sec.gov/Archives/edgar/data/'
S={
 'ex_annual':'2109869/000182912626010462/exascalelabs_10k.htm',
 'ex_prospectus':'2109869/000182912626012039/exascalelabs_424b3.htm',
 'ex_q1':'2109869/000182912626012515/exascalelabs_10q.htm',
 'hive_release':'1720424/000106299326002965/exhibit99-1.htm',
 'hive_q2_release':'1720424/000106299326005856/exhibit99-1.htm',
 'hive_q2':'1720424/000106299326005842/form10q.htm',
 'hive_august':'1720424/000106299326004522/form8k.htm',
 'axe_q2':'1446159/000117184326005556/agpu20260630_10q.htm',
 'axe_q3':'1446159/000117184326007507/agpu20260930_10q.htm',
}

class Visible(HTMLParser):
 def __init__(self):super().__init__(convert_charrefs=True);self.skip=0;self.parts=[]
 def handle_starttag(self,t,a):
  if t in ('script','style','svg','noscript'):self.skip+=1
  if t in ('p','div','td','tr','li','br','h1','h2','h3','h4'):self.parts.append(' ')
 def handle_endtag(self,t):
  if t in ('script','style','svg','noscript'):self.skip=max(0,self.skip-1)
  if t in ('p','div','td','tr','li','br','h1','h2','h3','h4'):self.parts.append(' ')
 def handle_data(self,d):
  if not self.skip:self.parts.append(d)
sha=lambda b:hashlib.sha256(b).hexdigest()
rs=[]
for id,path in S.items():
 u=BASE+path;f=CACHE/(id+'.receipt.json')
 if f.exists():
  r=json.loads(f.read_text())
  if r['status']=='captured':assert sha(gzip.decompress((CACHE/(id+'.html.gz')).read_bytes()))==r['raw_sha256']
  rs.append(r);continue
 r={'source_id':id,'url':u,'retrieved_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'status':'failed','http_status':None,'raw_sha256':'','text_sha256':'','bytes':0,'error':''}
 try:
  time.sleep(1.2)
  with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'AIComputeEconomicsResearch/0.1','Accept':'text/html'}),timeout=18) as z:
   r['http_status']=z.status;b=z.read(15000001)
  assert len(b)<=15000000
  p=Visible();p.feed(b.decode('utf-8',errors='replace'));t=' '.join(''.join(p.parts).split()).encode()
  (CACHE/(id+'.html.gz')).write_bytes(gzip.compress(b,mtime=0));(CACHE/(id+'.txt')).write_bytes(t)
  r.update(status='captured',raw_sha256=sha(b),text_sha256=sha(t),bytes=len(b))
 except urllib.error.HTTPError as e:r['http_status']=e.code;r['error']=str(e)
 except Exception as e:r['error']=repr(e)
 f.write_text(json.dumps(r,indent=2)+'\n');rs.append(r);print(id,r['status'],r['http_status'],r['bytes'],flush=True)
(OUT/'source_receipts.json').write_text(json.dumps(rs,indent=2)+'\n')
