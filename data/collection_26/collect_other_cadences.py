"""Extend CP25's pinned first-parent reconstruction to CP23 month-end/Friday cutoffs.
Use exactly the same graph and CP05 normalization. All raw bytes in shared cache.
Usage: python3 data/collection_26/collect_other_cadences.py CACHE [LO HI]
"""
import csv,gzip,io,json,hashlib,datetime as dt,sys,importlib.util
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
CACHE=Path(sys.argv[1]).resolve();UTC=dt.timezone.utc
sha=lambda b:hashlib.sha256(b).hexdigest()
m25=json.loads((ROOT/'data/collection_25/acquisition_manifest.json').read_text())
b=(CACHE/'first_parent_graph.txt').read_bytes();assert sha(b)==m25['first_parent_graph_sha256']
G=[x.split() for x in b.decode().splitlines()];assert len(G)==20546 and G[0][0]==m25['pinned_head']
assert all(a[2]==b[0] and int(a[1])>=int(b[1]) for a,b in zip(G,G[1:]))
FP={r[0] for r in G}
spec=importlib.util.spec_from_file_location('cp05',ROOT/'data/collection_05/collect_weekly_litellm.py')
cp=importlib.util.module_from_spec(spec);spec.loader.exec_module(cp);assert cp.CACHE==CACHE
monthly=json.loads((ROOT/'data/collection_03/litellm_monthly_manifest.json').read_text())
friday=json.loads(gzip.decompress((ROOT/'data/collection_23/friday_snapshot_manifest.json.gz').read_bytes()))
infos=[]
for label,rs in [('monthly_end',monthly),('weekly_friday',friday)]:
 for r in rs:
  cutoff=r['cutoff_utc'];t=dt.datetime.fromisoformat(cutoff.replace('Z','+00:00')).timestamp()
  j=next(i for i,v in enumerate(G) if int(v[1])<=t);assert j>0
  v=G[j];prior=r['commit'] if label=='monthly_end' else r['source_commit']
  infos.append({'frequency':label,'week_ending_utc':cutoff[:10],'cutoff_utc':cutoff,'source_commit':v[0],'catalog_commit_at':dt.datetime.fromtimestamp(int(v[1]),UTC).isoformat().replace('+00:00','Z'),'legacy_commit':prior,'legacy_on_first_parent':prior in FP,'legacy_raw_sha256':r['raw_sha256'],'next_newer_first_parent_commit':G[j-1][0],'next_newer_epoch_utc':int(G[j-1][1]),'selected_epoch_utc':int(v[1]),'selected_graph_row':j+1})
assert len(infos)==59
def get(i):
 id=i['source_commit'];r=CACHE/'raw'
 for p in (CACHE.parent/'weekly_cache/raw',CACHE.parent/'litellm_raw'):
  for suff in ('.json.gz','.LICENSE'):
   f=r/(id+suff)
   if not f.exists() and (p/f.name).exists():f.write_bytes((p/f.name).read_bytes())
 m,rows,lic=cp.get_snapshot(i)
 assert any(lic==p.read_bytes() for p in (ROOT/'data/collection_05').glob('litellm_license_*.txt'))
 return m,rows
if len(sys.argv)>2:
 lo,hi=map(int,sys.argv[2:4])
 # avoid two workers writing the same SHA.
 tasks=list({x['source_commit']:x for x in infos[lo:hi]}.values())
 with ThreadPoolExecutor(max_workers=6) as ex:
  for m,r in ex.map(get,tasks):print(m['frequency'],m['week_ending_utc'],m['source_commit'][:10],len(r),flush=True)
else:
 assert all((CACHE/'raw'/(i['source_commit']+s)).exists() for i in infos for s in ('.json.gz','.LICENSE'))
 snap=[get(i) for i in infos];outputs=[];summary={}
 def write(n,b,rows):
  (OUT/n).write_bytes(b);outputs.append({'file':n,'rows':rows,'bytes':len(b),'sha256':sha(b)})
 for label in ('monthly_end','weekly_friday'):
  selected=[(m,r) for m,r in snap if m['frequency']==label];dates=[m['week_ending_utc'] for m,r in selected]
  active={};runs=[];recon=[{} for _ in selected]
  for j,(m,rs) in enumerate(selected):
   cur={r['model_key']:tuple(r[k] for k in cp.FIELDS) for r in rs};assert len(cur)==len(rs)
   for k,(a,v) in list(active.items()):
    if cur.get(k)!=v:runs.append((a,j-1,*v));del active[k]
   for k,v in cur.items():
    if k not in active:active[k]=(j,v)
  for a,v in active.values():runs.append((a,len(selected)-1,*v))
  runs.sort(key=lambda r:(r[0],r[2],r[1]));rows=[]
  for a,b,*v in runs:
   rows.append(dict(zip(['first_date','last_date']+cp.FIELDS,[dates[a],dates[b],*v])))
   for j in range(a,b+1):assert v[0] not in recon[j];recon[j][v[0]]=tuple(v)
  assert all(x=={r['model_key']:tuple(r[k] for k in cp.FIELDS) for r in rs} for x,(_,rs) in zip(recon,selected))
  write(label+'_first_parent_runs.csv.gz',gzip.compress(cp.csv_bytes(rows,list(rows[0])),mtime=0),len(rows))
  summary[label]={'dates':len(selected),'expanded_rows':sum(map(len,recon)),'runs':len(rows),'legacy_selected_on_first_parent':sum(m['legacy_on_first_parent'] for m,r in selected),'same_selected_sha':sum(m['source_commit']==m['legacy_commit'] for m,r in selected)}
 write('other_cadence_snapshot_manifest.json.gz',gzip.compress((json.dumps([m for m,r in snap],indent=2)+'\n').encode(),mtime=0),59)
 m={'pinned_head':m25['pinned_head'],'graph_sha256':m25['first_parent_graph_sha256'],'summary':summary,'outputs':outputs,'limits':'Same pinned current-main first-parent committer-time reconstruction as CP25; not observed historical ref/push/deployment or tariff-effective time. Month-end and Friday labels separate. No extra TPI periods or future snapshots.'}
 (OUT/'acquisition_manifest.json').write_text(json.dumps(m,indent=2)+'\n');print(json.dumps(m,indent=2))
