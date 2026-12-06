"""Validate alternate source review and coverage accounting."""
from pathlib import Path
import csv,gzip,json,io,hashlib,datetime as dt,collections
p=Path(__file__).resolve().parent;m=json.loads((p/'manifest.json').read_text());data={}
for f in m['outputs']:
 b=(p/f['file']).read_bytes();assert hashlib.sha256(b).hexdigest()==f['sha256']
 if f['file'].endswith('.gz'):b=gzip.decompress(b)
 r=list(csv.DictReader(io.StringIO(b.decode())));assert len(r)==f['rows'];data[f['file']]=r
r=data['alternate_source_evidence.csv'];q=data['candidate_review_queue.csv.gz']
assert len(r)==30==len({x['event_id'] for x in r})
assert len(q)==890==len({x['source_row'] for x in q})
assert dict(collections.Counter(x['disposition'] for x in r))==m['disposition_counts']
assert all(dt.date.fromisoformat(x['event_date']) and x['source_url'].startswith('https://') and x['raw_body_archived']=='False' for x in r)
ids={x['source_row'] for x in q}; assert all(set(x['candidate_ids'].split(';'))<=ids for x in r)
a={x['source_row'] for x in q if x['primary_retrieval']=='True'};b={x['source_row'] for x in q if x['alternate_primary_source_review']=='True'}
assert len(a)==726 and len(b)==48 and len(b-a)==39 and len(a|b)==765
assert m['remaining_without_retrieval_or_online_review']==125
assert sum(x['disposition']=='add_open' for x in r)==12
assert sum(x['disposition']=='add_api' for x in r)==8
print('PASS: 30 reviews, 890 candidate rows, 39 new online-reviewed candidates, 20 event additions')
