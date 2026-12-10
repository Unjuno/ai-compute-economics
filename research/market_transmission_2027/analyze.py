"""CP63: connect model-price observations and GPU market-state changes.
Fixed CP62 window; descriptive finite-sample associations, not inference/forecasts.
Python 3.12 stdlib only; no source acquisition."""
import argparse, calendar, collections as C, csv, datetime as dt, gzip, hashlib, io, json, math
from pathlib import Path

PINS={"market_periods.csv.gz":"01ccaca135f21f581c2ab6161d47f5225fa27d3c",
      "btc_daily.csv":"4b89f6bf04c64d78dd77bce0d11be1686fb1469e",
      "aligned_weekly_levels.csv":"c108c6e2eecb2d47a1b1c8699cd3c8cc8741d638",
      "final_event_register.csv.gz":"8b120410eaabb3101743174a2f48ed423f11a5c7",
      "cp62_published.json":"89d40fac37db3d42f5a668e5369a667aade4a5f3"}
MONTHS=[f"{y:04d}-{m:02d}" for y in (2025,2026) for m in range(1,13) if f"{y:04d}-{m:02d}"<="2026-07"]
GPUS=("H100 SXM","A100 SXM4")
MIN_N=8
def need(x,m):
    if not x:raise ValueError(m)
def mean(x):return math.fsum(x)/len(x)
def read(path,pin):
    b=path.read_bytes()
    need(hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()==pin,"blob pin: "+path.name)
    return b
def csvrows(b):return list(csv.DictReader(io.StringIO(b.decode())))
def logchange(a,b):return 100*math.log(b/a)
def pctlog(v):return 100*math.expm1(v/100)
def sign(v):return 0 if abs(v)<1e-10 else (1 if v>0 else -1)
def corr(x,y):
    if len(x)<MIN_N:return None
    mx,my=mean(x),mean(y);a=[v-mx for v in x];b=[v-my for v in y]
    aa,bb=math.fsum(v*v for v in a),math.fsum(v*v for v in b)
    if aa<=1e-24 or bb<=1e-24:return None
    return max(-1.,min(1.,math.fsum(v*w for v,w in zip(a,b))/math.sqrt(aa*bb)))
def ranks(x):
    order=sorted(range(len(x)),key=lambda i:x[i]);r=[0.]*len(x);i=0
    while i<len(x):
        j=i+1
        while j<len(x) and x[order[j]]==x[order[i]]:j+=1
        v=(i+j-1)/2+1
        for k in order[i:j]:r[k]=v
        i=j
    return r
def centered(x,g):
    bins=C.defaultdict(list)
    for v,k in zip(x,g):bins[k].append(v)
    mu={k:mean(v) for k,v in bins.items()}
    return [v-mu[k] for v,k in zip(x,g)]
def summarize(rows,x,y):
    q=[r for r in rows if r.get(x) is not None and r.get(y) is not None]
    n=len(q);xs=[r[x] for r in q];ys=[r[y] for r in q];era=[r["era"] for r in q]
    rho=corr(xs,ys);rank=corr(ranks(xs),ranks(ys)) if n else None
    loo=[corr(xs[:i]+xs[i+1:],ys[:i]+ys[i+1:]) for i in range(n)] if n>MIN_N else []
    loo=[r for r in loo if r is not None]
    return {"n":n,"months":[r["month"] for r in q],"pearson":rho,"spearman":rank,
            "within_era_pearson":corr(centered(xs,era),centered(ys,era)) if n else None,
            "loo_range":[min(loo),max(loo)] if loo else None,
            "backfill_pearson":corr([r[x] for r in q if r["era"]=="backfill"],[r[y] for r in q if r["era"]=="backfill"]),
            "era_counts":dict(sorted(C.Counter(era).items())),
            "status":"DESCRIPTIVE" if rho is not None else "WITHHELD_SUPPORT_OR_CONSTANT"}
