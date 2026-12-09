"""Reconstruct Friday UTC catalogue states to align with public TPI date labels.
Uses frozen CP05 path-filtered commit history and the project's existing normalization.
No TPI raw prices copied; no provider-effective timestamp inferred.
Usage: python3 data/collection_23/collect_friday_catalog.py WEEKLY_CACHE
"""
from pathlib import Path
import csv,gzip,io,json,datetime as dt,hashlib,sys,importlib.util
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
cache=Path(sys.argv[1]).resolve()
spec=importlib.util.spec_from_file_location('cp05',ROOT/'data/collection_05/collect_weekly_litellm.py')
cp=importlib.util.module_from_spec(spec);spec.loader.exec_module(cp)
assert cp.CACHE==cache
hist=list(csv.DictReader(gzip.open(ROOT/'data/collection_05/file_commit_history.csv.gz','rt')))
assert len(hist)==2933 and all(a['committer_at']>=b['committer_at'] for a,b in zip(hist,hist[1:]))
dates=[dt.date(2026,5,15)+dt.timedelta(days=7*i) for i in range(29)]
assert dates[-1]==dt.date(2026,11,27)
infos=[]
for d in dates:
 cutoff=str(d)+'T23:59:59Z';c=next(x for x in hist if x['committer_at']<=cutoff)
 infos.append({'week_ending_utc':str(d),'cutoff_utc':cutoff,'source_commit':c['sha'],'catalog_commit_at':c['committer_at']})
def get(info):
 m,rows,lic=cp.get_snapshot(info)
 assert any(lic==p.read_bytes() for p in (ROOT/'data/collection_05').glob('litellm_license_*.txt')), 'new license requires review'
 return m,rows
with ThreadPoolExecutor(max_workers=8) as pool:
 snapshots=list(pool.map(get,infos))
fields=cp.FIELDS;active={};runs=[]
for i,(meta,rs) in enumerate(snapshots):
 cur={r['model_key']:tuple(r[k] for k in fields) for r in rs};assert len(cur)==len(rs)
 for k,(start,v) in list(active.items()):
  if cur.get(k)!=v:runs.append((start,i-1,*v));del active[k]
 for k,v in cur.items():
  if k not in active:active[k]=(i,v)
for start,v in active.values():runs.append((start,len(dates)-1,*v))
runs.sort(key=lambda r:(r[0],r[2],r[1]))
recon=[{} for d in dates]
out=[]
for a,b,*v in runs:
 out.append(dict(zip(['first_friday','last_friday']+fields,[str(dates[a]),str(dates[b]),*v])))
 for i in range(a,b+1):
  assert v[0] not in recon[i];recon[i][v[0]]=tuple(v)
for d,(_,rs) in zip(recon,snapshots):assert d=={r['model_key']:tuple(r[k] for k in fields) for r in rs}
def save(n,b):
 p=OUT/n;p.write_bytes(b);return {'file':n,'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}
outputs=[save('friday_price_runs.csv.gz',gzip.compress(cp.csv_bytes(out,list(out[0])),mtime=0)),save('friday_snapshot_manifest.json.gz',gzip.compress((json.dumps([m for m,r in snapshots],indent=2)+'\n').encode(),mtime=0))]
m={'dates':29,'first':str(dates[0]),'last':str(dates[-1]),'normalized_model_date_rows':sum(map(len,recon)),'runs':len(runs),'distinct_commits':len({i['source_commit'] for i in infos}),'history_sha256':hashlib.sha256((ROOT/'data/collection_05/file_commit_history.csv.gz').read_bytes()).hexdigest(),'outputs':outputs,'limits':'Friday UTC end-of-day catalogue revision, not tariff-effective time. TPI Friday labels do not establish intra-day synchrony. December 4 outside frozen history; excluded. MIT license notices in CP05.'}
(OUT/'friday_manifest.json').write_text(json.dumps(m,indent=2)+'\n');print(json.dumps(m,indent=2))
