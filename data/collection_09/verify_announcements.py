"""Check retrieval records and publication-metadata joins, not actual release dates."""
import csv,gzip,json,io,hashlib,collections
from pathlib import Path
p=Path(__file__).resolve().parent;m=json.loads((p/'manifest.json').read_text())
data={}
for x in m['outputs']:
 b=(p/x['file']).read_bytes();assert hashlib.sha256(b).hexdigest()==x['sha256']
 r=list(csv.DictReader(io.StringIO(gzip.decompress(b).decode())));assert len(r)==x['rows'];data[x['file']]=r
r={x['source_url']:x for x in data['announcement_page_receipts.csv.gz']}
d=data['announcement_date_metadata.csv.gz'];a=data['announcement_model_associations.csv.gz']
assert len(r)==m['attempted_urls']==245
assert dict(collections.Counter(x['status'] for x in r.values()))==m['status_counts']
assert all(x['source_url'] in r and r[x['source_url']]['status']=='200' for x in d)
assert len(a)==339 and len({x['source_url'] for x in a})==248
date=collections.defaultdict(set)
for x in d:
 if x['date_evidence_type']=='explicit_published_metadata':date[x['source_url']].add(x['calendar_date'])
for x in a:
 url=x['source_url'];assert x['retrieval_status']==r.get(url,{}).get('status','not_attempted')
 assert json.loads(x['published_metadata_dates_json'])==sorted(date[url])
assert len({x['source_row'] for x in a if x['retrieval_status']=='200'})==302
assert len({x['source_row'] for x in a if x['date_status']=='one_published_date'})==164
base=p.parents[1]/'data/collection_06/epoch_candidate_ledger.csv.gz'
c={x['source_row']:x for x in csv.DictReader(gzip.open(base,'rt'))}
assert all(x['source_url'] in json.loads(c[x['source_row']]['source_urls_json']) for x in a)
print('PASS: 245 page receipts, 499 date fields, 339 associations; 164 candidate rows with one published metadata date')