def gpu_states(rows):
    levels={}
    for r in rows:
        m=r["period_start"][:7];g=r["gpu_name"]
        if r["frequency"]!="monthly" or m not in MONTHS or g not in GPUS:continue
        need((g,m) not in levels,"duplicate GPU month")
        days=calendar.monthrange(int(m[:4]),int(m[5:]))[1]
        era=r["stratum_source_instances"]
        if r["complete_calendar_count"]!="True" or int(r["calendar_days"])!=days or int(r["observed_count_days"])!=days or int(r["rented_price_observed_days"])!=days or int(r["available_price_observed_days"])!=days or era not in ("backfill","vastai-exporter:8622"):continue
        R=float(r["mean_rented_state_count"]);A=float(r["mean_available_state_count"]);S=float(r["mean_total_observed_count"])
        pr=float(r["rented_offer_usd_per_gpu_hour"]);pa=float(r["available_offer_usd_per_gpu_hour"])
        need(min(R,A,S,pr,pa)>0,"positive levels");need(abs(R+A-S)<1e-7,"count sum")
        u=R/S;need(abs(u-float(r["ratio_mean_rented_to_mean_total"]))<1e-8,"rented share")
        P=u*pr+(1-u)*pa
        levels[g,m]={"era":era,"rented":R,"available":A,"stock":S,"share":u,"rented_price":pr,"available_price":pa,"composite":P}
    links={};omitted=[]
    for m0,m1 in zip(MONTHS,MONTHS[1:]):
        rs={}
        for g in GPUS:
            a,b=levels.get((g,m0)),levels.get((g,m1))
            if a is None or b is None or a["era"]!=b["era"]:continue
            z={"era":a["era"]}
            for k in ("rented","available","stock","share","rented_price","available_price","composite"):
                z[k]=logchange(a[k],b[k])
            need(abs(z["rented"]-z["stock"]-z["share"])<1e-10,"stock share identity")
            z["share_pp"]=100*(b["share"]-a["share"])
            W=(a["share"]+b["share"])/2
            price=W*(b["rented_price"]-a["rented_price"])+(1-W)*(b["available_price"]-a["available_price"])
            mix=(b["share"]-a["share"])*((a["rented_price"]+b["rented_price"])-(a["available_price"]+b["available_price"]))/2
            total=b["composite"]-a["composite"]
            need(abs(total-price-mix)<1e-12,"state price decomposition")
            z.update({"composite_pct":100*total/a["composite"],"state_price_pp":100*price/a["composite"],"state_mix_pp":100*mix/a["composite"]})
            rs[g]=z
        if len(rs)!=2:omitted.append({"month":m1,"reason":"incomplete month or source regime boundary"});continue
        need(rs[GPUS[0]]["era"]==rs[GPUS[1]]["era"],"paired regime")
        links[m1]=rs
    return levels,links,omitted
def btc_months(rows):
    d=C.defaultdict(list)
    for r in rows:
        t=r["date_utc"];m=t[:7]
        if m in MONTHS:d[m].append((t,float(r["HashRate_TH_s"]),float(r["PriceUSD_USD_per_BTC"])))
    result={}
    for m in MONTHS:
        y,k=map(int,m.split("-"));n=calendar.monthrange(y,k)[1]
        need(sorted(t for t,_,_ in d[m])==[f"{m}-{i:02d}" for i in range(1,n+1)],"BTC calendar")
        result[m]={"btc_hash":mean([h for _,h,_ in d[m]]),"btc_usd":mean([p for _,_,p in d[m]])}
    return result
