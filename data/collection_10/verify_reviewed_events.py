"""Verify reviewed evidence joins, event uniqueness and the frozen manifest."""
from pathlib import Path
import csv,gzip,json,hashlib,collections,datetime as dt
p=Path(__file__).resolve().parent;root=p.parents[1]
m=json.loads((p/'manifest.json').read_text())
b=(p/'reviewed_event_evidence.csv').read_bytes()
assert hashlib.sha256(b).hexdigest()==m['sha256']
r=list(csv.DictReader(b.decode().splitlines()))
assert len(r)==42==len({x['event_id'] for x in r})
assert dict(collections.Counter(x['event_kind'] for x in r))==m['event_kind_counts']
receipts={}
for f in ('data/collection_09/announcement_page_receipts.csv.gz','data/collection_07/card_receipts.csv.gz'):
 for x in csv.DictReader(gzip.open(root/f,'rt')):
  receipts[x['source_url']]=x
candidate_ids={x['source_row'] for x in csv.DictReader(gzip.open(root/'data/collection_06/epoch_candidate_ledger.csv.gz','rt'))}
for x in r:
 assert dt.date.fromisoformat(x['event_date'])
 assert x['source_sha256']==receipts[x['source_url']]['raw_sha256']
 assert x['source_row_ids'] and set(x['source_row_ids'].split(';'))<=candidate_ids
assert sum(x['event_kind'] in {'open_weights_available','model_card_reported_release'} for x in r)==22
assert sum(x['event_kind'] not in {'open_weights_available','model_card_reported_release'} for x in r)==20
print('PASS: 42 distinct reviewed records; all source hashes, dates and candidate IDs resolve')
