"""Retrieve frozen Mittal revision-3 GPU panel locally and verify exact bytes.

Python 3.11+ standard library, no dependencies. No upstream executable code is run.
Full provider-level raw panel stays local because upstream provider terms are uncertain.
"""
from pathlib import Path
import csv, gzip, hashlib, io, json, sys, urllib.request
COMMIT='ee8820dd90d7715d8bb57cee03fb0882706d76c5'
BASE=f'https://raw.githubusercontent.com/rahilmittal1/gpu-price-history/{COMMIT}/data/rent/'
EXPECTED={'rent_panel_monthly.csv':'cc59682dded881e28d2b748f527f8fe89ddeb2fdaa4e0d0955cb919527740dd9',
          'rent_index_monthly.csv':'e7afac003ae7e56a08281c08c4ff20692e4c2509dad0468163843fd4632b35ab'}
FIELDS=['month','gpu','form_factor','segment','n_providers','chain_log_index','chain_link','n_providers_in_link','chain_index_2023_11_eq_100','chain_index_first_month_eq_100']
def digest(b):return hashlib.sha256(b).hexdigest()
def select_index(b):
    rows=[{k:r[k] for k in FIELDS} for r in csv.DictReader(io.StringIO(b.decode('utf-8-sig'))) if '2024-06'<=r['month']<='2026-09']
    assert len(rows)==2182
    keys=[(r['month'],r['gpu'],r['form_factor'],r['segment']) for r in rows]
    assert len(set(keys))==len(rows)
    out=io.StringIO(newline='');w=csv.DictWriter(out,FIELDS,lineterminator='\n');w.writeheader();w.writerows(rows)
    return gzip.compress(out.getvalue().encode(),mtime=0),rows
def main():
    target=Path(sys.argv[1] if len(sys.argv)>1 else 'mittal_gpu_history_local')
    target.mkdir(parents=True,exist_ok=True)
    for name,sha in EXPECTED.items():
        p=target/name
        if p.exists():b=p.read_bytes()
        else:
            with urllib.request.urlopen(urllib.request.Request(BASE+name,headers={'User-Agent':'AI Compute Economics public research'}),timeout=60) as f:b=f.read()
            if digest(b)!=sha:raise ValueError(f'{name}: unexpected source bytes')
            p.write_bytes(b)
        if digest(b)!=sha:raise ValueError(f'{name}: hash mismatch')
        print(name,digest(b),len(list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))))
        if name=='rent_index_monthly.csv':
            z,rows=select_index(b);(target/'mittal_gpu_index_202406_202609.csv.gz').write_bytes(z)
            print('Selected index rows',len(rows),'gzip sha256',digest(z))
if __name__=='__main__':main()
