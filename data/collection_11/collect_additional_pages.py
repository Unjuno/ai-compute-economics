"""Collect dates from public developer pages explicitly linked by the frozen Epoch ledger.

No PDFs, login, blocked routes, or JavaScript rendering. Respect robots.txt, one
request at a time per host; stop on access/rate limits. Date metadata is not
proof of weight or API availability. No complete page text republished.
Python 3.11+ standard library.
"""
import csv,gzip,hashlib,io,json,re,sys,datetime as dt,time,urllib.request,urllib.parse,urllib.error,urllib.robotparser
from pathlib import Path
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
OUT=Path(__file__).resolve().parent; ROOT=OUT.parents[1]
CACHE=Path(sys.argv[1]).resolve();CACHE.mkdir(parents=True,exist_ok=True)
SRC=ROOT/'data/collection_06/epoch_candidate_ledger.csv.gz'
HOSTS=set('www.aboutamazon.com particle.ai developers.openai.com boba.humansand.ai mirendil.com ampersand.humansand.ai prismml.com reflection.ai bfl.ai platform.stepfun.ai periodic.com typesafe.ai persimmon.humansand.ai www.openevidence.com hy.tencent.com generalistai.com longcat.chat platform.kimi.ai docs.cohere.com ernie.baidu.com grok.com techcommunity.microsoft.com www.arcee.ai cognition.ai docs.x.ai static.stepfun.com www.upstage.ai blog.character.ai moonshotai.github.io nvidianews.nvidia.com ya.ru sea-lion.ai build.nvidia.com docs.mistral.ai www.tbank.ru blog.voyageai.com marin.readthedocs.io ii.inc www.servicenow.com opentyphoon.ai www.amazon.science platform.sensenova.cn www.alibabacloud.com www.darktrace.com writer.com www.sberbank.ru rank.opencompass.org.cn www.reka.ai www.ai21.com docs.perplexity.ai team.doubao.com www.saama.com www.sensetime.com www.llama.com www.minimaxi.com news.samsung.com news.sktelecom.com nexusflow.ai www.volcengine.com yandex.com platform.lingyiwanwu.com www.lingyiwanwu.com catalog.ngc.nvidia.com www.liquid.ai www.fujitsu.com www.iflytek.com harmonic.fun www.salesforce.com harrison.ai bigmodel.cn encloud.inspur.com cosine.sh magic.dev www.g42.ai machinelearning.apple.com www.grayswan.ai www.deepl.com www.zte.com.cn internvl.github.io www.factory.ai blogs.nvidia.com tech.preferred.jp ethz.ch huggingface.co aclanthology.org www.biorxiv.org www.nature.com'.split())
UA='AIComputeEconomicsResearch/0.1'; CAP=2_000_000
def sha(b):return hashlib.sha256(b).hexdigest()
def safe(u):
 p=urllib.parse.urlsplit(u);return p.scheme=='https' and p.hostname in HOSTS and not p.username and not p.password and p.port in (None,443)
class Redirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  if not safe(newurl) or urllib.parse.urlsplit(newurl).hostname!=urllib.parse.urlsplit(req.full_url).hostname:raise urllib.error.HTTPError(req.full_url,code,'cross-host/non-allowlisted redirect',headers,None)
  return super().redirect_request(req,fp,code,msg,headers,newurl)
opener=urllib.request.build_opener(Redirect())
def get(u,cap=CAP):
 assert safe(u)
 with opener.open(urllib.request.Request(u,headers={'User-Agent':UA,'Accept':'text/html,application/xhtml+xml,text/plain;q=0.8'}),timeout=6) as r:
  b=r.read(cap+1);return r.status,r.geturl(),r.headers.get('Content-Type',''),b
def robots(host):
 f=CACHE/(host+'.robots.json')
 if f.exists(): m=json.loads(f.read_text())
 else:
  url='https://'+host+'/robots.txt'
  try:
   status,_,_,b=get(url,256000)
   if len(b)>256000:m={'status':'oversize','body':'','allowed':False}
   else:m={'status':status,'body':b.decode('utf-8',errors='replace'),'allowed':status==200}
  except urllib.error.HTTPError as e:m={'status':e.code,'body':'','allowed':e.code in (404,410)}
  except Exception as e:m={'status':type(e).__name__,'body':'','allowed':False}
  f.write_text(json.dumps(m)+'\n')
 rp=urllib.robotparser.RobotFileParser();rp.parse(m['body'].splitlines())
 return m,rp
