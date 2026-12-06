"""Check model repositories explicitly linked by Epoch AI candidates; never guess repo IDs.

Metadata is a retrieval-date observation, not historical release availability.
Python 3.11+ standard library. Original response bytes cached outside repository.
"""
from pathlib import Path
from collections import defaultdict,Counter
import csv,gzip,io,re,urllib.parse,urllib.request,urllib.error,json,hashlib,sys,datetime as dt,time
from concurrent.futures import ThreadPoolExecutor
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1]
CACHE=Path(sys.argv[1]).resolve();CACHE.mkdir(parents=True,exist_ok=True)
SRC=ROOT/'data/collection_03/epoch_all_ai_models_language_202406_202612.csv.gz'
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):return list(csv.DictReader(io.StringIO(gzip.decompress(p.read_bytes()).decode())))
def urls(s):return sorted(set(x.rstrip(').;') for x in re.findall(r'https?://[^\s<>"\[\],]+',s.replace('\\n',' '))))
def hf_ids(u):
 a=urllib.parse.urlparse(u);parts=a.path.strip('/').split('/')
 if a.netloc.lower() not in ['huggingface.co','www.huggingface.co','hf.co'] or len(parts)<2 or parts[0] in ['spaces','datasets','papers','collections','blog','docs','organizations','models','learn','settings','api','join']:return None
 if not all(re.fullmatch(r'[\w.-]+',v) for v in parts[:2]):return None
 return '/'.join(parts[:2])
def index(rows):
 associations=defaultdict(list)
 for i,r in enumerate(rows,1):
  for rid in set(hf_ids(u) for u in urls(r['Link']))-{None}:associations[rid].append(i)
 return dict(sorted(associations.items(),key=lambda x:x[0].lower()))
def request(rid):
 k=sha(rid.encode())[:24];raw=CACHE/(k+'.json.gz');receipt=CACHE/(k+'.receipt.json');u='https://huggingface.co/api/models/'+urllib.parse.quote(rid,safe='/')
 if receipt.exists():
  m=json.loads(receipt.read_text())
  if raw.exists(): assert sha(gzip.decompress(raw.read_bytes()))==m['response_sha256']
  return m
 for attempt in range(3):
  try:
   req=urllib.request.Request(u,headers={'User-Agent':'AI Compute Economics research; public model metadata'})
   with urllib.request.urlopen(req,timeout=10) as res:b=res.read();status=res.status
   j=json.loads(b)
   if not isinstance(j,dict) or 'id' not in j:raise ValueError('not model metadata')
   break
  except urllib.error.HTTPError as e:
   if e.code in (401,403,404): b=e.read();status=e.code;j={};break
   if attempt==2:raise
   time.sleep(1+attempt)
  except (TimeoutError,ValueError,urllib.error.URLError):
   if attempt==2:raise
   time.sleep(1+attempt)
 files=[x['rfilename'] for x in j.get('siblings',[]) if isinstance(x,dict) and x.get('rfilename')]
 weight_files=[f for f in files if re.search(r'\.(safetensors|gguf|bin|pth|pt|ckpt|onnx|h5)$',f,re.I) and not re.search(r'(optimizer|training_args|rng_state|tokenizer|scheduler|vocab)',f,re.I)]
 adapter_only=bool(weight_files) and all('adapter' in f.lower() for f in weight_files)
 card=j.get('cardData') if isinstance(j.get('cardData'),dict) else {}
 m={'requested_repo_id':rid,'api_url':u,'retrieved_utc':dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),'http_status':status,'response_sha256':sha(b),'resolved_repo_id':j.get('id',''),'revision_sha':j.get('sha',''),'created_at':j.get('createdAt',''),'last_modified':j.get('lastModified',''),'gated':j.get('gated',''),'private':j.get('private',''),'pipeline_tag':j.get('pipeline_tag',''),'license':card.get('license',''),'license_name':card.get('license_name',''),'license_link':card.get('license_link',''),'weight_like_file_count':len(weight_files),'weight_file_examples':weight_files[:3],'adapter_only':adapter_only,'file_count':len(files)}
 raw.write_bytes(gzip.compress(b,mtime=0));receipt.write_text(json.dumps(m,ensure_ascii=False)+'\n');return m
