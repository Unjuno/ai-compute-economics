import csv,datetime as dt,urllib.parse,urllib.request,concurrent.futures,json,hashlib,gzip,os,sys,calendar,time
from pathlib import Path
REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO))
from src.pipeline import token_rows
ROOT=Path(os.environ.get('COLLECTION_CACHE', str(REPO.parent/'ai_compute_collection_cache'))).resolve()
OUT=Path(os.environ.get('COLLECTION_OUTPUT', str(ROOT/'outputs'))).resolve()
OUT.mkdir(parents=True,exist_ok=True)
RAW=ROOT/'litellm_raw';RAW.mkdir(parents=True,exist_ok=True)
def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'AI-Compute-Economics/0.3 public research collection','Accept':'application/vnd.github+json'}),timeout=12) as f:
        return f.read()
def sha(b):return hashlib.sha256(b).hexdigest()
def write_gz(p,b):p.write_bytes(gzip.compress(b,mtime=0))
def month_end(year,month):return f'{year}-{month:02d}-{calendar.monthrange(year,month)[1]:02d}T23:59:59Z'
def collect(ym):
    y,m=ym; label=f'{y}-{m:02d}'; until=month_end(y,m); p=RAW/(label+'.json')
    try:
        if p.exists():
            info=json.loads(p.read_text())
        else:
            url='https://api.github.com/repos/BerriAI/litellm/commits?'+urllib.parse.urlencode({'path':'model_prices_and_context_window.json','until':until,'per_page':1})
            result=json.loads(fetch(url))
            info={'month':label,'cutoff_utc':until,'commit':result[0]['sha'],'committer_at':result[0]['commit']['committer']['date'],'commit_query_url':url}
            p.write_text(json.dumps(info))
        commit=info['commit'];base='https://raw.githubusercontent.com/BerriAI/litellm/'+commit+'/'
        rawp=RAW/(commit+'.json.gz'); licp=RAW/(commit+'.LICENSE')
        b=gzip.decompress(rawp.read_bytes()) if rawp.exists() else fetch(base+'model_prices_and_context_window.json')
        lic=licp.read_bytes() if licp.exists() else fetch(base+'LICENSE')
        write_gz(rawp,b);licp.write_bytes(lic)
        license_text=lic.decode('utf-8')
        if not all(x in license_text for x in ['MIT License','Permission is hereby granted','Berri']):raise ValueError('license requires review')
        rows,excluded=token_rows(b,commit,info['committer_at'])
        info.update({'status':'collected','rows':len(rows),'raw_sha256':sha(b),'license_sha256':sha(lic),'source_url':base+'model_prices_and_context_window.json','excluded':excluded})
        print(label,commit[:9],len(rows),flush=True)
        return info,rows,lic
    except Exception as e:
        print(label,type(e).__name__,str(e)[:200],flush=True)
        return {'month':label,'cutoff_utc':until,'status':'failed','error':str(e)},[],b''
months=[(y,m) for y in [2024,2025,2026] for m in range(1,13) if (2024,6)<=(y,m)<=(2026,11)]
# Fixed monthly endpoints. All history is catalog publication/commit data, not effective tariffs.
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:results=list(ex.map(collect,months))
infos=[x[0] for x in results]; (OUT/'litellm_monthly_manifest.json').write_text(json.dumps(infos,indent=2)+'\n')
valid=[x for x in results if x[0]['status']=='collected']
if valid:
    import io
    s=io.StringIO();fields=['month']+list(valid[0][1][0]);w=csv.DictWriter(s,fields,lineterminator='\n');w.writeheader()
    for info,rows,lic in valid:
        for row in rows:w.writerow({'month':info['month'],**row})
        (OUT/('litellm_license_'+info['license_sha256']+'.txt')).write_bytes(lic)
    write_gz(OUT/'litellm_monthly_catalog.csv.gz',s.getvalue().encode())
    compact=io.StringIO();fields=['month','model_key','provider','mode','input_usd_per_million_tokens','output_usd_per_million_tokens','price_status'];writer=csv.DictWriter(compact,fields,extrasaction='ignore',lineterminator='\n');writer.writeheader()
    for info,rows,lic in valid:
        for row in rows:writer.writerow({'month':info['month'],**row})
    write_gz(OUT/'litellm_monthly_prices.csv.gz',compact.getvalue().encode())
print('SUMMARY',len(valid),len(months),sum(i['rows'] for i in infos if i['status']=='collected'))
