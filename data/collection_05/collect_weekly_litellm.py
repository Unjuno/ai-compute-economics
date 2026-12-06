"""Collect UTC Sunday-as-of LiteLLM prices from frozen file-affecting commit history.

Python 3.11+, stdlib; uses the project's existing token normalization.
Usage: python3 data/collection_05/collect_weekly_litellm.py CACHE_DIR [START_INDEX END_INDEX]
Cache has commits_page_*.json from the commit API. With no indices, normalize all
snapshots and build a losslessly run-length-encoded panel after downloading.
Raw JSON and API responses stay in CACHE_DIR; no upstream code is executed.
"""
import csv,datetime as dt,hashlib,io,json,gzip,math,sys,urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO))
from src.pipeline import token_rows, numeric
OUT=Path(__file__).resolve().parent
CACHE=Path(sys.argv[1]).resolve()
RAW=CACHE/'raw'; RAW.mkdir(parents=True,exist_ok=True)
START=dt.date(2024,6,2); END=dt.date(2026,11,29)
def digest(b): return hashlib.sha256(b).hexdigest()
def fetch(url):
 for attempt in range(3):
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'AI Compute Economics public research collection'}),timeout=12) as f:return f.read()
  except Exception:
   if attempt==2:raise
def csv_bytes(rows,fields):
 s=io.StringIO(newline=''); w=csv.DictWriter(s,fields,lineterminator='\n');w.writeheader();w.writerows(rows);return s.getvalue().encode()
def collect_commits():
 frozen=OUT/'file_commit_history.csv.gz'
 if frozen.exists():
  rows=list(csv.DictReader(io.StringIO(gzip.decompress(frozen.read_bytes()).decode())))
  assert len(rows)==2933==len({x['sha'] for x in rows})
  return [{'sha':x['sha'],'commit':{'committer':{'date':x['committer_at']}}} for x in rows],None
 paths=sorted(CACHE.glob('commits_page_*.json'))
 if len(paths)!=30:raise ValueError('Expected 30 frozen API pages')
 pages=[json.loads(x.read_bytes()) for x in paths]; a=[c for page in pages for c in page]
 assert len(a)==2933==len({x['sha'] for x in a})
 # Preserve API traversal ordering on timestamp ties (the API month-end query
 # returns the first eligible commit in that ordering).
 a.sort(key=lambda c:c['commit']['committer']['date'],reverse=True)
 (OUT/'file_commit_history.csv.gz').write_bytes(gzip.compress(csv_bytes([{'sha':x['sha'],'committer_at':x['commit']['committer']['date']} for x in a],['sha','committer_at']),mtime=0))
 return a,paths
