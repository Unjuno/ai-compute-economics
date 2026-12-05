"""Verify frozen collection 03 data integrity using Python 3.11+ standard library."""
from pathlib import Path
import csv, gzip, io, json, hashlib
from collections import Counter
root = Path(__file__).resolve().parents[2]
folder = Path(__file__).resolve().parent
manifest = json.loads((folder/'manifest.json').read_text())
for s in manifest['sources']:
    rs=[]
    for part in s.get('parts',[s]):
        p=root/part['file'];b=p.read_bytes()
        assert hashlib.sha256(b).hexdigest()==part['file_sha256'],p
        raw=gzip.decompress(b)
        rows=list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
        assert len(rows)==part.get('selected_rows',part.get('rows')),p
        if s['source'] in {'GetDeploying','GPU Economy'}:
            assert hashlib.sha256(raw).hexdigest()==s['source_sha256'],p
        rs.extend(rows)
        print('PASS',p.name,len(rows))
    assert len(rs)==s.get('selected_rows',s.get('rows'))
    if s['source']=='GetDeploying':
        keys=[(r['gpu_slug'],r['date'],r['billing_type'],r['reservation_months']) for r in rs]
        assert len(keys)==len(set(keys))
    if s['source']=='LiteLLM':
        mm=json.loads((folder/'litellm_monthly_manifest.json').read_text())
        assert len(mm)==30 and all(x['status']=='collected' and x['committer_at']<=x['cutoff_utc'] for x in mm)
        assert dict(Counter(r['month'] for r in rs))=={x['month']:x['rows'] for x in mm}
        assert len({(r['month'],r['model_key']) for r in rs})==len(rs)
        for x in mm:
            lic=(folder/('litellm_license_'+x['license_sha256']+'.txt')).read_bytes()
            assert hashlib.sha256(lic).hexdigest()==x['license_sha256']
