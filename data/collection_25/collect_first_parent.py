"""Recover historical catalogue states on the current upstream main first-parent chain.
Pinned graph head; committer timestamps are not observed push or tariff-effective times.
Usage: python3 data/collection_25/collect_first_parent.py CACHE [LO HI]
Raw API/JSON/graph bytes stay in CACHE; no upstream code executed.
"""
import csv,gzip,io,json,hashlib,datetime as dt,sys,importlib.util,collections,math
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
CACHE=Path(sys.argv[1]).resolve()
D=dt.date.fromisoformat;UTC=dt.timezone.utc
HEAD='1b47d9144bc67f860599ef06f625506da8039ed3'
GRAPH_SHA='6cc565bf8e17dd6263780696a14d99c493619777fa55a79f95b7014144234b9b'
def sha(b):return hashlib.sha256(b).hexdigest()
spec=importlib.util.spec_from_file_location('cp05',ROOT/'data/collection_05/collect_weekly_litellm.py')
cp=importlib.util.module_from_spec(spec);spec.loader.exec_module(cp)
# cp05 imports argv[1] as its CACHE. Reuse existing CP05/23 raw files if SHA matches,
# but write newly collected raw files into the independent first-parent cache.
assert cp.CACHE==CACHE
graph=(CACHE/'first_parent_graph.txt').read_bytes();assert sha(graph)==GRAPH_SHA
G=[x.split() for x in graph.decode().splitlines()]
assert len(G)==20546 and G[0][0]==HEAD
assert all(a[2]==b[0] and int(a[1])>=int(b[1]) for a,b in zip(G,G[1:]))
assert int(G[-1][1])<dt.datetime(2024,6,2,tzinfo=UTC).timestamp()
fp={r[0] for r in G}
old=json.loads(gzip.decompress((ROOT/'data/collection_05/weekly_snapshot_manifest.json.gz').read_bytes()))
assert len(old)==131
infos=[]
for m in old:
 cutoff=dt.datetime.fromisoformat(m['cutoff_utc'].replace('Z','+00:00')).timestamp()
 v=next(x for x in G if int(x[1])<=cutoff)
 at=dt.datetime.fromtimestamp(int(v[1]),UTC).isoformat().replace('+00:00','Z')
 infos.append({'week_ending_utc':m['week_ending_utc'],'cutoff_utc':m['cutoff_utc'],'source_commit':v[0],'catalog_commit_at':at,'legacy_source_commit':m['source_commit'],'legacy_catalog_commit_at':m['catalog_commit_at'],'legacy_commit_on_first_parent':m['source_commit'] in fp,'legacy_payload_sha256':m['normalized_payload_sha256']})
def retrieve(info):
 id=info['source_commit'];r=CACHE/'raw'
 for p in [CACHE.parent/'weekly_cache/raw',CACHE.parent/'litellm_raw']:
  for suff in ('.json.gz','.LICENSE'):
   f=r/(id+suff)
   if not f.exists() and (p/f.name).exists():f.write_bytes((p/f.name).read_bytes())
 m,rows,lic=cp.get_snapshot(info)
 assert any(lic==p.read_bytes() for p in (ROOT/'data/collection_05').glob('litellm_license_*.txt')),'unexpected upstream license'
 return m,rows
if len(sys.argv)>2:
 lo,hi=map(int,sys.argv[2:4])
 with ThreadPoolExecutor(max_workers=6) as ex:
  for m,r in ex.map(retrieve,infos[lo:hi]):print(m['week_ending_utc'],m['source_commit'][:10],len(r),flush=True)
else:
 assert all((CACHE/'raw'/(i['source_commit']+s)).exists() for i in infos for s in ('.json.gz','.LICENSE'))
 snap=[retrieve(i) for i in infos];active={};runs=[];recon=[{} for i in infos]
 for j,(m,rs) in enumerate(snap):
  cur={r['model_key']:tuple(r[k] for k in cp.FIELDS) for r in rs};assert len(cur)==len(rs)
  for k,(a,v) in list(active.items()):
   if cur.get(k)!=v:runs.append((a,j-1,*v));del active[k]
  for k,v in cur.items():
   if k not in active:active[k]=(j,v)
 for a,v in active.values():runs.append((a,len(infos)-1,*v))
 runs.sort(key=lambda r:(r[0],r[2],r[1]))
 out=[]
 for a,b,*v in runs:
  out.append(dict(zip(['first_week_ending','last_week_ending']+cp.FIELDS,[infos[a]['week_ending_utc'],infos[b]['week_ending_utc'],*v])))
  for j in range(a,b+1):assert v[0] not in recon[j];recon[j][v[0]]=tuple(v)
 assert all(x=={r['model_key']:tuple(r[k] for k in cp.FIELDS) for r in rs} for x,(_,rs) in zip(recon,snap))
 def write(n,b,rows):
  (OUT/n).write_bytes(b);return {'file':n,'bytes':len(b),'sha256':sha(b),'rows':rows}
 outputs=[]
 for y in ('2024','2025','2026'):
  rs=[r for r in out if r['first_week_ending'].startswith(y)]
  outputs.append(write('first_parent_price_runs_'+y+'.csv.gz',gzip.compress(cp.csv_bytes(rs,list(out[0])),mtime=0),len(rs)))
 manifests=[m for m,r in snap]
 outputs.append(write('first_parent_snapshot_manifest.json.gz',gzip.compress((json.dumps(manifests,indent=2)+'\n').encode(),mtime=0),len(manifests)))
 # Compact proof of the cutoff boundary for each week; graph itself in cache.
 boundary=[]
 for i in infos:
  j=next(k for k,r in enumerate(G) if r[0]==i['source_commit'])
  assert j>0
  boundary.append({'week_ending':i['week_ending_utc'],'cutoff_utc':i['cutoff_utc'],'selected_commit':G[j][0],'selected_commit_epoch_utc':G[j][1],'next_newer_first_parent_commit':G[j-1][0],'next_newer_epoch_utc':G[j-1][1],'selected_graph_row':j+1})
 outputs.append(write('first_parent_cutoff_boundaries.csv',cp.csv_bytes(boundary,list(boundary[0])),len(boundary)))
 m={'upstream_repo':'https://github.com/BerriAI/litellm','upstream_ref_at_fetch':'refs/heads/main','pinned_head':HEAD,'first_parent_graph_sha256':GRAPH_SHA,'graph_rows':len(G),'graph_oldest_committer_utc':dt.datetime.fromtimestamp(int(G[-1][1]),UTC).isoformat(),'shallow_boundary_before_first_cutoff':True,'weekly_dates':len(infos),'expanded_rows':sum(map(len,recon)),'runs':len(runs),'legacy_selected_on_first_parent':sum(x['legacy_commit_on_first_parent'] for x in infos),'same_selected_commit':sum(x['source_commit']==x['legacy_source_commit'] for x in infos),'same_normalized_payload':sum(x['normalized_payload_sha256']==x['legacy_payload_sha256'] for x in manifests),'legacy_snapshot_manifest_sha256':sha((ROOT/'data/collection_05/weekly_snapshot_manifest.json.gz').read_bytes()),'outputs':outputs,'limits':'Current pinned main ancestry reconstructed by committer time, not proof of historical ref state, push/deployment/price-effective time. Shallow graph starts before window. Main history can be rewritten, so pin exact head and raw graph. Raw source data cached locally, MIT licenses as CP05. CP05/23 outputs unchanged.'}
 (OUT/'acquisition_manifest.json').write_text(json.dumps(m,indent=2)+'\n');print(json.dumps(m,indent=2))
