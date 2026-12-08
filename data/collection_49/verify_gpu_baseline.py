"""Independent static/optional raw GPU check; does not import capture or builder."""
from pathlib import Path
from decimal import Decimal,localcontext
import argparse,csv,datetime as dt,hashlib,json,urllib.parse

HERE=Path(__file__).resolve().parent
UTC=dt.timezone.utc
def sha(b):return hashlib.sha256(b).hexdigest()
def timestamp(s):
    x=dt.datetime.fromisoformat(s.replace('Z','+00:00'));assert x.utcoffset()==dt.timedelta(0);return x
def close(a,b):
    with localcontext() as ctx:
        ctx.prec=70
        assert abs(Decimal(a)-Decimal(b))<Decimal('1e-30'),(a,b)
def verify(cache=None):
    man=json.loads((HERE/'manifest.json').read_bytes())
    for x in man['inputs']+man['outputs']:
        b=(HERE/x['file']).read_bytes();assert len(b)==x['bytes'] and sha(b)==x['sha256'],x['file']
    body=(HERE/'baseline_receipt.json').read_bytes();r=json.loads(body);m=r['metadata']
    s=json.loads((HERE/'summary.json').read_bytes());assert sha(body)==s['receipt_sha256']
    assert r['status']=='captured' and r['kind']=='ad_hoc' and r['week_label_utc'] is None and r['timeliness']=='ad_hoc'
    assert r['available_to_analysis_utc']==r['finished_utc']
    start,end=timestamp(r['started_utc']),timestamp(r['finished_utc'])
    assert start<=end and end.date()<dt.date(2026,12,13)
    assert len(r['requests'])==2
    for field,folder,suffix in [('collector_sha256','captured_software','.py'),('shared_collector_sha256','captured_software','.py'),('source_config_sha256','captured_configs','.json')]:
        assert sha((HERE/folder/(r[field]+suffix)).read_bytes())==r[field]
    raw_points={};previous=start
    for i,q in enumerate(r['requests']):
        begin,finish=timestamp(q['started_utc']),timestamp(q['finished_utc'])
        assert previous<=begin<=finish<=end
        if i:assert (begin-previous).total_seconds()>=1.5
        previous=finish
        assert q['http_status']==200 and q['status']=='captured' and q['response_url']==q['url']
        kind=('count','p50')[i];assert q['metric_kind']==kind
        metric={'count':'vastai_v2_gpu_count','p50':'vastai_v2_ondemand_price_median_dollars'}[kind]
        query='avg_over_time('+metric+'{gpu_name=~"H100 SXM|A100 SXM4",verified="yes",rented=~"yes|no",datacenter=~"yes|no",gpu_count_range=~"1-3|4-7|8[+]"}[1d])'
        assert q['query']==query
        url=urllib.parse.urlsplit(q['url'])
        assert url.scheme=='https' and url.netloc=='500.farm' and url.path=='/vastai/grafana.v2/api/datasources/proxy/uid/EdgV2xcnz/api/v1/query_range' and not url.fragment
        assert urllib.parse.parse_qs(url.query)=={'query':[query],'start':[str(int(dt.datetime(2026,12,2,tzinfo=UTC).timestamp()))],'end':[str(int(dt.datetime(2026,12,8,tzinfo=UTC).timestamp()))],'step':['86400']}
        if not cache:continue
        b=(Path(cache)/'blobs'/(q['body_sha256']+'.json')).read_bytes()
        assert sha(b)==q['body_sha256'] and len(b)==q['bytes']
        data=json.loads(b);assert data['status']=='success' and data['data']['resultType']=='matrix'
        values={};seen=set();point_count=0
        for series in data['data']['result']:
            label=series['metric'];assert label['gpu_name'] in ('H100 SXM','A100 SXM4') and label['verified']=='yes'
            assert label['rented'] in ('yes','no') and label['datacenter'] in ('yes','no') and label['gpu_count_range'] in ('1-3','4-7','8+')
            for epoch,amount in series['values']:
                instant=dt.datetime.fromtimestamp(epoch,UTC);day=(instant-dt.timedelta(days=1)).date()
                assert epoch%86400==0 and dt.date(2026,12,1)<=day<=dt.date(2026,12,7) and instant<=start
                short=(label['gpu_name'],str(day),label['rented'],label['datacenter'],label['gpu_count_range'])
                assert short not in seen;seen.add(short)
                key=short+(label.get('instance',''),label.get('job',''))
                number=Decimal(amount);assert number.is_finite() and number>=0
                values[key]=number;point_count+=1
        assert len(data['data']['result'])==m['metrics'][q['metric_kind']]['series']
        assert point_count==m['metrics'][q['metric_kind']]['points']
        raw_points[q['metric_kind']]=values
    assert len(m['daily'])==s['daily_model_state_rows']==28 and len(m['periods'])==s['period_model_state_rows']==4
    assert s['scheduled_weekly_receipts']==0
    for row in m['daily']:
        if not cache:continue
        prefix=(row['gpu_name'],row['day_utc'],row['rented'])
        c={k:v for k,v in raw_points['count'].items() if k[:3]==prefix};p={k:v for k,v in raw_points['p50'].items() if k[:3]==prefix}
        missing={(a,b) for a in ('yes','no') for b in ('1-3','4-7','8+')} - {k[3:5] for k in c}
        assert missing=={tuple(x) for x in row['missing_count_strata']}
        assert len(c)==row['observed_count_strata']
        close(sum(c.values(),Decimal(0)),row['observed_count_sum'])
        positive={k:v for k,v in c.items() if v>0}
        assert all(k in p and 0<p[k] and p[k]!=128 for k in positive)
        with localcontext() as ctx:
            ctx.prec=70
            price=sum((v*p[k] for k,v in positive.items()),Decimal(0))/sum(positive.values(),Decimal(0))
            close(price,row['offer_proxy_usd_per_gpu_hour'])
        regimes={k[-2:] for k in c}|{k[-2:] for k in p}
        assert len(regimes)==1 and all(next(iter(regimes)))
        assert row['source_instance_jobs']==[list(next(iter(regimes)))] and row['source_identity_complete']
        assert row['zero_count_strata']==sum(v==0 for v in c.values())
        assert not row['orphan_price_strata'] and not (p.keys()-c.keys())
    for row in m['periods']:
        days=[x for x in m['daily'] if x['gpu_name']==row['gpu_name'] and x['rented']==row['rented']]
        assert len(days)==row['observed_count_days']==row['valid_price_days']==7
        assert row['complete_observed_support'] and row['stable_source_identity']
        with localcontext() as ctx:
            ctx.prec=70
            close(sum((Decimal(x['observed_count_sum']) for x in days),Decimal(0))/7,row['mean_observed_count'])
            close(sum((Decimal(x['offer_proxy_usd_per_gpu_hour']) for x in days),Decimal(0))/7,row['mean_daily_offer_proxy_usd_per_gpu_hour'])
        assert row['missing_possible_stratum_day_count']==sum(len(x['missing_count_strata']) for x in days)
    for filename,rows in [('gpu_daily.csv',m['daily']),('gpu_periods.csv',m['periods'])]:
        actual=list(csv.DictReader((HERE/filename).open()))
        assert len(actual)==len(rows)
        for a,b in zip(actual,rows):
            for key,value in b.items():
                expected=json.dumps(value,separators=(',',':')) if isinstance(value,(list,dict)) else '' if value is None else str(value)
                assert a[key]==expected,(filename,key)
    assert s['periods']==m['periods'] and s['missing_possible_stratum_days']==14
    assert not s['all_possible_count_strata_present']
    return {'status':'PASS','daily_rows':28,'period_rows':4,'optional_raw_payloads_verified':len(raw_points),'missing_possible_stratum_days':14,'scope':'Observed-support arithmetic and exact capture provenance; no whole-market or paid-rate certification'}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--cache',type=Path);a=p.parse_args()
    print(json.dumps(verify(a.cache),indent=2))
