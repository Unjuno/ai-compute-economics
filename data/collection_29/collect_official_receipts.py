"""Capture selected official/secondary evidence pages; failures retained.
No source text republished. Web review statements must be checked separately.
Usage: python collect_official_receipts.py CACHE_ROOT
"""
import sys,urllib.request,urllib.error,hashlib,gzip,json,datetime as dt,re
from pathlib import Path
from html.parser import HTMLParser
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
CACHE=Path(sys.argv[1])/'official_tariff29_cache';CACHE.mkdir(exist_ok=True)
S={
'o3_change':'https://community.openai.com/t/o3-is-80-cheaper-and-introducing-o3-pro/1284925',
'o3_snapshot':'https://developers.openai.com/api/docs/models/o3',
'gpt56_launch':'https://openai.com/index/gpt-5-6/',
'gpt56_change':'https://openai.com/index/advancing-the-price-performance-frontier-with-gpt-5-6/',
'haiku_change':'https://www.anthropic.com/news/3-5-models-and-computer-use',
'haiku_launch_secondary':'https://www.itmedia.co.jp/news/article/2411/05/1241105084/',
'haiku_compilation_secondary':'https://lmprices.com/anthropic/claude-3-5-haiku',
'cohere_launch':'https://cohere.com/blog/command-r7b',
'cohere_release':'https://docs.cohere.com/v2/changelog/command-r-7b',
'cohere_card':'https://docs.cohere.com/v2/docs/command-r7b',
'gemini15_cut':'https://developers.googleblog.com/en/gemini-15-flash-updates-google-ai-studio-gemini-api/',
'gemini25_tier':'https://developers.googleblog.com/en/gemini-2-5-thinking-model-updates/',
'vertex_char':'https://cloud.google.com/model-garden/pricing',
'minimax_card':'https://platform.minimax.io/subscribe/token-plan?tab=api-enterprise',
'sambanova_card':'https://cloud.sambanova.ai/plans/pricing',
'gpt35_alias':'https://openai.com/index/new-embedding-models-and-api-updates/',
'gpt35_card':'https://developers.openai.com/api/docs/models/gpt-3.5-turbo',
'deepseek_v3':'https://api-docs.deepseek.com/news/news1226/',
'deepseek_alias':'https://api-docs.deepseek.com/quick_start/pricing/',
'gemini_pricing':'https://ai.google.dev/gemini-api/docs/pricing',
'groq_gptoss_card':'https://console.groq.com/docs/model/openai/gpt-oss-20b',
'partner_vertex':'https://cloud.google.com/model-garden/partner-models/pricing',
'azure_o1_comparator':'https://developers.openai.com/api/docs/models/o1-mini',
}
class Text(HTMLParser):
 def __init__(self):super().__init__(convert_charrefs=True);self.skip=0;self.parts=[]
 def handle_starttag(self,t,a):
  if t in ('script','style','svg','noscript'):self.skip+=1
  if t in ('h1','h2','h3','h4','p','li','tr','section','article','br','td'):self.parts.append('\n')
 def handle_endtag(self,t):
  if t in ('script','style','svg','noscript'):self.skip=max(0,self.skip-1)
  if t in ('h1','h2','h3','h4','p','li','tr','section','article','td'):self.parts.append('\n')
 def handle_data(self,d):
  if not self.skip:self.parts.append(d)
sha=lambda b:hashlib.sha256(b).hexdigest()
def get(item):
 id,url=item;f=CACHE/(id+'.receipt.json')
 if f.exists():return json.loads(f.read_text())
 r={'source_id':id,'requested_url':url,'retrieved_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'status':None,'final_url':'','sha256':'','normalized_text_sha256':'','text_lines':0,'bytes':0,'error':''}
 try:
  req=urllib.request.Request(url,headers={'User-Agent':'AIComputeEconomicsResearch/0.1','Accept':'text/html,application/xhtml+xml'})
  with urllib.request.urlopen(req,timeout=14) as z:
   r['status']=z.status;r['final_url']=z.geturl();b=z.read(12_000_001)
  assert len(b)<=12_000_000
  r['sha256']=sha(b);r['bytes']=len(b)
  (CACHE/(id+'.html.gz')).write_bytes(gzip.compress(b,mtime=0))
  p=Text();p.feed(b.decode(errors='replace'))
  ls=[' '.join(x.split()) for x in ''.join(p.parts).splitlines() if x.strip()]
  txt='\n'.join(ls).encode();(CACHE/(id+'.txt')).write_bytes(txt)
  r['normalized_text_sha256']=sha(txt);r['text_lines']=len(ls)
 except urllib.error.HTTPError as e:r['status']=e.code;r['error']=str(e)
 except Exception as e:r['error']=repr(e)
 f.write_text(json.dumps(r,indent=2)+'\n');return r
with ThreadPoolExecutor(max_workers=6) as pool:rs=list(pool.map(get,S.items()))
(OUT/'official_source_receipts.json').write_text(json.dumps(rs,indent=2)+'\n')
for r in rs:print(r['source_id'],r['status'],r['bytes'],r['text_lines'],r['error'][:100])
