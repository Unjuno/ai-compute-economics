"""Reproducible descriptive pilot. Python 3.11+, standard library only.
Run from repository root: python -m analysis.pilot
No imputation, no causal claims. GPU series remain separate.
"""
from __future__ import annotations
import csv
import datetime as dt
import hashlib
import json
import statistics as st
from pathlib import Path
from src.pipeline import numeric, unique, read_csv, csv_bytes, atomic_write

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/pilot'
RESULTS = ROOT / 'analysis/results'
WEEK = dt.timedelta(weeks=1)


def day(s):
    d = dt.date.fromisoformat(s)
    if d.isoformat() != s:
        raise ValueError('Noncanonical date')
    return d


def read(path):
    return read_csv(path.read_bytes())[1]


def pct(before, after):
    before = numeric(before, positive=True)
    return 100 * (numeric(after) / before - 1)


def gpu_panel(rows, source):
    unique(rows, ['week_start'])
    panel = {}
    for r in rows:
        if r['source'] != source:
            raise ValueError('Mixed GPU provenance')
        d = day(r['week_start'])
        if d.weekday() != 0:
            raise ValueError('Not a Monday')
        n = int(r['providers'])
        if n < (4 if source == 'skypilot-catalog' else 8):
            raise ValueError('Too few providers')
        panel[d] = dict(index=numeric(r['index_base100'], positive=True), price=numeric(r['usd_per_gpu_hour'], positive=True), providers=n, vintage=r['vintage'])
    return dict(sorted(panel.items()))


def stats(panel):
    days = list(panel)
    final = [d for d in days if panel[d]['vintage'] != 'provisional']
    if not final:
        raise ValueError('No completed weeks')
    values = [panel[d]['index'] for d in final]
    p = [panel[d]['price'] for d in final]
    adjacent = [(panel[b]['index'] != panel[a]['index'], panel[b]['price'] != panel[a]['price']) for a,b in zip(final,final[1:]) if b-a == WEEK]
    return dict(rows=len(days), completed_weeks=len(final), first=str(days[0]), last=str(days[-1]), last_completed=str(final[-1]), missing_weeks=(days[-1]-days[0]).days//7+1-len(days), first_index=values[0], last_index=values[-1], index_change_pct=pct(values[0],values[-1]), first_median_usd=p[0], last_median_usd=p[-1], median_change_pct=pct(p[0],p[-1]), min_index=min(values), min_index_first_week=str(final[values.index(min(values))]), adjacent_completed_pairs=len(adjacent), index_change_weeks=sum(a for a,b in adjacent), median_change_weeks=sum(b for a,b in adjacent), providers_min=min(panel[d]['providers'] for d in final), providers_max=max(panel[d]['providers'] for d in final))


def gpu_event(panel, event, horizons=(0,1,2,4)):
    t=day(event['announcement_date']); w=t-dt.timedelta(days=t.weekday()); base=w-WEEK
    rows=[]
    for h in horizons:
        target=w+h*WEEK
        # Require entire intervening window and completed weeks; do not bridge gaps.
        available=all(base+k*WEEK in panel and panel[base+k*WEEK]['vintage']!='provisional' for k in range(h+2))
        row=dict(event_id=event['event_id'],model=event['model'],announcement_date=str(t),baseline_week=str(base),target_week=str(target),weeks_after_event_week=h,status='available' if available else 'insufficient_coverage',baseline_index='',target_index='',index_change_pct='',median_change_pct='',baseline_providers='',target_providers='')
        if available:
            a,b=panel[base],panel[target]
            row.update(baseline_index=a['index'],target_index=b['index'],index_change_pct=round(pct(a['index'],b['index']),6),median_change_pct=round(pct(a['price'],b['price']),6),baseline_providers=a['providers'],target_providers=b['providers'])
        rows.append(row)
    return rows


def token_validate(r):
    a,b=day(r['before_capture']),day(r['after_capture'])
    if a>=b: raise ValueError('Invalid capture interval')
    vals=[numeric(r[k]) for k in ['input_before','output_before','input_after','output_after']]
    i,o,j,p=vals
    kind='cut' if j<=i and p<=o and (j<i or p<o) else 'rise' if j>=i and p>=o and (j>i or p>o) else 'mixed' if (j-i)*(p-o)<0 else 'unchanged'
    if kind!=r['kind']: raise ValueError('Price direction mismatch')
    if r.get('confirmed_change_date'):
        c=day(r['confirmed_change_date'])
        if not a<c<=b or not r.get('confirmation_url','').startswith('https://'): raise ValueError('Invalid confirmed price date')
    return a,b


def relation(r,event_date,window_days):
    """Classify (before capture, after capture] vs (announcement day, announcement+N].
    Date precision is one day; same-day timing not known, hence excluded from strictly after.
    """
    a,b=token_validate(r); end=event_date+dt.timedelta(days=window_days)
    if r.get('confirmed_change_date'):
        c=day(r['confirmed_change_date'])
        return 'confirmed_in_window' if event_date<c<=end else 'outside_or_same_day'
    if b<=event_date or a>=end: return 'outside_or_same_day'
    if a>event_date and b<=end: return 'interval_inside_window'
    # A same-day capture cannot prove intraday ordering; leave uncertain.
    return 'possible_overlap_only'


def token_event(rows,event,window_days=42):
    t=day(event['announcement_date']); out=[]
    for r in rows:
        status=relation(r,t,window_days)
        if status=='outside_or_same_day': continue
        v=dict(event_id=event['event_id'],model_released=event['model'],announcement_date=str(t),window_days=window_days,classification=status)
        v.update(r)
        # Standard scenario: 75% input, 25% output. Not consumption-weighted.
        x=0.75*float(r['input_before'])+0.25*float(r['output_before'])
        y=0.75*float(r['input_after'])+0.25*float(r['output_after'])
        v['blended_change_pct']=round(pct(x,y),6) if x>0 else ''
        out.append(v)
    return out


def write(name,rows):
    if rows: atomic_write(RESULTS/name,csv_bytes(list(rows[0]),rows))


def main():
    events=read(ROOT/'data/pilot/model_releases_seed.csv')
    unique(events,['event_id'])
    rec=gpu_panel(read(DATA/'h100_reconstructed.csv'),'skypilot-catalog')
    obs=gpu_panel(read(DATA/'h100_observed.csv'),'gpueconomy')
    tokens=read(DATA/'token_change_examples.csv')
    unique(tokens,['provider','model','before_capture','after_capture'])
    for r in tokens: token_validate(r)
    ge=[dict(series=label,**row) for label,panel in [('reconstructed',rec),('observed',obs)] for e in events for row in gpu_event(panel,e)]
    te=[row for e in events for row in token_event(tokens,e)]
    summary={'scope':'manual public-table pilot; illustrative token subset; not causal','gpu':{'reconstructed':stats(rec),'observed':stats(obs)},'token_examples':len(tokens),'event_count':len(events),'event_windows':{'gpu_weeks':[0,1,2,4],'token_days':42},'source_file_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(DATA.glob('*.csv'))}}
    write('gpu_event_windows.csv',ge); write('token_event_overlaps.csv',te)
    atomic_write(RESULTS/'quality_summary.json',(json.dumps(summary,indent=2,sort_keys=True)+'\n').encode())
    print(json.dumps(summary,indent=2))
    for r in ge:
        if r['status']=='available' and r['series']=='reconstructed': print(r['model'],r['weeks_after_event_week'],r['index_change_pct'],r['median_change_pct'])
    print('Token possible/inside/confirmed rows:',len(te))

if __name__=='__main__': main()
