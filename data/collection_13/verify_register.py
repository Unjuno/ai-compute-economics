"""Validate frozen reviewed events, coverage queue and source joins."""
import csv,gzip,hashlib,io,json,datetime as dt,collections
from pathlib import Path
p=Path(__file__).resolve().parent;root=p.parents[1];m=json.loads((p/'manifest.json').read_text())
d={}
for f in m['outputs']:
 b=(p/f['file']).read_bytes();assert hashlib.sha256(b).hexdigest()==f['sha256']
 if f['file'].endswith('.gz'):b=gzip.decompress(b)
 rows=list(csv.DictReader(io.StringIO(b.decode())));assert len(rows)==f['rows'];d[f['file']]=rows
q=d['candidate_coverage_queue.csv.gz'];r=d['reviewed_event_evidence.csv']
assert len(q)==890==len({x['source_row'] for x in q})
assert sum(x['primary_retrieval']=='True' for x in q)==726
assert dict(collections.Counter(x['review_queue_state'] for x in q))==m['queue_states']
assert len(r)==20==len({x['event_id'] for x in r})
assert dict(collections.Counter(x['event_kind'] for x in r))==m['new_event_kind_counts']
receipts={x['source_url']:x['raw_sha256'] for x in csv.DictReader(gzip.open(root/'data/collection_11/announcement_page_receipts.csv.gz','rt'))}
receipts.update({x['readme_url']:x['readme_sha256'] for x in csv.DictReader(gzip.open(root/'data/collection_12/github_repo_metadata.csv.gz','rt'))})
ids={x['source_row'] for x in q}
for x in r:
 dt.date.fromisoformat(x['event_date']);assert set(x['source_row_ids'].split(';'))<=ids
 if x['date_basis']=='official_web_source_review':assert x['supporting_source_url'] in receipts and not x['source_sha256']
 else:assert receipts[x['source_url']]==x['source_sha256']
print('PASS: 890 queue rows, 726 retrievals, 20 reviewed records, dates and source hashes')