def features(cp,events,weekly,btc):
    near=C.defaultdict(list)
    for r in cp["analysis"]["near_release_models"]:near[r["month"]].append(r)
    need(sum(map(len,near.values()))==224,"near cohort")
    gaps={r["month"]:r for r in cp["cohort_month_audit"]["same_month_price"]["1"]["strata"]}
    tr={r["month"]:r for r in cp["analysis"]["monthly"]};need(set(tr)==set(MONTHS[1:]),"CP62 month labels")
    main=C.defaultdict(lambda:C.defaultdict(set))
    for r in events:
        m=r["event_date"][:7];role=r["broad_role"]
        if m in MONTHS and role in ("open_weight_release","closed_service_candidate"):
            main[m][role].add(r["org_day_cluster"])
    mon={}
    for r in sorted(weekly,key=lambda r:r["week_ending"]):
        if r["week_ending"][:7] in MONTHS:mon[r["week_ending"][:7]]=r
    result={}
    for m0,m1 in zip(MONTHS,MONTHS[1:]):
        n=near[m1];op=sum(r["open_weights"] is True for r in n);cl=sum(r["open_weights"] is False for r in n)
        need(op+cl==len(n),"binary weights")
        e=main[m1]["open_weight_release"];f=main[m1]["closed_service_candidate"]
        a,b=tr[m1]["entry_counts"],tr[m1]["exit_counts"]
        x={"near_total":len(n),"near_open":op,"near_not_open":cl,"near_open_balance":op-cl,
           "near_open_share":op/len(n) if n else None,
           "near_open_price_gap":100*gaps[m1]["open_minus_not_open_log"] if m1 in gaps else None,
           "registry_main_clusters":len(e|f),"registry_open_balance":len(e)-len(f),
           "registry_open_clusters":len(e),"registry_closed_clusters":len(f),
           "registered_mixed_clusters":len(e&f),
           "external_matched_price":100*tr[m1]["log_parts"]["matched"],
           "external_entry_composition":100*math.fsum(v for k,v in tr[m1]["log_parts"].items() if k.startswith("in_")),
           "external_exit_composition":100*math.fsum(v for k,v in tr[m1]["log_parts"].items() if k.startswith("out_")),
           "external_new_keys":tr[m1]["n_new"],"external_gone_keys":tr[m1]["n_gone"],
           "external_first_metadata_missing":a.get("first_model_metadata_missing",0),
           "token_sensitivity":logchange(float(mon[m0]["token_sensitivity"]),float(mon[m1]["token_sensitivity"])),
           "token_raw":logchange(float(mon[m0]["token_raw"]),float(mon[m1]["token_raw"])),
           "btc_hash":logchange(btc[m0]["btc_hash"],btc[m1]["btc_hash"]),
           "btc_usd":logchange(btc[m0]["btc_usd"],btc[m1]["btc_usd"])}
        result[m1]=x
    return result
def coverage_diagnostics(panel):
    results={}
    for g in GPUS:
        rows=[{"month":z["month"],**z["features"],**z["gpu"][g]} for z in panel if z["gpu"] is not None]
        for r in rows:
            need(r["external_new_keys"]>0,"new key denominator")
            r["near_per_new"]=r["near_total"]/r["external_new_keys"]
        xx=[r["near_total"] for r in rows];yy=[r["rented_price"] for r in rows];z=[r["external_new_keys"] for r in rows]
        def residual(v,z):
            zv=[w-mean(z) for w in z];vv=[w-mean(v) for w in v];den=math.fsum(w*w for w in zv)
            need(den>0,"coverage residual denominator")
            b=math.fsum(x*y for x,y in zip(zv,vv))/den
            rr=[v-b*x for v,x in zip(vv,zv)]
            need(abs(math.fsum(x*y for x,y in zip(rr,zv)))<1e-8,"coverage orthogonality")
            return rr
        rxy=corr(xx,yy);rxz=corr(xx,z);ryz=corr(yy,z)
        partial=corr(residual(xx,z),residual(yy,z));check=(rxy-rxz*ryz)/math.sqrt((1-rxz**2)*(1-ryz**2))
        need(abs(partial-check)<1e-12,"partial identity")
        influence=[{"omitted":row["month"],"pearson":summarize([r for r in rows if r is not row],"near_total","rented_price")["pearson"]} for row in rows]
        results[g]={"n":len(rows),"near_total_vs_new_keys":rxz,"near_total_vs_registry_clusters":corr(xx,[r["registry_main_clusters"] for r in rows]),"near_total_vs_missing_metadata_first_keys":corr(xx,[r["external_first_metadata_missing"] for r in rows]),"new_keys_vs_gpu_price":ryz,"near_total_price_partial_on_new_keys":partial,"near_per_new_vs_gpu_price":summarize(rows,"near_per_new","rented_price"),"leave_one_month":influence,"omit_2026_05":summarize([r for r in rows if r["month"]!="2026-05"],"near_total","rented_price")}
    return results
