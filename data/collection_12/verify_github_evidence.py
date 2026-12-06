"""Check source joins, immutable commit identifiers and frozen tables."""
import csv,gzip,hashlib,io,json,re,collections
from pathlib import Path
p=Path(__file__).resolve().parent;root=p.parents[1];m=json.loads((p/'manifest.json').read_text());data={}
for f in m['outputs']:
 b=(p/f['file']).read_bytes();assert hashlib.sha256(b).hexdigest()==f['sha256']
 r=list(csv.DictReader(io.StringIO(gzip.decompress(b).decode())));assert len(r)==f['rows'];data[f['file']]=r
repos={r['requested_repo']:r for r in data['github_repo_metadata.csv.gz']}
assert len(repos)==17 and all(x['repo_status']=='200' and x['readme_status']=='200' and re.fullmatch(r'[0-9a-f]{40}',x['head_sha']) for x in repos.values())
a=data['github_candidate_associations.csv.gz'];assert len(a)==27 and len({x['source_row'] for x in a})==27
c={r['source_row']:r for r in csv.DictReader(gzip.open(root/'data/collection_06/epoch_candidate_ledger.csv.gz','rt'))}
for x in a:
 assert x['source_url'] in json.loads(c[x['source_row']]['source_urls_json'])
 assert x['head_sha']==repos[x['requested_repo']]['head_sha']
d=data['github_readme_date_candidates.csv.gz'];assert len(d)==34
for x in d:
 assert x['head_sha']==repos[x['requested_repo']]['head_sha'] and x['source_url']==repos[x['requested_repo']]['readme_url']
print('PASS 17 repositories, 27 candidate associations and 34 date mentions')
