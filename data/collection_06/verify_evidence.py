"""Verify frozen candidate ledger and metadata joins, not historical release dates."""
from pathlib import Path
import csv,gzip,io,json,hashlib,collections
p=Path(__file__).resolve().parent
m=json.loads((p/'manifest.json').read_text())
data={}
for x in m['outputs']:
 b=(p/x['file']).read_bytes();assert hashlib.sha256(b).hexdigest()==x['sha256']
 rows=list(csv.DictReader(io.StringIO(gzip.decompress(b).decode())))
 assert len(rows)==x['rows'];data[x['file']]=rows
c={r['source_row']:r for r in data['epoch_candidate_ledger.csv.gz']}
h={r['requested_repo_id']:r for r in data['hf_repo_metadata.csv.gz']}
a=data['hf_candidate_associations.csv.gz']
assert len(c)==890 and len(h)==102 and len(a)==106
counts=collections.Counter(x['source_row'] for x in a)
assert len(counts)==m['candidate_rows_with_direct_hf_repo']==106
for key,r in c.items():assert int(r['direct_hf_repo_count'])==counts[key]
assert all(x['hf_requested_repo_id'] in h and x['source_row'] in c for x in a)
assert all(x['revision_sha']==h[x['hf_requested_repo_id']]['revision_sha'] for x in a)
assert all(x['http_status']=='200' and int(x['weight_like_file_count'])>0 for x in h.values())
d=collections.Counter('equal' if int(x['creation_minus_publication_days'])==0 else 'earlier' if int(x['creation_minus_publication_days'])<0 else 'later' for x in a)
assert d=={'equal':21,'earlier':68,'later':17}
print('PASS: 890 candidate rows, 102 direct repository records, 106 associations; date offsets and evidence joins')
