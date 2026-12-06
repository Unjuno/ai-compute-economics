"""Collect arXiv publication/submission timestamps for explicitly linked papers.
Do not interpret paper submission as first model availability.
Python 3.11+ stdlib. Cached API bytes remain outside repository.
"""
import csv, gzip, hashlib, io, json, re, sys, time, datetime as dt
import urllib.request, urllib.parse, xml.etree.ElementTree as ET
from pathlib import Path
from collections import defaultdict, Counter
OUT=Path(__file__).resolve().parent; ROOT=OUT.parents[1]
CACHE=Path(sys.argv[1]).resolve(); CACHE.mkdir(parents=True,exist_ok=True)
SRC=ROOT/'data/collection_06/epoch_candidate_ledger.csv.gz'
NS={'a':'http://www.w3.org/2005/Atom','o':'http://a9.com/-/spec/opensearch/1.1/'}
PAT=re.compile(r'^/(?:abs|pdf|html)/(\d{4}\.\d{4,5})(v\d+)?(?:\.pdf)?/?$')
def sha(b): return hashlib.sha256(b).hexdigest()
def read(p): return list(csv.DictReader(io.StringIO(gzip.decompress(p.read_bytes()).decode())))
def write(name,rows,fields=None):
 s=io.StringIO(newline='');w=csv.DictWriter(s,fields or list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
 b=gzip.compress(s.getvalue().encode(),mtime=0);(OUT/name).write_bytes(b);return {'file':name,'sha256':sha(b),'rows':len(rows),'bytes':len(b)}
def associations(rows):
 a=[]
 for r in rows:
  for u in json.loads(r['source_urls_json']):
   p=urllib.parse.urlsplit(u);m=PAT.fullmatch(p.path)
   if p.hostname=='arxiv.org' and m:
    a.append({'source_row':r['source_row'],'model':r['model'],'epoch_publication_date':r['publication_date_epoch'],'accessibility_epoch':r['accessibility_epoch'],'source_url':u,'arxiv_id':m[1],'source_link_version':m[2] or ''})
 return a
def parse_entry(e):
 idurl=e.findtext('a:id',namespaces=NS) or ''
 m=PAT.fullmatch(urllib.parse.urlsplit(idurl).path)
 if not m:return None
 pub=e.findtext('a:published',namespaces=NS);updated=e.findtext('a:updated',namespaces=NS)
 for x in (pub,updated):dt.datetime.fromisoformat(x.replace('Z','+00:00'))
 return {'arxiv_id':m[1],'returned_version':m[2] or '', 'published_utc':pub,'updated_utc':updated,'title':' '.join((e.findtext('a:title',namespaces=NS) or '').split()),'abstract_page':f'https://arxiv.org/abs/{m[1]}'}
def fetch(i,ids):
 p=CACHE/f'arxiv_{i:02}.xml.gz'; receipt=CACHE/f'arxiv_{i:02}.json'
 u='https://export.arxiv.org/api/query?'+urllib.parse.urlencode({'id_list':','.join(ids),'max_results':len(ids)})
 if receipt.exists() and p.exists():
  meta=json.loads(receipt.read_text());b=gzip.decompress(p.read_bytes())
  assert meta['requested_ids']==ids and meta['raw_sha256']==sha(b)
 else:
  time.sleep(3.2)
  with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'AI Compute Economics public research'}),timeout=20) as f:b=f.read(8_000_001);status=f.status
  if len(b)>8_000_000:raise ValueError('oversize response')
  meta={'batch':i,'url':u,'requested_ids':ids,'retrieved_utc':dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),'http_status':status,'raw_sha256':sha(b),'bytes':len(b)}
  p.write_bytes(gzip.compress(b,mtime=0));receipt.write_text(json.dumps(meta,indent=2)+'\n')
 root=ET.fromstring(b)
 entries=[z for e in root.findall('a:entry',NS) if (z:=parse_entry(e))]
 assert len({z['arxiv_id'] for z in entries})==len(entries)
 assert set(z['arxiv_id'] for z in entries)<=set(ids)
 meta['returned_ids']=sorted(z['arxiv_id'] for z in entries)
 return meta,entries
def main():
 rows=read(SRC);a=associations(rows);ids=sorted({r['arxiv_id'] for r in a});batches=[ids[i:i+30] for i in range(0,len(ids),30)]
 if len(sys.argv)>2:
  lo,hi=map(int,sys.argv[2:4])
  for i in range(lo,min(hi,len(batches))):
   m,e=fetch(i,batches[i]);print(i,'requested',len(batches[i]),'returned',len(e),m['bytes'],flush=True)
  return
 meta=[];papers=[]
 for i,ids0 in enumerate(batches):
  m,e=fetch(i,ids0);meta.append(m)
  for r in e:papers.append({**r,'response_sha256':m['raw_sha256'],'retrieved_utc':m['retrieved_utc']})
 p={r['arxiv_id']:r for r in papers}
 evidence=[]
 for r in a:
  x=p.get(r['arxiv_id'])
  date=x['published_utc'][:10] if x else ''
  delta=(dt.date.fromisoformat(date)-dt.date.fromisoformat(r['epoch_publication_date'])).days if date else ''
  evidence.append({**r,'paper_v1_submission_date_utc':date,'paper_date_minus_epoch_days':delta,'date_basis':'arxiv_atom_published_initial_submission' if x else 'paper_not_returned','paper_updated_utc':x['updated_utc'] if x else ''})
 outputs=[write('arxiv_paper_metadata.csv.gz',papers),write('arxiv_model_associations.csv.gz',evidence)]
 (OUT/'arxiv_batch_receipts.json').write_text(json.dumps(meta,indent=2)+'\n')
 offsets=Counter('equal' if x['paper_date_minus_epoch_days']==0 else 'earlier' if x['paper_date_minus_epoch_days']<0 else 'later' for x in evidence if x['paper_date_minus_epoch_days']!='')
 report={'source':'Epoch AI explicit arXiv links; arXiv Atom API id_list; first submission dates are not release dates','candidate_source_sha256':sha(SRC.read_bytes()),'requested_papers':len(ids),'returned_papers':len(papers),'candidate_rows_with_arxiv_links':len({r['source_row'] for r in a}),'associations':len(a),'returned_associations':sum(r['paper_v1_submission_date_utc']!='' for r in evidence),'date_offset_counts':dict(offsets),'epoch_possible_midmonth_placeholder_rows':sum(r['publication_date_epoch'].endswith('-15') for r in rows),'epoch_possible_midyear_placeholder_rows':sum(r['publication_date_epoch'].endswith('-07-01') for r in rows),'batch_receipts_sha256':sha((OUT/'arxiv_batch_receipts.json').read_bytes()),'outputs':outputs,'limits':'Epoch date field mixes publication/announcement/release and can be imputed. The 15th and July 1 flags identify possible imputation only, not proven errors. arXiv published is initial submission, not announcement, weight access, API launch or version-specific release. Source-linked associations may be shared across model variants.'}
 (OUT/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