def source_rows():
 rows=list(csv.DictReader(gzip.open(SRC,'rt')))
 def load(name):return list(csv.DictReader(gzip.open(ROOT/name,'rt')))
 known={r['source_row'] for r in load('data/collection_08/arxiv_model_associations.csv.gz')}|{r['source_row'] for r in load('data/collection_06/hf_candidate_associations.csv.gz')}|{r['source_row'] for r in load('data/collection_09/announcement_model_associations.csv.gz') if r['retrieval_status']=='200'}
 out=[r for r in rows if r['source_row'] not in known]
 assert len(out)==276
 return out
def targets(rows):
 assoc=[]
 for r in rows:
  for u in json.loads(r['source_urls_json']):
   if safe(u) and (urllib.parse.urlsplit(u).hostname!='huggingface.co' or urllib.parse.urlsplit(u).path.startswith('/blog/')) and not re.search(r'\.(pdf|zip|png|jpg|json|bin|safetensors)(?:$|\?)',u,re.I):
    assoc.append({'source_row':r['source_row'],'model':r['model'],'organization':r['organization'],'epoch_publication_date':r['publication_date_epoch'],'accessibility_epoch':r['accessibility_epoch'],'source_url':u})
 return assoc
class Extract(HTMLParser):
 def __init__(self):
  super().__init__(convert_charrefs=True);self.metadata=[];self.ld=[];self.inld=False;self.ld_buf=[];self.title='';self.intitle=False
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='meta':
   k=(a.get('property') or a.get('name') or a.get('itemprop') or '').lower()
   if k in {'article:published_time','article:modified_time','datepublished','datemodified','date','pubdate','publishdate','publish-date','publication_date','publication-date','citation_publication_date','citation_date','dc.date','dc.date.issued','og:updated_time','datecreated','last-modified','dcterms.issued','sailthru.date','parsely-pub-date'}: self.metadata.append((f'meta:{k}',a.get('content','')))
  elif tag=='time' and a.get('datetime'):self.metadata.append(('time:datetime',a['datetime']))
  elif tag=='script' and a.get('type','').lower()=='application/ld+json':self.inld=True;self.ld_buf=[]
  elif tag=='title':self.intitle=True
  elif a.get('itemprop','').lower() in {'datepublished','datemodified'} and a.get('content'):self.metadata.append(('itemprop:'+a['itemprop'].lower(),a['content']))
 def handle_data(self,d):
  if self.inld:self.ld_buf.append(d)
  if self.intitle:self.title+=d
 def handle_endtag(self,tag):
  if tag=='script' and self.inld:
   self.inld=False
   try:self.ld.append(json.loads(''.join(self.ld_buf)))
   except Exception:pass
  if tag=='title':self.intitle=False
def extract(b):
 parser=Extract()
 try:parser.feed(b.decode('utf-8',errors='replace'));parser.close()
 except Exception:pass
 def walk(x):
  if isinstance(x,dict):
   for k,v in x.items():
    if k in {'datePublished','dateModified','dateCreated','uploadDate'} and isinstance(v,str):parser.metadata.append(('jsonld:'+k,v))
    elif isinstance(v,(dict,list)):walk(v)
  elif isinstance(x,list):
   for y in x:walk(y)
 for x in parser.ld:walk(x)
 dates=[]
 for k,v in parser.metadata:
  v=v.strip()[:80];m=re.match(r'^(20\d\d)[-/](\d{1,2})[-/](\d{1,2})',v)
  if not m:continue
  try:d=dt.date(*map(int,m.groups())).isoformat()
  except ValueError:continue
  strength='explicit_published_metadata' if k in {'meta:article:published_time','meta:datepublished','meta:pubdate','meta:publishdate','meta:publish-date','meta:publication_date','meta:publication-date','meta:citation_publication_date','meta:dc.date.issued','meta:dcterms.issued','meta:parsely-pub-date','jsonld:datePublished','itemprop:datepublished'} else 'modified_or_created' if any(z in k.lower() for z in ('modified','created','updated')) else 'ambiguous_date'
  dates.append((k,v,d,strength))
 return ' '.join(parser.title.split())[:300],sorted(set(dates))