def pick(a):
 dates=[START+dt.timedelta(days=7*i) for i in range((END-START).days//7+1)]
 return [{'week_ending_utc':str(d),'cutoff_utc':str(d)+'T23:59:59Z','source_commit':c['sha'],'catalog_commit_at':c['commit']['committer']['date']} for d in dates for c in [next(x for x in a if x['commit']['committer']['date']<=str(d)+'T23:59:59Z')]]
def get_snapshot(info):
 sha=info['source_commit']; prefix=f'https://raw.githubusercontent.com/BerriAI/litellm/{sha}/'
 f=RAW/f'{sha}.json.gz'; l=RAW/f'{sha}.LICENSE'
 # Reuse month-end downloads where their pinned commit is identical.
 old=CACHE.parent/'litellm_raw'
 if f.exists(): b=gzip.decompress(f.read_bytes())
 elif (old/f.name).exists(): b=gzip.decompress((old/f.name).read_bytes())
 else: b=fetch(prefix+'model_prices_and_context_window.json')
 if l.exists(): lic=l.read_bytes()
 elif (old/l.name).exists():lic=(old/l.name).read_bytes()
 else: lic=fetch(prefix+'LICENSE')
 if not all(x in lic.decode('utf-8') for x in ['MIT License','Permission is hereby granted','Berri']):raise ValueError(f'{sha}: unexpected license')
 if not f.exists():f.write_bytes(gzip.compress(b,mtime=0))
 if not l.exists():l.write_bytes(lic)
 raw=json.loads(b); quarantine=[]
 for k,v in list(raw.items()):
  if isinstance(v,dict) and v.get('mode') in {'chat','completion'} and v.get('litellm_provider') and v.get('input_cost_per_token') is not None and v.get('output_cost_per_token') is not None:
   try:
    for field in ['input_cost_per_token','output_cost_per_token']:
     if not math.isfinite(numeric(v[field])*1_000_000):raise ValueError('overflow')
   except (ValueError,TypeError,OverflowError):
    quarantine.append({'model_key':k,'provider':v['litellm_provider'],'input_cost_per_token':v['input_cost_per_token'],'output_cost_per_token':v['output_cost_per_token'],'reason':'invalid_nonnegative_finite_tariff'})
    del raw[k]
 rows,excluded=token_rows(json.dumps(raw).encode(),sha,info['catalog_commit_at'])
 excluded['quarantined_invalid_tariff']=len(quarantine)
 normalized=csv_bytes([{k:r[k] for k in FIELDS} for r in rows],FIELDS)
 meta={**info,'normalized_payload_sha256':digest(normalized),'source_url':prefix+'model_prices_and_context_window.json','raw_sha256':digest(b),'license_sha256':digest(lic),'rows':len(rows),'excluded':excluded,'quarantine':quarantine}
 return meta,rows,lic
FIELDS=['model_key','provider','mode','input_usd_per_million_tokens','output_usd_per_million_tokens','price_status']
def payload(row):return tuple(row[k] for k in FIELDS)
def main():
 a,paths=collect_commits(); selected=pick(a)
 if len(sys.argv)>2:
  lo,hi=map(int,sys.argv[2:4]); batch=selected[lo:hi]
  def run(info):
   m,_,_=get_snapshot(info);return m['week_ending_utc'],m['source_commit'][:9],m['rows']
  with ThreadPoolExecutor(max_workers=10) as ex:
   for row in ex.map(run,batch):print(*row,flush=True)
  return
 # Finalization requires locally present exact bytes for every selected revision.
 assert all((RAW/f"{i['source_commit']}.json.gz").exists() and (RAW/f"{i['source_commit']}.LICENSE").exists() for i in selected)
 snapshots=[]; manifests=[]; active={}; intervals=[]; all_rows=0
 for i,info in enumerate(selected):
  m,rows,lic=get_snapshot(info); manifests.append(m)
  (OUT/f"litellm_license_{m['license_sha256']}.txt").write_bytes(lic)
  current={row['model_key']:payload(row) for row in rows}; assert len(current)==len(rows)
  snapshots.append(current); all_rows+=len(rows)
  for key,(start,v) in list(active.items()):
   if current.get(key)!=v:
    intervals.append((start,i-1,*v));del active[key]
  for key,v in current.items():
   if key not in active:active[key]=(i,v)
 for start,v in active.values():intervals.append((start,len(selected)-1,*v))
 intervals.sort(key=lambda v:(v[0],v[2],v[1]))
 fields=['first_week_ending','last_week_ending']+FIELDS
 out=[dict(zip(fields,[selected[a]['week_ending_utc'],selected[b]['week_ending_utc'],*v])) for a,b,*v in intervals]
 # Full, independent expansion against each actually downloaded snapshot.
 positions={i['week_ending_utc']:j for j,i in enumerate(selected)}; recon=[{} for _ in selected]
 for r in out:
  for i in range(positions[r['first_week_ending']],positions[r['last_week_ending']]+1):
   assert r['model_key'] not in recon[i];recon[i][r['model_key']]=payload(r)
 assert all(x==y for x,y in zip(snapshots,recon))
 assert all_rows==sum(map(len,recon))
 # Partition by interval starting year; no truncation across year boundaries.
 parts=[]
 for year in ('2024','2025','2026'):
  rows=[r for r in out if r['first_week_ending'].startswith(year)]
  z=gzip.compress(csv_bytes(rows,fields),mtime=0)
  f=OUT/f'weekly_price_runs_{year}.csv.gz';f.write_bytes(z)
  parts.append({'file':f.name,'sha256':digest(z),'rows':len(rows),'bytes':len(z)})
 # Record every frozen API page and exact snapshot commit; raw JSON retained locally.
 (OUT/'weekly_snapshot_manifest.json.gz').write_bytes(gzip.compress((json.dumps(manifests,indent=2)+'\n').encode(),mtime=0))
 month_manifest=json.loads((REPO/'data/collection_03/litellm_monthly_manifest.json').read_text())
 matched=sum(next(c for c in a if c['commit']['committer']['date']<=m['cutoff_utc'])['sha']==m['commit'] for m in month_manifest)
 summary={'source':'LiteLLM catalog (MIT, exact notices included)','source_history':'GitHub path-filtered commit listing, 2024-05-25 through 2026-11-30 UTC; not first-parent history or tariff effective date','commit_listing_pages':30,'commit_listing_unique_commits':len(a),'commit_listing_page_sha256':({p.name:digest(p.read_bytes()) for p in paths} if paths is not None else json.loads((OUT/'manifest.json').read_text())['commit_listing_page_sha256']),'file_commit_history_sha256':digest((OUT/'file_commit_history.csv.gz').read_bytes()),'first_week_ending':selected[0]['week_ending_utc'],'last_week_ending':selected[-1]['week_ending_utc'],'weeks':len(selected),'unique_snapshot_commits':len({x['source_commit'] for x in selected}),'expanded_model_week_rows':all_rows,'price_run_rows':len(out),'distinct_model_keys':len({r['model_key'] for r in out}),'distinct_provider_labels':len({r['provider'] for r in out}),'month_end_commit_matches':matched,'month_end_commit_checks':len(month_manifest),'snapshot_manifest_sha256':digest((OUT/'weekly_snapshot_manifest.json.gz').read_bytes()),'parts':parts,'verification':'Expanded all runs and compared all fields for every model/week to the downloaded normalized snapshots; exact equality.'}
 (OUT/'manifest.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
