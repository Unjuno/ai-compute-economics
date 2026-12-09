"""Independent structural and optional original-lease-receipt validation."""
import csv,gzip,json,hashlib,argparse,collections
from pathlib import Path
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1]
ap=argparse.ArgumentParser();ap.add_argument('--cache-root',type=Path);args=ap.parse_args()
sha=lambda b:hashlib.sha256(b).hexdigest()
def read(n):
 p=ROOT/n;return list(csv.DictReader(gzip.open(p,'rt') if p.suffix=='.gz' else p.open()))
def loc(n):return read('data/collection_33/'+n)
m=json.loads((OUT/'manifest.json').read_text())
for n,h in m['input_hashes'].items():assert sha((ROOT/n).read_bytes())==h
for x in m['outputs']:
 p=OUT/x['file'];assert sha(p.read_bytes())==x['sha256'] and len(loc(x['file']))==x['rows'] and p.stat().st_size==x['bytes']
old={r['event_id']:r for r in read('data/collection_21/harmonized_event_register.csv.gz')}
new={r['event_id']:r for r in loc('supplemental_events.csv')};e={r['event_id']:r for r in loc('final_event_register.csv.gz')}
assert len(old)==289 and len(new)==3 and not old.keys()&new.keys() and e==old|new
assert collections.Counter(r['broad_role'] for r in e.values())==m['broad_role_counts']
assert collections.Counter(r['core_role'] for r in e.values())==m['core_role_counts']
a={r['source_row']:r for r in read('data/collection_16/candidate_review_queue.csv.gz')}
c={r['source_row']:r for r in read('data/collection_20/access_candidate_context_queue.csv.gz')}
q=loc('candidate_context_audit.csv.gz');assert len(q)==890 and len({r['source_row'] for r in q})==890
n=0;g=0
for r in q:
 k=r['source_row'];assert r['model']==a[k]['model']
 flags=[a[k]['primary_retrieval']=='True',a[k]['alternate_primary_source_review']=='True',c.get(k,{}).get('context_reviewed_in_18_or_20')=='True',bool(r['cp33_new_exact_source_context'])]
 for f,v in zip(('cp16_primary_retrieval','cp16_alternate_review','cp18_or20_service_family_context'),flags):assert (r[f]=='True')==v
 assert (r['any_tracked_context']=='True')==any(flags)
 assert r['exact_release_population_verified']=='False'
 if flags[-1]:assert r['cp33_new_exact_source_context'] in new
 n+=any(flags);g+=k in c and any(flags)
assert n==789 and g==241
p=json.loads((OUT/'lease_probe.json').read_text())
assert len(p['sample'])==3 and p['verified_gpu_only_paid_hour_count']==0 and len(p['receipts'])==7
assert all(x['gpu_unit_values']==['0'] and not x['matched_gpu_paid_hour_verified'] for x in p['sample'])
if args.cache_root:
 for r in p['receipts']:
  b=gzip.decompress((args.cache_root/'lease33_cache'/(r['probe_id']+'.json.gz')).read_bytes());assert len(b)==r['bytes'] and sha(b)==r['raw_sha256'];j=json.loads(b)
  if r['probe_id'].startswith('deployment_'):
   def walk(x):
    if isinstance(x,dict):
     for k,v in x.items():
      if k=='gpu':yield v['units']['val']
      else:yield from walk(v)
    elif isinstance(x,list):
     for v in x:yield from walk(v)
   assert list(walk(j))==['0']
print('PASS: 292 lifecycle records (289 unchanged + 3); 890 candidates, 789 context-linked; 7 captured public responses, 3 zero-GPU probes; no verified paid GPU rate')