def process_host(host,urls,limit):
 m,rp=robots(host);stop_file=CACHE/(host+'.stop');stop=stop_file.exists()
 delay=max(1.0,rp.crawl_delay(UA) or rp.crawl_delay('*') or 0)
 for u in urls[:limit]:
  k=sha(u.encode())[:24];p=CACHE/(k+'.json');raw=CACHE/(k+'.html.gz')
  if p.exists():continue
  if stop:break
  info={'source_url':u,'host':host,'robots_status':str(m['status']),'robots_sha256':sha(m['body'].encode()),'retrieved_utc':dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),'status':'','final_url':'','content_type':'','raw_sha256':'','bytes':0,'title':'','dates':[]}
  if not m['allowed'] or not rp.can_fetch(UA,u):info['status']='robots_disallowed_or_unavailable'
  elif delay>10:info['status']='crawl_delay_deferred'
  else:
   time.sleep(delay)
   try:
    status,final,ct,b=get(u);info.update(status=str(status),final_url=final,content_type=ct,bytes=len(b))
    if len(b)>CAP:info['status']='oversize_deferred'
    elif not ('html' in ct.lower() or 'text/plain' in ct.lower()):info['status']='non_html'
    else:
     info['raw_sha256']=sha(b);raw.write_bytes(gzip.compress(b,mtime=0));info['title'],info['dates']=extract(b)
   except urllib.error.HTTPError as e:
    info['status']='http_'+str(e.code)
    if e.code in (401,403,429,503):stop=True;stop_file.write_text(str(e.code))
   except Exception as e:info['status']=type(e).__name__
  p.write_text(json.dumps(info,ensure_ascii=False)+'\n')
 return host
def export(rows,assoc):
 receipts=[];dates=[];by_url={}
 for u in sorted({r['source_url'] for r in assoc}):
  p=CACHE/(sha(u.encode())[:24]+'.json')
  if not p.exists():continue
  x=json.loads(p.read_text());by_url[u]=x
  raw=CACHE/(sha(u.encode())[:24]+'.html.gz')
  if x['raw_sha256']:assert sha(gzip.decompress(raw.read_bytes()))==x['raw_sha256']
  receipts.append({k:v for k,v in x.items() if k!='dates'})
  dates.extend({'source_url':u,'date_field':k,'date_raw':v,'calendar_date':d,'date_evidence_type':s} for k,v,d,s in x['dates'])
 joined=[]
 for r in assoc:
  x=by_url.get(r['source_url'])
  pub=sorted({z[2] for z in x['dates'] if z[3]=='explicit_published_metadata'}) if x else []
  joined.append({**r,'retrieval_status':x['status'] if x else 'not_attempted','published_metadata_dates_json':json.dumps(pub),'date_status':'one_published_date' if len(pub)==1 else 'conflicting_published_dates' if pub else 'no_explicit_published_date','metadata_matches_epoch':r['epoch_publication_date'] in pub if pub else ''})
 def table(name,a,fields):
  s=io.StringIO(newline='');w=csv.DictWriter(s,fields,lineterminator='\n');w.writeheader();w.writerows(a)
  b=gzip.compress(s.getvalue().encode(),mtime=0);(OUT/name).write_bytes(b);return {'file':name,'rows':len(a),'sha256':sha(b),'bytes':len(b)}
 out=[table('announcement_page_receipts.csv.gz',receipts,list(receipts[0])),table('announcement_date_metadata.csv.gz',dates,['source_url','date_field','date_raw','calendar_date','date_evidence_type']),table('announcement_model_associations.csv.gz',joined,list(joined[0]))]
 successful={r['source_row'] for r in joined if r['retrieval_status']=='200'}
 published={r['source_row'] for r in joined if r['date_status']=='one_published_date'}
 report={'source':'Previously uncollected Epoch AI candidates; additional developer and scholarly publisher domains; HTML only','candidate_rows':len(rows),'eligible_urls':len({r['source_url'] for r in assoc}),'eligible_model_rows':len({r['source_row'] for r in assoc}),'attempted_urls':len(receipts),'status_counts':dict(Counter(r['status'] for r in receipts)),'successful_model_rows':len(successful),'model_rows_with_one_explicit_published_metadata_date':len(published),'association_date_status_counts':dict(Counter(r['date_status'] for r in joined)),'associations_metadata_matches_epoch':sum(r['metadata_matches_epoch']==True for r in joined),'outputs':out,'limits':'Selected developer/publisher-domain link and page publication metadata do not establish model release or API/weights availability. Metadata may refer to another model or page revision. Robots, HTTP errors, missing metadata and deferred URLs explicitly retained.'}
 (OUT/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
def main():
 rows=source_rows();assoc=targets(rows);groups=defaultdict(set)
 for r in assoc:groups[urllib.parse.urlsplit(r['source_url']).hostname].add(r['source_url'])
 if len(sys.argv)>2:
  limit=int(sys.argv[2]);hosts=sorted(groups)
  lo,hi=map(int,sys.argv[3:5]) if len(sys.argv)>4 else (0,len(hosts))
  with ThreadPoolExecutor(max_workers=12) as ex:
   for h in ex.map(lambda h:process_host(h,sorted(groups[h]),limit),hosts[lo:hi]):print('processed',h,flush=True)
 else:export(rows,assoc)
if __name__=='__main__':main()
