"""Fetch public GitHub model repositories explicitly linked by remaining Epoch candidates.
Only repository metadata, HEAD commit and pinned README text. No PDF parsing, no code
execution, no model downloads. A repo creation date is not a model release date.
Python 3.11+, stdlib.
"""
import csv,gzip,hashlib,io,json,re,sys,datetime as dt,time,urllib.request,urllib.parse,urllib.error
from pathlib import Path
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1]
CACHE=Path(sys.argv[1]).resolve();CACHE.mkdir(parents=True,exist_ok=True)
SRC=ROOT/'data/collection_06/epoch_candidate_ledger.csv.gz'
def sha(b):return hashlib.sha256(b).hexdigest()
def read(name):return list(csv.DictReader(gzip.open(ROOT/name,'rt')))
def associations():
 rows=read('data/collection_06/epoch_candidate_ledger.csv.gz')
 known={r['source_row'] for r in read('data/collection_08/arxiv_model_associations.csv.gz')}|{r['source_row'] for r in read('data/collection_06/hf_candidate_associations.csv.gz')}|{r['source_row'] for n in (9,11) for r in read(f'data/collection_{n:02d}/announcement_model_associations.csv.gz') if r['retrieval_status']=='200'}
 assert len(known)==699
 out=[]
 for r in rows:
  if r['source_row'] in known:continue
  for u in json.loads(r['source_urls_json']):
   p=urllib.parse.urlsplit(u);parts=p.path.strip('/').split('/')
   if p.scheme=='https' and p.hostname=='github.com' and len(parts)>=2 and all(re.fullmatch(r'[A-Za-z0-9_.-]+',v) for v in parts[:2]):
    out.append({'source_row':r['source_row'],'model':r['model'],'organization':r['organization'],'epoch_date':r['publication_date_epoch'],'accessibility_epoch':r['accessibility_epoch'],'source_url':u,'requested_repo':'/'.join(parts[:2]).removesuffix('.git')})
 return out
