"""Verify frozen weekly data, source selection, and every normalized snapshot hash."""
from pathlib import Path
import csv,gzip,io,json,hashlib,datetime as dt,collections
p=Path(__file__).resolve().parent
m=json.loads((p/'manifest.json').read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()
def checked(name,expected):
 b=(p/name).read_bytes();assert sha(b)==expected,name;return gzip.decompress(b)
def rows(b):return list(csv.DictReader(io.StringIO(b.decode())))
c=rows(checked('file_commit_history.csv.gz',m['file_commit_history_sha256']))
w=json.loads(checked('weekly_snapshot_manifest.json.gz',m['snapshot_manifest_sha256']))
assert len(c)==m['commit_listing_unique_commits']==2933 and len({x['sha'] for x in c})==2933
assert len(w)==m['weeks']==131
assert [x['week_ending_utc'] for x in w]==[(dt.date(2024,6,2)+dt.timedelta(days=7*i)).isoformat() for i in range(131)]
for x in w:
 selected=next(r for r in c if r['committer_at']<=x['cutoff_utc'])
 assert (selected['sha'],selected['committer_at'])==(x['source_commit'],x['catalog_commit_at'])
 assert sha((p/('litellm_license_'+x['license_sha256']+'.txt')).read_bytes())==x['license_sha256']
fields=['model_key','provider','mode','input_usd_per_million_tokens','output_usd_per_million_tokens','price_status']
pos={x['week_ending_utc']:i for i,x in enumerate(w)};recon=[{} for _ in w];count=0
for part in m['parts']:
 r=rows(checked(part['file'],part['sha256']));assert len(r)==part['rows'];count+=len(r)
 for x in r:
  a,b=pos[x['first_week_ending']],pos[x['last_week_ending']]
  assert a<=b
  for i in range(a,b+1):
   assert x['model_key'] not in recon[i]
   recon[i][x['model_key']]={k:x[k] for k in fields}
assert count==m['price_run_rows']==6597
assert sum(map(len,recon))==m['expanded_model_week_rows']==177805
for x,re in zip(w,recon):
 assert len(re)==x['rows']
 s=io.StringIO(newline='');wr=csv.DictWriter(s,fields,lineterminator='\n');wr.writeheader();wr.writerows(re[k] for k in sorted(re))
 assert sha(s.getvalue().encode())==x['normalized_payload_sha256'],x['week_ending_utc']
print('PASS 2933 commit records; 131 weekly snapshot hashes; 177805 model-week rows; all run keys and licenses')
