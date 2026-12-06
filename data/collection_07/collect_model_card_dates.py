"""Retrieve pinned model cards; extract candidate date mentions, not assumed release dates.
Python 3.11+, stdlib. Full card bytes remain outside repository.
"""
import csv,gzip,hashlib,io,json,re,sys,datetime as dt,urllib.request,urllib.parse,urllib.error
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
CACHE=Path(sys.argv[1]).resolve();CACHE.mkdir(parents=True,exist_ok=True)
MET=ROOT/'data/collection_06/hf_repo_metadata.csv.gz'
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):return list(csv.DictReader(io.StringIO(gzip.decompress(p.read_bytes()).decode())))
def save_table(name,rows,fields=None):
 s=io.StringIO(newline='');w=csv.DictWriter(s,fields or list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
 b=gzip.compress(s.getvalue().encode(),mtime=0);(OUT/name).write_bytes(b);return {'file':name,'rows':len(rows),'sha256':sha(b),'bytes':len(b)}
def get(r):
 repo=r['resolved_repo_id'];rev=r['revision_sha']
 assert re.fullmatch(r'[0-9a-f]{40}',rev)
 url=f'https://huggingface.co/{urllib.parse.quote(repo,safe="/")}/resolve/{rev}/README.md'
 k=sha((repo+rev).encode())[:24];p=CACHE/(k+'.md.gz');meta=CACHE/(k+'.json')
 if meta.exists():
  m=json.loads(meta.read_text());b=gzip.decompress(p.read_bytes());assert sha(b)==m['raw_sha256'];return m,b
 for attempt in range(3):
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'AI Compute Economics research'}),timeout=12) as resp:
    b=resp.read();status=resp.status
   break
  except urllib.error.HTTPError as e:
   if e.code in (401,403,404):b=e.read();status=e.code;break
   if attempt==2:raise
  except (TimeoutError,urllib.error.URLError):
   if attempt==2:raise
 m={'repo_id':repo,'revision_sha':rev,'source_url':url,'retrieved_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),'status':status,'raw_sha256':sha(b),'bytes':len(b)}
 p.write_bytes(gzip.compress(b,mtime=0));meta.write_text(json.dumps(m)+'\n');return m,b
MONTH=r'January|February|March|April|May|June|July|August|September|October|November|December|Jan\.?|Feb\.?|Mar\.?|Apr\.?|Jun\.?|Jul\.?|Aug\.?|Sep\.?|Sept\.?|Oct\.?|Nov\.?|Dec\.?'
DATES=re.compile(r'(?P<iso>20\d{2}[-/]\d{1,2}[-/]\d{1,2})|(?P<mdy>(?:'+MONTH+r')\s+\d{1,2}(?:st|nd|rd|th)?[,]?\s+20\d{2})|(?P<dmy>\d{1,2}(?:st|nd|rd|th)?\s+(?:'+MONTH+r')[,]?\s+20\d{2})',re.I)
CONTEXT=re.compile(r'\b(release(?:d|s)?|launch(?:ed|es)?|announce(?:d|ment)?|published|publication|available|availability|open[- ]?weights|upload(?:ed)?)\b',re.I)
EXPLICIT=re.compile(r'\b(?:model\s+)?(?:release|publication|launch|announcement)\s+date\b\s*[*_]*\s*[:|：-]',re.I)
def normalize(x):
 x=re.sub(r'(\d)(?:st|nd|rd|th)\b',r'\1',x,flags=re.I).replace(',','').replace('.','')
 x=re.sub(r'\bSept\b','Sep',x,flags=re.I)
 for fmt in ['%Y-%m-%d','%Y/%m/%d','%B %d %Y','%b %d %Y','%d %B %Y','%d %b %Y']:
  try:return dt.datetime.strptime(x,fmt).date().isoformat()
  except ValueError:pass
 return ''
def mentions(m,b):
 if m['status']!=200:return []
 text=b.decode('utf-8',errors='replace');out=[]
 for line_no,line in enumerate(text.splitlines(),1):
  # Exclude code fences or URLs? Lines with metadata are reviewed as candidate hints only.
  ctx=sorted(set(x.group(0).lower() for x in CONTEXT.finditer(line)))
  if not ctx:continue
  for match in DATES.finditer(line):
   d=normalize(match.group(0))
   if not d:continue
   # Explicit label must appear on same line before the date, close enough for review.
   labels=list(EXPLICIT.finditer(line[:match.start()]))
   label=bool(labels and match.start()-labels[-1].end()<=50)
   out.append({'repo_id':m['repo_id'],'revision_sha':m['revision_sha'],'line_no':line_no,'date':d,'date_context_terms':'|'.join(ctx),'explicit_date_label_candidate':label,'line_sha256':sha(line.encode()),'source_url':m['source_url']})
 return out
def main():
 rows=read(MET);assert len(rows)==102
 if len(sys.argv)>2:
  lo,hi=map(int,sys.argv[2:4])
  with ThreadPoolExecutor(max_workers=7) as ex:
   for m,b in ex.map(get,rows[lo:hi]):print(m['repo_id'],m['status'],m['bytes'],len(mentions(m,b)),flush=True)
  return
 meta=[];dates=[]
 for r in rows:
  m,b=get(r);meta.append(m);dates.extend(mentions(m,b))
 outputs=[save_table('card_receipts.csv.gz',meta),save_table('card_date_candidates.csv.gz',dates,fields=['repo_id','revision_sha','line_no','date','date_context_terms','explicit_date_label_candidate','line_sha256','source_url'])]
 report={'source':'Developer-linked Hugging Face model cards pinned to Collection 06 revision hashes','repositories':len(meta),'http_status_counts':dict(Counter(str(x['status']) for x in meta)),'candidate_date_mentions':len(dates),'repos_with_date_mentions':len({x['repo_id'] for x in dates}),'explicit_date_label_mentions':sum(x['explicit_date_label_candidate'] for x in dates),'repos_with_explicit_date_labels':len({x['repo_id'] for x in dates if x['explicit_date_label_candidate']}),'outputs':outputs,'limits':'Automated date candidates only. No historical visibility or release date established. Full source cards cached locally. Review date context before promoting any event.'}
 (OUT/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