def request(url,accept='application/vnd.github+json'):
 key=sha((url+'|'+accept).encode())[:32];data=CACHE/(key+'.body.gz');receipt=CACHE/(key+'.json')
 if data.exists() and receipt.exists():
  b=gzip.decompress(data.read_bytes());m=json.loads(receipt.read_text());assert sha(b)==m['sha256'];return m,b
 req=urllib.request.Request(url,headers={'User-Agent':'AIComputeEconomicsResearch/0.1','Accept':accept,'X-GitHub-Api-Version':'2022-11-28'})
 try:
  with urllib.request.urlopen(req,timeout=12) as r:b=r.read(3_000_001);status=r.status;final=r.geturl()
 except urllib.error.HTTPError as e:
  if e.code in (401,403,429,503):raise RuntimeError(f'Stop on access/rate limit: {e.code}')
  b=e.read(3_000_001);status=e.code;final=e.geturl()
 if len(b)>3_000_000:raise ValueError('oversize')
 m={'url':url,'final_url':final,'http_status':status,'sha256':sha(b),'bytes':len(b),'retrieved_utc':dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')}
 data.write_bytes(gzip.compress(b,mtime=0));receipt.write_text(json.dumps(m)+'\n');return m,b
MONTH=r'January|February|March|April|May|June|July|August|September|October|November|December|Jan\.?|Feb\.?|Mar\.?|Apr\.?|Jun\.?|Jul\.?|Aug\.?|Sep\.?|Sept\.?|Oct\.?|Nov\.?|Dec\.?'
DATES=re.compile(r'(?P<iso>20\d{2}[-/.]\d{1,2}[-/.]\d{1,2})|(?P<mdy>(?:'+MONTH+r')\s+\d{1,2}(?:st|nd|rd|th)?[,]?\s+20\d{2})|(?P<dmy>\d{1,2}(?:st|nd|rd|th)?\s+(?:'+MONTH+r')[,]?\s+20\d{2})',re.I)
CONTEXT=re.compile(r'\b(release(?:d|s)?|launch(?:ed|es)?|announce(?:d|ment)?|published|available|availability|open[- ]?weights|upload(?:ed)?|checkpoint(?:s)?|open[- ]source(?:d)?)\b',re.I)
def date_parse(s):
 s=re.sub(r'(\d)(?:st|nd|rd|th)\b',r'\1',s,flags=re.I).replace(',','').strip()
 s=re.sub(r'\bSept\.?\b','Sep',s,flags=re.I)
 for fmt in ('%Y-%m-%d','%Y/%m/%d','%Y.%m.%d','%B %d %Y','%b %d %Y','%d %B %Y','%d %b %Y'):
  try:return dt.datetime.strptime(s.replace('.','') if '%b' in fmt else s,fmt).date().isoformat()
  except ValueError:pass
 return ''
def collect(repo):
 url='https://api.github.com/repos/'+urllib.parse.quote(repo,safe='/')
 m,b=request(url);base={'requested_repo':repo,'repo_api_url':url,'repo_response_sha256':m['sha256'],'repo_status':m['http_status'],'retrieved_utc':m['retrieved_utc'],'resolved_repo':'','created_at':'','updated_at':'','pushed_at':'','default_branch':'','head_sha':'','head_api_url':'','head_response_sha256':'','readme_url':'','readme_sha256':'','readme_status':'','license_spdx':''}
 if m['http_status']!=200:return base,[]
 j=json.loads(b);full=j['full_name'];branch=j['default_branch'];base.update(resolved_repo=full,created_at=j.get('created_at',''),updated_at=j.get('updated_at',''),pushed_at=j.get('pushed_at',''),default_branch=branch,license_spdx=(j.get('license') or {}).get('spdx_id',''))
 assert re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',full) and not j.get('private')
 headurl='https://api.github.com/repos/'+full+'/commits/'+urllib.parse.quote(branch,safe='')
 h,hb=request(headurl);base.update(head_api_url=headurl,head_response_sha256=h['sha256'])
 if h['http_status']!=200:return base,[]
 revision=json.loads(hb)['sha'];assert re.fullmatch(r'[0-9a-f]{40}',revision);base['head_sha']=revision
 readmeurl='https://api.github.com/repos/'+full+'/readme?ref='+revision
 rm,rb=request(readmeurl,'application/vnd.github.raw+json')
 base.update(readme_url=readmeurl,readme_sha256=rm['sha256'],readme_status=rm['http_status'])
 dates=[]
 if rm['http_status']==200:
  for line_no,line in enumerate(rb.decode('utf-8',errors='replace').splitlines(),1):
   terms=sorted(set(x.group(0).lower() for x in CONTEXT.finditer(line)))
   if not terms:continue
   for x in DATES.finditer(line):
    d=date_parse(x.group(0))
    if d:dates.append({'requested_repo':repo,'resolved_repo':full,'head_sha':revision,'readme_line':line_no,'date':d,'context_terms':'|'.join(terms),'line_sha256':sha(line.encode()),'source_url':readmeurl})
 return base,dates
def table(name,rows,fields=None):
 s=io.StringIO(newline='');w=csv.DictWriter(s,fields or list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
 b=gzip.compress(s.getvalue().encode(),mtime=0);(OUT/name).write_bytes(b);return {'file':name,'rows':len(rows),'sha256':sha(b),'bytes':len(b)}
def main():
 a=associations();ids=sorted({x['requested_repo'] for x in a});assert len(ids)==17
 if len(sys.argv)>2:
  lo,hi=map(int,sys.argv[2:4])
  # Serial API requests to avoid excessive concurrency; rate-limit errors stop.
  for repo in ids[lo:hi]:
   m,d=collect(repo);print(repo,m['repo_status'],m['readme_status'],len(d),flush=True);time.sleep(.25)
  return
 meta=[];dates=[]
 for id in ids:
  m,d=collect(id);meta.append(m);dates.extend(d)
 by={x['requested_repo']:x for x in meta}
 out=[]
 for x in a:
  y=by[x['requested_repo']];d=y['created_at'][:10]
  delta=(dt.date.fromisoformat(d)-dt.date.fromisoformat(x['epoch_date'])).days if d else ''
  out.append({**x,'repo_status':y['repo_status'],'resolved_repo':y['resolved_repo'],'created_at':y['created_at'],'creation_minus_epoch_days':delta,'head_sha':y['head_sha'],'readme_status':y['readme_status']})
 outputs=[table('github_repo_metadata.csv.gz',meta),table('github_candidate_associations.csv.gz',out),table('github_readme_date_candidates.csv.gz',dates,['requested_repo','resolved_repo','head_sha','readme_line','date','context_terms','line_sha256','source_url'])]
 report={'source':'Public GitHub repos explicitly linked from still-uncovered Epoch AI candidates; metadata and pinned README only','requested_repos':len(ids),'repo_status_counts':dict(Counter(str(x['repo_status']) for x in meta)),'readme_status_counts':dict(Counter(str(x['readme_status']) for x in meta)),'associations':len(out),'new_candidate_rows':len({x['source_row'] for x in out if x['repo_status']==200}),'readme_date_mentions':len(dates),'repos_with_date_mentions':len({x['requested_repo'] for x in dates}),'outputs':outputs,'limits':'Repo creation, HEAD timestamp and README date mentions do not verify release, public weights, model equivalence or API availability. Some source links are to PDFs within a repository; those were not analyzed. Dates require contextual review.'}
 (OUT/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