def run(inputs):
    b={k:read(Path(v),PINS[k]) for k,v in inputs.items()}
    cp=json.loads(b["cp62_published.json"]);need(cp["checkpoint"]=="62","CP62")
    levels,links,omitted=gpu_states(csvrows(gzip.decompress(b["market_periods.csv.gz"])))
    btc=btc_months(csvrows(b["btc_daily.csv"]))
    F=features(cp,csvrows(gzip.decompress(b["final_event_register.csv.gz"])),csvrows(b["aligned_weekly_levels.csv"]),btc)
    predictors=("near_total","near_open_balance","near_open_share","near_open_price_gap","registry_main_clusters","registry_open_balance","external_matched_price","external_entry_composition","external_exit_composition","token_sensitivity","btc_hash","btc_usd")
    primary=("rented_price","rented","stock","share_pp","state_price_pp","state_mix_pp")
    associations={};lags={};internal={};regime_summary={};quadrants={};panel=[]
    for m in MONTHS[1:]:
        panel.append({"month":m,"features":F[m],"gpu":links.get(m)})
    for g in GPUS:
        rows=[{"month":m,**F[m],**links[m][g]} for m in sorted(links)]
        associations[g]={x:{y:summarize(rows,x,y) for y in primary} for x in predictors}
        internal[g]={x:summarize(rows,x,"rented_price") for x in ("rented","stock","share","share_pp","available")}
        q=C.Counter()
        for r in rows:
            ps,rs=sign(r["rented_price"]),sign(r["rented"])
            label="same_positive" if ps==rs==1 else "same_negative" if ps==rs==-1 else "price_up_rented_down" if (ps,rs)==(1,-1) else "price_down_rented_up" if (ps,rs)==(-1,1) else "zero"
            q[label]+=1
        quadrants[g]=dict(sorted(q.items()))
        regime_summary[g]={}
        for era in ("backfill","vastai-exporter:8622"):
            sub=[r for r in rows if r["era"]==era]
            d={k:math.fsum(r[k] for r in sub) for k in ("rented_price","rented","stock","share")}
            need(abs(d["rented"]-d["stock"]-d["share"])<1e-9,"regime identity")
            regime_summary[g][era]={"n_links":len(sub),"first_link":sub[0]["month"],"last_link":sub[-1]["month"],
                  "cumulative_pct":{k:pctlog(v) for k,v in d.items()},
                  "mean_abs_state_price_pp":mean([abs(r["state_price_pp"]) for r in sub]),
                  "mean_abs_state_mix_pp":mean([abs(r["state_mix_pp"]) for r in sub])}
        # Common sample across three target offsets; no compressed calendar lags.
        lags[g]={}
        for x in ("near_total","near_open_balance","near_open_price_gap","registry_main_clusters","registry_open_balance","external_matched_price"):
            rr=[]
            for i,m in enumerate(MONTHS[1:-1],1):
                mm=MONTHS[i-1:i+2]
                if len(mm)!=3 or F[m][x] is None or not all(z in links for z in mm):continue
                if len({links[z][g]["era"] for z in mm})!=1:continue
                r={"month":m,"era":links[m][g]["era"],x:F[m][x]}
                for d,z in zip((-1,0,1),mm):
                    for y in ("rented_price","rented"):r[f"{y}_{d}"]=links[z][g][y]
                rr.append(r)
            lags[g][x]={y:{str(d):summarize(rr,x,f"{y}_{d}") for d in (-1,0,1)} for y in ("rented_price","rented")}
    return {"schema_version":1,"checkpoint":"63","scope":"Retrospective monthly alignment; no causal effects, significance tests or forecasts.","period":[MONTHS[0],MONTHS[-1]],"input_git_blobs":PINS,"min_n_for_descriptive_r":MIN_N,"monthly_panel":panel,"excluded_gpu_links":omitted,"gpu_valid_link_count":len(links),"associations":associations,"lag_sensitivity_same_months":lags,"gpu_internal_associations":internal,"coverage_diagnostics":coverage_diagnostics(panel),"price_rented_sign_quadrants":quadrants,"regime_summary":regime_summary,
       "limits":["CP62 observations selected by later metadata, near-release counts are not release census","GPU counts and shares are marketplace gauges, not market-wide supply/demand or utilization","No monthly price splice across missing source boundary","Monthly label association does not establish ordering within a month; future outcome diagnostic is not real-time forecast","All specifications exploratory; small dependent sample; no confidence intervals; no selection by significance","No raw source response redistributed"]}
def main():
    p=argparse.ArgumentParser();p.add_argument("--inputs",type=Path,required=True,help="directory with five pinned files named as PINS");p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    v=run({k:a.inputs/k for k in PINS});a.output.write_text(json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n")
if __name__=="__main__":main()
