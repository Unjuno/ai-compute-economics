"""CP41: bounded public-source acquisition. Optional exact raw-byte verification.
Python 3.12 stdlib. No GPU provider quote rows redistributed.
"""
from pathlib import Path
import csv, collections, datetime as dt, hashlib, io, json, re, urllib.request, zipfile, xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[2]; OUT=Path(__file__).resolve().parent
URL="https://www.eia.gov/electricity/data/eia861m/xls/sales_revenue.xlsx"
EIA_SHA="ac60d38ab6d0ab28093b123e11a696f3f62ecb8d68d3adcba000f797ef6a3ed6"
MITTAL_URL="https://raw.githubusercontent.com/rahilmittal1/gpu-price-history/ee8820dd90d7715d8bb57cee03fb0882706d76c5/data/rent/rent_panel_monthly.csv"
MITTAL_SHA="cc59682dded881e28d2b748f527f8fe89ddeb2fdaa4e0d0955cb919527740dd9"
STATES=set("TX NC GA NY WA PA KY".split())
def sha(b): return hashlib.sha256(b).hexdigest()
def save(name, rows):
    assert rows
    with (OUT/name).open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n");w.writeheader();w.writerows(rows)
def eia(b):
    assert sha(b)==EIA_SHA
    ns={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    out=[]; heads={}
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        assert ET.fromstring(z.read("xl/workbook.xml")).find(".//x:sheet",ns).get("name")=="Monthly-States"
        ss=[''.join(t.text or '' for t in el.findall('.//x:t',ns)) for el in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('x:si',ns)]
        with z.open("xl/worksheets/sheet1.xml") as f:
            for _,el in ET.iterparse(f,events=['end']):
                if not el.tag.endswith('}row'): continue
                r={}
                for c in el.findall('x:c',ns):
                    v=c.find('x:v',ns)
                    v=v.text if v is not None else ''
                    if c.get('t')=='s' and v: v=ss[int(v)]
                    r[re.sub(r'\d','',c.get('r'))]=v
                i=int(el.get('r'))
                if i<=3:heads[i]=r
                elif r.get('A','').isdigit() and r.get('B','').isdigit() and r.get('C') in STATES:
                    month=f"{int(r['A']):04d}-{int(r['B']):02d}"
                    if '2024-06'<=month<='2026-11':
                        for sector,cols in [('commercial',('I','J','L')),('industrial',('M','N','P'))]:
                            rv,sales,price=[r.get(k,'') for k in cols]
                            assert float(sales)>0 and float(price)>0
                            out.append(dict(month=month,state=r['C'],sector=sector,data_status=r['D'],revenue_thousand_usd=rv,sales_mwh=sales,price_cents_kwh=price,workbook_sheet="Monthly-States",workbook_row=i,price_cell=cols[2]+str(i)))
                el.clear()
    assert heads[1]['I']=='COMMERCIAL' and heads[1]['M']=='INDUSTRIAL'
    assert heads[3]['L']==heads[3]['P']=='Cents/kWh'
    assert len({(r['month'],r['state'],r['sector']) for r in out})==len(out)
    return sorted(out,key=lambda r:(r['month'],r['state'],r['sector']))
def mittal(b):
    assert sha(b)==MITTAL_SHA
    groups=collections.defaultdict(list)
    all_rows=list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
    for r in all_rows:
        if not '2024-06'<=r['month']<='2026-09' or r['gpu'] not in ('H100','A100-80GB','A100-40GB') or r['form_factor']!='SXM':continue
        if r['in_index']!='True':continue
        if not r['region'] or not r['usd_per_gpu_hour'] or float(r['usd_per_gpu_hour'])<=0:continue
        groups[(r['provider'],r['region'],r['region_group'],r['gpu'],r['segment'])].append(r)
    out=[]
    for (p,region,rg,gpu,seg),rs in sorted(groups.items()):
        months=sorted({r['month'] for r in rs})
        out.append(dict(provider=p,source_region=region,source_region_group=rg,gpu=gpu,form_factor='SXM',segment=seg,n_source_rows=len(rs),n_months=len(months),first_month=months[0],last_month=months[-1],n_months_expected=28,months_present=';'.join(months),observations=';'.join(sorted({r['observation_type'] for r in rs})),facility_mapping="unverified",market_quantity_available="no",actual_paid_rate="no"))
    return out,len(all_rows)
def main():
    import argparse
    ap=argparse.ArgumentParser();ap.add_argument('--cache',type=Path,required=True);ap.add_argument('--check',action='store_true');a=ap.parse_args()
    eb=(a.cache/'eia_sales_revenue.xlsx').read_bytes();mb=(a.cache/'mittal/rent_panel_monthly.csv').read_bytes()
    es=eia(eb);ms,n=mittal(mb)
    receipts={'eia':dict(url=URL,source_page="https://www.eia.gov/electricity/data/eia861m/",sha256=sha(eb),bytes=len(eb),capture_date_jst="2026-12-08",full_workbook_archived_in_repo=False,scope="EIA-861M Monthly-States; selected source cells preserved; as-of download, not vintage"),'mittal':dict(url=MITTAL_URL,sha256=sha(mb),bytes=len(mb),source_rows=n,capture_date_jst="2026-12-08",license="CC BY 4.0 derived compilation; upstream quote terms uncertain; coverage aggregates only",full_raw_archived_in_repo=False)}
    if a.check:
        for name,rows in [('eia_state_power.csv',es),('mittal_region_coverage.csv',ms)]:
            actual=list(csv.DictReader((OUT/name).open(encoding="utf-8")))
            assert actual==[{k:str(v) for k,v in r.items()} for r in rows],name
        assert receipts==json.loads((OUT/'source_receipts.json').read_text())
    else:
        save('eia_state_power.csv',es);save('mittal_region_coverage.csv',ms);(OUT/'source_receipts.json').write_text(json.dumps(receipts,indent=2)+'\n')
    print(json.dumps(dict(eia_rows=len(es),eia_months=len({r['month'] for r in es}),eia_latest=max(r['month'] for r in es),mittal_groups=len(ms),mittal_source_rows=sum(r['n_source_rows'] for r in ms),mittal_complete_groups=sum(r['n_months']==28 for r in ms)),indent=2))
if __name__=='__main__':main()
