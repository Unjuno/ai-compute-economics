"""Full archive analysis. Python 3.11+ stdlib; descriptive, never causal.
Run python -m analysis.full after python -m src.pipeline collect.
"""
from __future__ import annotations
import argparse
import calendar
import csv
import datetime as dt
import gzip
import hashlib
import json
import math
import statistics as st
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEEK = dt.timedelta(days=7)
ALPHAS = (0.0, 0.5, 0.75, 1.0)
COMPANY_COHORT = {'openai', 'anthropic', 'google', 'xai'}
ORG_PROVIDER = {'OpenAI': 'openai', 'DeepSeek': 'deepseek', 'Mistral AI': 'mistral'}
HAIKU_REVIEW_ROW = 'anthropic-20241102082318-claude-haiku-3.5'


def day(x):
    return dt.date.fromisoformat(str(x)[:10])


def sha256(b):
    return hashlib.sha256(b).hexdigest()


def read_csv(p):
    with p.open(newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def write_csv(p, rows):
    if not rows:
        raise ValueError(f'Unexpected empty result: {p}')
    p.parent.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with p.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fields, lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def write_json(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + '\n')


def quantile(v, q):
    a = sorted(v)
    if not a:
        return None
    i = (len(a)-1)*q
    lo, hi = math.floor(i), math.ceil(i)
    return a[lo] if lo == hi else a[lo]*(hi-i)+a[hi]*(i-lo)


def pct(a, b):
    return 100*(b/a-1) if a > 0 else None


def blend(r, alpha=0.75):
    return alpha*r['input']+(1-alpha)*r['output']


def geom_change(ratios):
    return 100*math.expm1(st.mean(math.log(x) for x in ratios)) if ratios else None


def kind(a, b):
    di, do = b['input']-a['input'], b['output']-a['output']
    if di == 0 and do == 0:
        return 'unchanged'
    if di <= 0 and do <= 0:
        return 'cut'
    if di >= 0 and do >= 0:
        return 'rise'
    return 'mixed'


def group_series(rows):
    g = defaultdict(list)
    for r in rows:
        g[r['provider'], r['series']].append(r)
    for v in g.values():
        v.sort(key=lambda r: (r['timestamp'], r['id']))
    return dict(sorted(g.items()))


def token_eligible(rows, standard=False, positive=False):
    return [r for r in rows if r['currency'] == 'USD' and not r.get('anomaly')
            and (not standard or not r.get('promo'))
            and (not positive or min(r['input'], r['output']) > 0)]


def token_transitions(rows):
    out = []
    for (provider, series), rs in group_series(token_eligible(rows)).items():
        for a, b in zip(rs, rs[1:]):
            out.append(dict(provider=provider, series=series, model=b['model'],
                before_id=a['id'], after_id=b['id'], before_date=a['date'], after_date=b['date'],
                before_timestamp=a['timestamp'], after_timestamp=b['timestamp'],
                gap_days=(day(b['date'])-day(a['date'])).days,
                input_before=a['input'], input_after=b['input'],
                output_before=a['output'], output_after=b['output'], kind=kind(a,b),
                promo_transition=bool(a.get('promo') or b.get('promo')),
                input_change_pct=pct(a['input'],b['input']), output_change_pct=pct(a['output'],b['output']),
                blended_change_pct=pct(blend(a),blend(b)),
                before_archive_url=a['archiveUrl'], after_archive_url=b['archiveUrl']))
    return out


def token_summary(data, transitions):
    rows = data['rows']
    eligible = token_eligible(rows)
    groups = group_series(eligible)
    multi = {k:v for k,v in groups.items() if len(v)>1}
    unchanged = sum(len({(r['input'],r['output']) for r in v})==1 for v in multi.values())
    changes = [r for r in transitions if r['kind'] != 'unchanged' and not r['promo_transition']]
    counts = Counter(r['kind'] for r in changes)
    gaps = [r['gap_days'] for r in transitions]
    stats = dict(raw_rows=len(rows), usd_rows=sum(r['currency']=='USD' for r in rows),
        eur_rows=sum(r['currency']=='EUR' for r in rows), anomaly_rows=sum(bool(r.get('anomaly')) for r in rows),
        promo_rows=sum(bool(r.get('promo')) for r in rows), zero_both_rows=sum(r['input']==r['output']==0 for r in rows),
        eligible_rows=len(eligible), eligible_series=len(groups), repeated_series=len(multi),
        unchanged_repeated_series=unchanged, unchanged_repeated_pct=100*unchanged/len(multi),
        all_provider_series=len({(r['provider'],r['series']) for r in rows}),
        provider_count=len({r['provider'] for r in rows}),
        first_date=min(r['date'] for r in rows), last_date=max(r['date'] for r in rows),
        adjacent_intervals=len(transitions), standard_changes=len(changes), standard_change_kinds=dict(counts),
        promo_changes=sum(r['kind']!='unchanged' and r['promo_transition'] for r in transitions),
        gap_days_median=st.median(gaps), gap_days_p90=quantile(gaps,.90), gap_days_p95=quantile(gaps,.95),
        gap_days_max=max(gaps), gap_over_90_days=sum(g>90 for g in gaps), same_day_pairs=sum(g==0 for g in gaps),
        change_gap_median=st.median(r['gap_days'] for r in changes),
        cut_change_median_pct=st.median(r['blended_change_pct'] for r in changes if r['kind']=='cut'),
        rise_change_median_pct=st.median(r['blended_change_pct'] for r in changes if r['kind']=='rise'),
        upstream_summary_reconciled=(len(rows)==data['summary']['rows'] and len(changes)==data['summary']['changes']
          and all(counts[k]==data['summary'][v] for k,v in [('cut','cuts'),('rise','rises'),('mixed','mixed')])))
    series = []
    for (p,s), rs in groups.items():
        series.append(dict(provider=p,series=s,model=rs[-1]['model'],rows=len(rs),first_date=rs[0]['date'],last_date=rs[-1]['date'],
            distinct_tariffs=len({(r['input'],r['output']) for r in rs}),
            first_input=rs[0]['input'],last_input=rs[-1]['input'],first_output=rs[0]['output'],last_output=rs[-1]['output'],
            endpoint_blended_change_pct=pct(blend(rs[0]),blend(rs[-1])),endpoint_promo=bool(rs[0].get('promo') or rs[-1].get('promo'))))
    providers = []
    for p in sorted({r['provider'] for r in rows}):
        pr=[r for r in eligible if r['provider']==p]; ss=[r for r in series if r['provider']==p]
        cs=[r for r in changes if r['provider']==p]
        providers.append(dict(provider=p,eligible_rows=len(pr),series=len(ss),
            first_date=min(r['date'] for r in pr),last_date=max(r['date'] for r in pr),
            repeated_series=sum(r['rows']>1 for r in ss),changed_series=sum(r['distinct_tariffs']>1 for r in ss),
            cuts=sum(r['kind']=='cut' for r in cs),rises=sum(r['kind']=='rise' for r in cs),mixed=sum(r['kind']=='mixed' for r in cs)))
    return stats,series,providers


def next_month(month):
    y,m=map(int,month.split('-'))
    return f'{y+(m==12):04d}-{1 if m==12 else m+1:02d}'


def monthly_links(rows):
    monthly=defaultdict(dict)
    for r in sorted(token_eligible(rows),key=lambda r:(r['timestamp'],r['id'])):
        monthly[r['date'][:7]][r['provider'],r['series']]=r
    last_capture=max(r['date'] for r in rows)
    links,pair_audit=[],[]; chain={a:100.0 for a in ALPHAS};segment=0;previous=None
    for month in sorted(monthly):
        y,m=map(int,month.split('-'));prior=f'{y-(m==1):04d}-{12 if m==1 else m-1:02d}'
        if prior not in monthly:
            previous=None;continue
        keys=sorted(set(monthly[prior])&set(monthly[month]))
        pairs=[(monthly[prior][k],monthly[month][k]) for k in keys]
        pairs=[(a,b) for a,b in pairs if not(a.get('promo') or b.get('promo'))
            and min(a['input'],a['output'],b['input'],b['output'])>0]
        np=len({a['provider'] for a,b in pairs});passes=len(pairs)>=20 and np>=3
        if passes and previous!=prior:
            segment+=1;chain={a:100.0 for a in ALPHAS}
        for alpha in ALPHAS:
            ratios=[blend(b,alpha)/blend(a,alpha) for a,b in pairs];prs=defaultdict(list)
            for a,b in pairs:prs[a['provider']].append(blend(b,alpha)/blend(a,alpha))
            balanced=geom_change([math.exp(st.mean(math.log(x) for x in rs)) for rs in prs.values()])
            if passes:chain[alpha]*=1+balanced/100
            links.append(dict(month=month,previous_month=prior,input_share=alpha,
                latest_source_month=month==last_capture[:7],
                latest_source_month_incomplete=month==last_capture[:7] and day(last_capture).day<calendar.monthrange(day(last_capture).year,day(last_capture).month)[1],
                matched_series=len(pairs),matched_providers=np,eligible_for_chain=passes,segment=segment if passes else None,
                equal_series_change_pct=geom_change(ratios),equal_provider_change_pct=balanced,
                provider_balanced_index=chain[alpha] if passes else None,
                median_pair_change_pct=st.median(100*(x-1) for x in ratios) if ratios else None,
                cuts=sum(kind(a,b)=='cut' for a,b in pairs),rises=sum(kind(a,b)=='rise' for a,b in pairs),mixed=sum(kind(a,b)=='mixed' for a,b in pairs)))
        for a,b in pairs:
            pair_audit.append(dict(month=month,provider=a['provider'],series=a['series'],before_id=a['id'],after_id=b['id'],
                before_date=a['date'],after_date=b['date'],kind=kind(a,b),input_before=a['input'],output_before=a['output'],
                input_after=b['input'],output_after=b['output'],before_archive_url=a['archiveUrl'],after_archive_url=b['archiveUrl']))
        previous=month if passes else None
    return links,pair_audit


def nearby_events(events, selected, start, end):
    return [e['event_id'] for e in events if e['event_id']!=selected['event_id'] and start<=day(e['announcement_date'])<=end]


def gpu_events(points, source, events):
    panel={day(r['week_start']):r for r in points if r.get('vintage')!='provisional'};out=[]
    for e in events:
        for shift in (-1,0,1):
            t=day(e['announcement_date'])+dt.timedelta(days=shift);week=t-dt.timedelta(days=t.weekday());base=week-WEEK
            for h in (0,1,2,4,8):
                target=week+h*WEEK;available=all(base+k*WEEK in panel for k in range(h+2))
                other=nearby_events(events,e,base,target+dt.timedelta(days=6))
                row=dict(event_id=e['event_id'],model=e['model'],announcement_date=e['announcement_date'],day_shift=shift,
                    source=source,horizon_weeks=h,baseline_week=str(base),target_week=str(target),
                    status='available' if available else 'insufficient_coverage',other_known_events=';'.join(other),other_known_event_count=len(other),
                    baseline_index=None,target_index=None,index_change_pct=None,median_change_pct=None,baseline_providers=None,target_providers=None)
                if available:
                    a,b=panel[base],panel[target]
                    row.update(baseline_index=a['index_base100'],target_index=b['index_base100'],index_change_pct=pct(a['index_base100'],b['index_base100']),
                        median_change_pct=pct(a['usd_per_gpu_hour'],b['usd_per_gpu_hour']),baseline_providers=a['providers'],target_providers=b['providers'])
                out.append(row)
    return out


def gpu_average_windows(points,source,events):
    panel={day(r['week_start']):r for r in points if r.get('vintage')!='provisional'};out=[]
    for e in events:
        t=day(e['announcement_date']);week=t-dt.timedelta(days=t.weekday())
        before=[week-k*WEEK for k in range(1,5)];after=[week+k*WEEK for k in range(1,5)]
        ok=all(w in panel for w in before+after)
        a=st.mean(panel[w]['index_base100'] for w in before) if ok else None
        b=st.mean(panel[w]['index_base100'] for w in after) if ok else None
        out.append(dict(event_id=e['event_id'],model=e['model'],source=source,status='available' if ok else 'insufficient_coverage',
            pre_four_week_index_mean=a,post_four_week_index_mean=b,change_pct=pct(a,b) if ok else None,
            other_known_events=';'.join(nearby_events(events,e,min(before),max(after)+dt.timedelta(days=6)))))
    return out


def gpu_model_summary(history):
    updated=dt.datetime.fromisoformat(history['data_updated_at'].replace('Z','+00:00')).astimezone(dt.timezone.utc).date()
    current_week=updated-dt.timedelta(days=updated.weekday());out=[]
    for model in history['models']:
        for s in model['series']:
            points=sorted(s['weeks'],key=lambda r:r['week_start'])
            closed=[r for r in points if s['source']!='gpueconomy' or day(r['week_start'])<current_week]
            if not closed:continue
            a,b=closed[0],closed[-1];span=(day(b['week_start'])-day(a['week_start'])).days//7+1
            out.append(dict(gpu_id=model['gpu_id'],source=s['source'],all_rows=len(points),completed_rows=len(closed),
                first_week=a['week_start'],last_week=b['week_start'],missing_weeks=span-len(closed),
                first_median=a['median_usd_per_gpu_hour'],last_median=b['median_usd_per_gpu_hour'],
                median_change_pct=pct(a['median_usd_per_gpu_hour'],b['median_usd_per_gpu_hour']),
                first_providers=a['providers'],last_providers=b['providers'],min_providers=min(r['providers'] for r in closed),
                median_change_intervals=sum(a['median_usd_per_gpu_hour']!=b['median_usd_per_gpu_hour'] for a,b in zip(closed,closed[1:]) if day(b['week_start'])-day(a['week_start'])==WEEK)))
    return out


def gpu_summary(points):
    closed=[r for r in points if r.get('vintage')!='provisional'];a,b=closed[0],closed[-1]
    dates=[day(r['week_start']) for r in closed];minimum=min(r['index_base100'] for r in closed)
    return dict(rows=len(points),completed_rows=len(closed),first_week=str(dates[0]),last_completed_week=str(dates[-1]),
        first_index=a['index_base100'],last_index=b['index_base100'],index_change_pct=pct(a['index_base100'],b['index_base100']),
        first_median_usd=a['usd_per_gpu_hour'],last_median_usd=b['usd_per_gpu_hour'],median_change_pct=pct(a['usd_per_gpu_hour'],b['usd_per_gpu_hour']),
        index_change_intervals=sum(a['index_base100']!=b['index_base100'] for a,b in zip(closed,closed[1:])),adjacent_intervals=len(closed)-1,
        missing_weeks=(dates[-1]-dates[0]).days//7+1-len(dates),min_index=minimum,
        min_index_first_week=next(r['week_start'] for r in closed if r['index_base100']==minimum))


def token_event_pairs(rows,events,windows=(28,42,56)):
    groups=group_series(token_eligible(rows));source_end=max(day(r['date']) for r in rows)
    provider_end={p:max(day(r['date']) for r in rows if r['provider']==p) for p in {r['provider'] for r in rows}}
    pairs,summary=[],[]
    for e in events:
        own=ORG_PROVIDER.get(e['organization'])
        for width in windows:
            for shift in (-1,0,1):
                t=day(e['announcement_date'])+dt.timedelta(days=shift);lower=t-dt.timedelta(days=width);upper=t+dt.timedelta(days=width);selected=[]
                for (p,s),rs in groups.items():
                    pre=[r for r in rs if lower<=day(r['date'])<t];post=[r for r in rs if t<day(r['date'])<=upper]
                    if not pre or not post:continue
                    a,b=pre[-1],post[-1]
                    if a.get('promo') or b.get('promo') or min(a['input'],a['output'],b['input'],b['output'])<=0:continue
                    selected.append((a,b))
                    if shift==0 and width==42:
                        pairs.append(dict(event_id=e['event_id'],model_released=e['model'],provider=p,series=s,model=b['model'],
                            own_provider=p==own,four_company_cohort=p in COMPANY_COHORT,before_id=a['id'],after_id=b['id'],
                            before_date=a['date'],after_date=b['date'],pre_lag_days=(t-day(a['date'])).days,post_lag_days=(day(b['date'])-t).days,
                            source_window_complete=source_end>=upper,provider_window_complete=provider_end[p]>=upper,
                            kind=kind(a,b),blended_change_pct=pct(blend(a),blend(b)),before_archive_url=a['archiveUrl'],after_archive_url=b['archiveUrl']))
                for cohort in ('all_providers','other_providers','four_company_other'):
                    chosen=[(a,b) for a,b in selected if cohort=='all_providers' or (a['provider']!=own and (cohort!='four_company_other' or a['provider'] in COMPANY_COHORT))]
                    counts=Counter(kind(a,b) for a,b in chosen)
                    for alpha in ALPHAS:
                        ratios=[blend(b,alpha)/blend(a,alpha) for a,b in chosen];prs=defaultdict(list)
                        for a,b in chosen:prs[a['provider']].append(blend(b,alpha)/blend(a,alpha))
                        provider_ratios=[math.exp(st.mean(math.log(x) for x in rs)) for rs in prs.values()]
                        summary.append(dict(event_id=e['event_id'],model=e['model'],announcement_date=e['announcement_date'],window_days=width,day_shift=shift,
                            cohort=cohort,input_share=alpha,matched_series=len(chosen),matched_providers=len(prs),source_last_capture_date=str(source_end),
                            source_window_complete=source_end>=upper,provider_full_window_count=sum(provider_end[p]>=upper for p in prs),
                            cut_series=counts['cut'],rise_series=counts['rise'],mixed_series=counts['mixed'],unchanged_series=counts['unchanged'],
                            equal_series_change_pct=geom_change(ratios),equal_provider_change_pct=geom_change(provider_ratios),
                            median_change_pct=st.median(100*(x-1) for x in ratios) if ratios else None,
                            median_pre_lag_days=st.median((t-day(a['date'])).days for a,b in chosen) if chosen else None,
                            median_post_lag_days=st.median((day(b['date'])-t).days for a,b in chosen) if chosen else None,
                            other_known_events=';'.join(nearby_events(events,e,lower,upper))))
    return pairs,summary


def interval_matches(transitions,events,confirmations=()):
    detail,totals=[],[]
    changed=[r for r in transitions if r['kind']!='unchanged' and not r['promo_transition']]
    for e in events:
        t=day(e['announcement_date']);end=t+dt.timedelta(days=42);own=ORG_PROVIDER.get(e['organization']);c=Counter()
        for r in changed:
            a,b=day(r['before_date']),day(r['after_date'])
            if b<=t or a>end:continue
            label='interval_inside_after_window' if a>t and b<=end else 'possible_overlap_only'
            confirmed=next((x for x in confirmations if x['provider']==r['provider'] and x['series']==r['series'] and a<day(x['effective_date'])<=b
                and all(float(x[k])==r[k] for k in ('input_before','input_after','output_before','output_after'))),None)
            if confirmed:
                if not t<day(confirmed['effective_date'])<=end:continue
                label='official_date_inside_after_window'
            c[label,r['kind']]+=1
            detail.append(dict(event_id=e['event_id'],model_released=e['model'],classification=label,own_provider=r['provider']==own,
                confirmed_change_date=confirmed['effective_date'] if confirmed else None,confirmation_url=confirmed['source_url'] if confirmed else None,**r))
        totals.append(dict(event_id=e['event_id'],model=e['model'],announcement_date=e['announcement_date'],window_days=42,
            inside_cuts=c['interval_inside_after_window','cut'],inside_rises=c['interval_inside_after_window','rise'],inside_mixed=c['interval_inside_after_window','mixed'],
            official_date_cuts=c['official_date_inside_after_window','cut'],official_date_rises=c['official_date_inside_after_window','rise'],
            possible_cuts=c['possible_overlap_only','cut'],possible_rises=c['possible_overlap_only','rise'],possible_mixed=c['possible_overlap_only','mixed'],
            other_known_events=';'.join(nearby_events(events,e,t,end))))
    return detail,totals


def token_sensitivity(rows,events):
    specifications={'all_eligible':rows,'exclude_haiku_prelaunch_row':[r for r in rows if r['id']!=HAIKU_REVIEW_ROW],
        'exclude_deepinfra':[r for r in rows if r['provider']!='deepinfra'],
        'exclude_deepseek_named_aliases':[r for r in rows if not(r['provider']=='deepseek' and r['series'] in {'deepseek-chat','deepseek-reasoner'})]}
    out,eventout=[],[]
    for label,subset in specifications.items():
        links,_=monthly_links(subset)
        for alpha in ALPHAS:
            chosen=[r for r in links if r['input_share']==alpha and '2024-07'<=r['month']<='2026-10']
            ok=len(chosen)==28 and all(r['eligible_for_chain'] for r in chosen)
            cumulative=math.prod(1+r['equal_provider_change_pct']/100 for r in chosen) if ok else None
            out.append(dict(specification=label,input_share=alpha,base_month='2024-06',end_month='2026-10',links=len(chosen),complete_monthly_links=ok,
                end_index_base100=100*cumulative if ok else None,cumulative_change_pct=100*(cumulative-1) if ok else None,
                minimum_matched_providers=min(r['matched_providers'] for r in chosen),minimum_matched_series=min(r['matched_series'] for r in chosen)))
        if label!='all_eligible':
            _,rs=token_event_pairs(subset,events,windows=(42,))
            eventout.extend(dict(specification=label,**r) for r in rs if r['day_shift']==0 and r['input_share']==.75)
    return out,eventout


def source_payload(root,source_dir=None):
    if source_dir is not None:
        raw={'gpu':(source_dir/'history.json').read_bytes(),'tokens':(source_dir/'llm-api-price-history.json').read_bytes()}
    else:
        gm=json.loads((root/'data/gpu/manifest.json').read_text());bm=json.loads((root/'data/broadrouter/manifest.json').read_text())
        model=next(m for m in gm if m['source_url'].endswith('/history.json'))
        raw={'gpu':gzip.decompress((root/model['raw_file']).read_bytes()),'tokens':gzip.decompress((root/bm['raw_file']).read_bytes())}
        if sha256(raw['gpu'])!=model['source_sha256'] or sha256(raw['tokens'])!=bm['source_sha256']:raise ValueError('Raw snapshot hash mismatch')
    return {k:json.loads(v) for k,v in raw.items()},{k:sha256(v) for k,v in raw.items()}


def run(root=ROOT,source_dir=None):
    data,hashes=source_payload(root,source_dir);gpu,token=data['gpu'],data['tokens'];events=read_csv(root/'data/events/model_releases.csv')
    if len({e['event_id'] for e in events})!=len(events):raise ValueError('Duplicate release IDs')
    if len({r['id'] for r in token['rows']})!=len(token['rows']):raise ValueError('Duplicate token IDs')
    for r in token['rows']:
        for k in ('input','output'):
            if isinstance(r[k],bool) or not isinstance(r[k],(int,float)) or not math.isfinite(r[k]) or r[k]<0:raise ValueError('Invalid price')
    out=root/'analysis/full_results';transitions=token_transitions(token['rows']);stats,series,providers=token_summary(token,transitions)
    links,monthly_pairs=monthly_links(token['rows']);pairs,event_stats=token_event_pairs(token['rows'],events)
    sensitivities,sensitivity_events=token_sensitivity(token['rows'],events)
    cp=root/'data/events/price_changes_verified.csv';confirmations=read_csv(cp) if cp.exists() else []
    interval_rows,interval_stats=interval_matches(transitions,events,confirmations)
    observed=gpu['index']['points'];reconstructed=gpu['historical_index']['points']
    for source,points in [('reconstructed',reconstructed),('observed',observed)]:
        for p in points:p.setdefault('vintage','historical' if source=='reconstructed' else 'final')
    gpue=[r for src,ps in [('reconstructed',reconstructed),('observed',observed)] for r in gpu_events(ps,src,events)]
    gpua=[r for src,ps in [('reconstructed',reconstructed),('observed',observed)] for r in gpu_average_windows(ps,src,events)]
    models=gpu_model_summary(gpu)
    tables={'token_transitions.csv':transitions,'token_series.csv':series,'token_providers.csv':providers,'token_monthly_links.csv':links,
        'token_monthly_pairs.csv':monthly_pairs,'token_event_pairs.csv':pairs,'token_event_sensitivity.csv':event_stats,
        'token_index_sensitivity.csv':sensitivities,'token_source_sensitivity.csv':sensitivity_events,
        'token_interval_matches.csv':interval_rows,'token_interval_summary.csv':interval_stats,
        'gpu_event_windows.csv':gpue,'gpu_average_windows.csv':gpua,'gpu_model_coverage.csv':models,
        'gpu_h100_series.csv':[dict(source=src,**r) for src,ps in [('reconstructed',reconstructed),('observed',observed)] for r in ps]}
    for name,rows in tables.items():write_csv(out/name,rows)
    summary=dict(analysis_version='0.3.0',scope='Full retrieved source snapshots, selected release list; descriptive only',
        source_sha256=hashes,events_sha256=sha256((root/'data/events/model_releases.csv').read_bytes()),
        events=dict(count=len(events),event_types=dict(Counter(e['event_type'] for e in events)),first=min(e['announcement_date'] for e in events),last=max(e['announcement_date'] for e in events)),
        token=stats,gpu=dict(observed=gpu_summary(observed),reconstructed=gpu_summary(reconstructed),model_count=len(gpu['models']),model_source_series=len(models),
            model_week_rows=sum(len(s['weeks']) for m in gpu['models'] for s in m['series']),
            per_source_model_rows={s:sum(r['all_rows'] for r in models if r['source']==s) for s in sorted({r['source'] for r in models})}),
        outputs={n:len(r) for n,r in tables.items()},caveats=['No causal effect or usage weighting estimated.','Capture intervals are not actual change dates.',
            'Same API names may route to new model revisions.','Selected release list is incomplete and event windows overlap.',
            'Sources are not independently verified provider transactions.'])
    write_json(out/'summary.json',summary);print(json.dumps(summary,ensure_ascii=False,indent=2));return summary


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source-dir',type=Path);args=p.parse_args();run(source_dir=args.source_dir)
