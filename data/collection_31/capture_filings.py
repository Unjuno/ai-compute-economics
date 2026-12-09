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
 'boostrun':'2090646/000149315226023208/ex99-1.htm',
 'whitefiber_2025q3':'2042022/000121390025109964/ea0263547-10q_whitefiber.htm',
 'whitefiber_2026q2':'2042022/000121390026088026/ea0300877-10q_whitefiber.htm',
 'whitefiber_2026q3':'2042022/000121390026117728/ea0310427-10q_whitefiber.htm',
 'whitefiber_2025annual':'2042022/000121390026034341/ea0278305-10k_white.htm',
 'hive':'1720424/000106299326002973/form10k.htm',
 'exascale':'2109869/000182912626012527/exascalelabs_424b3.htm',
 'soluna':'64463/000162828026056702/slnh-20260630.htm',
 'chronoscale':'1549084/000162828026058018/chrn-20260531.htm',
 'coreweave':'1769628/000119312525044231/d899798ds1.htm',
 'nidar_projection':'1848437/000110465925101592/tm2529297d1_ex99-1.htm',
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
