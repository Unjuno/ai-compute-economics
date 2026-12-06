"""Verify frozen paper records and candidate association joins."""
from pathlib import Path
import csv,gzip,io,json,hashlib,collections,datetime as dt
p=Path(__file__).resolve().parent;m=json.loads((p/'manifest.json').read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()
candidate=p.parents[1]/'data/collection_06/epoch_candidate_ledger.csv.gz'
assert sha(candidate.read_bytes())==m['candidate_source_sha256']
data={}
for f in m['outputs']:
 b=(p/f['file']).read_bytes();assert sha(b)==f['sha256']
 r=list(csv.DictReader(io.StringIO(gzip.decompress(b).decode())));assert len(r)==f['rows'];data[f['file']]=r
papers={r['arxiv_id']:r for r in data['arxiv_paper_metadata.csv.gz']}
a=data['arxiv_model_associations.csv.gz'];assert len(papers)==151 and len(a)==246 and len({x['source_row'] for x in a})==245
rows={r['source_row']:r for r in csv.DictReader(gzip.open(candidate,'rt'))}
for x in a:
 r=rows[x['source_row']];paper=papers[x['arxiv_id']]
 assert x['source_url'] in json.loads(r['source_urls_json']) and x['epoch_publication_date']==r['publication_date_epoch']
 assert x['paper_v1_submission_date_utc']==paper['published_utc'][:10]
 assert int(x['paper_date_minus_epoch_days'])==(dt.date.fromisoformat(x['paper_v1_submission_date_utc'])-dt.date.fromisoformat(x['epoch_publication_date'])).days
b=(p/'arxiv_batch_receipts.json').read_bytes();assert sha(b)==m['batch_receipts_sha256']
rec=json.loads(b);assert len(rec)==6 and all(r['requested_ids']==r['returned_ids'] for r in rec)
assert {i for r in rec for i in r['returned_ids']}==set(papers)
print('PASS: 151 arXiv records, 246 associations, 245 candidate rows; receipts, dates and joins')