def table(name,rows,fields=None):
 s=io.StringIO(newline='');w=csv.DictWriter(s,fields or list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
 b=gzip.compress(s.getvalue().encode(),mtime=0);(OUT/name).write_bytes(b);return {'file':name,'rows':len(rows),'sha256':sha(b),'bytes':len(b)}
def main():
 rows=read(SRC);assert len(rows)==890
 assoc=index(rows);print('unique direct repo IDs',len(assoc),'candidate associations',sum(map(len,assoc.values())),flush=True)
 if len(sys.argv)>2:
  lo,hi=map(int,sys.argv[2:4])
  with ThreadPoolExecutor(max_workers=7) as ex:
   for m in ex.map(request,list(assoc)[lo:hi]):print(m['requested_repo_id'],m['http_status'],m['weight_like_file_count'],m['created_at'],flush=True)
  return
 meta={rid:request(rid) for rid in assoc}
 # Keep every Epoch AI row; distinguish candidates from evidence-checked repository metadata.
 by_row=defaultdict(list)
 for rid,ids in assoc.items():
  for i in ids:by_row[i].append(rid)
 evidence=[];candidates=[]
 for i,r in enumerate(rows,1):
  us=urls(r['Link']);rr=by_row.get(i,[])
  candidates.append({'source_row':i,'model':r['Model'].strip(),'organization':r['Organization'].strip(),'publication_date_epoch':r['Publication date'],'accessibility_epoch':r['Model accessibility'],'open_weights_epoch':r['Open model weights?'],'base_model_epoch':r['Base model'],'foundation_model_epoch':r['Foundation model'],'source_urls_json':json.dumps(us,ensure_ascii=False),'direct_hf_repo_count':len(rr),'evidence_status':'repository_metadata_checked' if rr else 'source_link_present_unverified' if us else 'missing_source_link'})
  for rid in rr:
   x=meta[rid]
   date=x['created_at'][:10] if x['created_at'] else ''
   offset=(dt.date.fromisoformat(date)-dt.date.fromisoformat(r['Publication date'])).days if date else ''
   evidence.append({'source_row':i,'model':r['Model'].strip(),'organization':r['Organization'].strip(),'publication_date_epoch':r['Publication date'],'accessibility_epoch':r['Model accessibility'],'hf_requested_repo_id':rid,'http_status':x['http_status'],'hf_created_at':x['created_at'],'creation_minus_publication_days':offset,'revision_sha':x['revision_sha'],'gated':x['gated'],'weight_like_file_count':x['weight_like_file_count'],'adapter_only':x['adapter_only'],'license':x['license'],'date_status':'repo_creation_not_release_date' if date else 'no_repo_creation_date'})
 metadata=[{**x,'weight_file_examples':json.dumps(x['weight_file_examples'],ensure_ascii=False)} for x in meta.values()]
 outputs=[table('epoch_candidate_ledger.csv.gz',candidates),table('hf_repo_metadata.csv.gz',metadata),table('hf_candidate_associations.csv.gz',evidence)]
 date_ok=[x for x in evidence if x['creation_minus_publication_days']!='']
 checked=[x for x in metadata if x['http_status']==200]
 report={'source':'Epoch AI Collection 03, selected language-domain model candidates; Hugging Face model API direct links only','candidate_source_sha256':sha(SRC.read_bytes()),'candidate_rows':len(rows),'candidate_distinct_model_org_date_keys':len({(r['Model'].strip(),r['Organization'].strip(),r['Publication date']) for r in rows}),'candidate_accessibility_counts':dict(Counter(r['Model accessibility'] for r in rows)),'unique_direct_hf_repo_ids':len(assoc),'candidate_rows_with_direct_hf_repo':sum(bool(v) for v in by_row.values()),'associations':len(evidence),'http_status_counts':dict(Counter(str(x['http_status']) for x in metadata)),'repos_weight_like_file_present':sum(x['weight_like_file_count']>0 for x in checked),'repos_adapter_only':sum(x['adapter_only'] for x in checked),'repos_gated':sum(x['gated'] not in (False,'',None,'false') for x in checked),'association_creation_date_equal_epoch':sum(x['creation_minus_publication_days']==0 for x in date_ok),'association_creation_date_earlier':sum(x['creation_minus_publication_days']<0 for x in date_ok),'association_creation_date_later':sum(x['creation_minus_publication_days']>0 for x in date_ok),'source_link_missing':sum(not urls(r['Link']) for r in rows),'outputs':outputs,'limits':'Primary repository metadata is observed at retrieval; repository creation and current weight-like files do not establish the first publication time, public visibility on publication date, exact model equivalence, or unrestricted licensing. Direct links may be shared across variants. Never promote automatically to confirmed event ledger.'}
 (OUT/'manifest.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
