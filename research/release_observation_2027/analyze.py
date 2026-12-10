"""CP62: distinguish endpoint observation turnover from documented release dates.
Fixed CP60 archive and CP61 filter. Retrospective, descriptive; not causal.
"""
import argparse, collections as C, csv, datetime as dt, gzip, hashlib, io, json, math, re, sys, tempfile, unicodedata
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"measurement_bridge_2027"))
import analyze as a

REG_BLOB="8b120410eaabb3101743174a2f48ed423f11a5c7"
def check(x,m):
    if not x: raise ValueError(m)
def mean(x):return math.fsum(x)/len(x)
def median(x):
    x=sorted(x);n=len(x)
    return (x[(n-1)//2]+x[n//2])/2 if n else None
def lp(r):return math.log(a.price(r,.75))
def pct(x):return 100*math.expm1(x)
def norm(s):return re.sub(r"[\s_-]+","",unicodedata.normalize("NFKC",s).casefold())
def date(s):
    try:return dt.date.fromisoformat(s)
    except (ValueError,TypeError):return None
def archive_date(s):
    if not isinstance(s,str):return None
    if re.fullmatch(r"\d{8}(\d{6})?",s):
        try:return dt.datetime.strptime(s[:8],"%Y%m%d").date()
        except ValueError:return None
    return date(s[:10])
def mi(s):return 12*int(s[:4])+int(s[5:7])
def load_extra(files):
    import duckdb
    check(duckdb.__version__=="1.4.4","duckdb")
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/"panel.parquet";p.write_bytes(files["bundle/data/panel/panel.parquet"])
        c=duckdb.connect(":memory:");c.execute("SET threads=1")
        rows=c.execute("select model_id, reasoning_effort,provider,channel,source,month,model_release_date,open_weights,archive_timestamp from read_parquet(?)",[str(p)]).fetchall();c.close()
    meta=C.defaultdict(set);timing=C.defaultdict(set);direct=C.Counter()
    for model,eff,p,ch,s,m,d,o,t in rows:
        if date(d) is not None and isinstance(o,bool):
            meta[model].add((d,o));direct[s]+=1
        k=(model,eff or "default",p,ch,s)
        timing[(m,k)].add(t)
    good={k:next(iter(v)) for k,v in meta.items() if len(v)==1}
    return good,timing,{"metadata_model_ids":len(meta),"ambiguous_metadata_model_ids":len(meta)-len(good),"direct_metadata_rows_by_source":dict(direct)}
def load_registry(path,files,cw):
    b=Path(path).read_bytes()
    check(hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()==REG_BLOB,"registry git pin")
    rows=list(csv.DictReader(io.StringIO(gzip.decompress(b).decode())))
    check(len(rows)==292,"registry count")
    dev=C.defaultdict(set)
    for r in a.csvrows(files["bundle/data/panel/model_developer.csv"]):
        if r["developer"]:dev[r["model_id"]].add(r["developer"])
    ev=C.defaultdict(list)
    for r in rows:
        if r["broad_role"] in ("open_weight_release","closed_service_candidate") and date(r["event_date"]):
            ev[(norm(r["organization"]),norm(r["model_family"]))].append(r)
    linked={}
    for key,r in cw.items():
        mid=r["theta_model_id"]
        if len(dev[mid])!=1:continue
        d=next(iter(dev[mid]))
        candidates=ev.get((norm(d),norm(mid)),[])
        if len(candidates)==1:linked[key]=candidates[0]
    return linked
def classify_first_model(k,m,meta,timing):
    if k[0] not in meta:return "metadata_missing",None
    ds,ow=meta[k[0]];d=date(ds);ts=timing.get((m,k),set())
    if len(ts)!=1:return "archive_time_ambiguous",None
    ad=archive_date(next(iter(ts)))
    if ad is None or ad.strftime("%Y-%m")!=m:return "archive_time_ambiguous",None
    lag=(ad-d).days
    if lag<0:return "capture_before_reported_release",lag
    md=mi(m)-mi(ds[:7])
    if md in (0,1):return "release_same_or_next_month",lag
    return "release_at_least_two_months_earlier",lag
def main_calc(panel,meta,timing,registry):
    months=a.MONTHS
    seen=set(panel[months[0]])
    seen_models={k[0] for k in seen}
    transitions=[];first=[];entries_tot=C.Counter();exit_tot=C.Counter()
    # For each new key, classify relative to first month of the fixed window.
    for i,(m0,m1) in enumerate(zip(months,months[1:]),1):
        A,B=panel[m0],panel[m1]; common=sorted(set(A)&set(B))
        new=sorted(set(B)-set(A));gone=sorted(set(A)-set(B))
        ca=mean([lp(A[k]) for k in common]);cb=mean([lp(B[k]) for k in common])
        ma=mean([lp(A[k]) for k in sorted(A)]);mb=mean([lp(B[k]) for k in sorted(B)])
        en=C.defaultdict(list);ex=C.defaultdict(list)
        baseline=C.defaultdict(list)
        for k in common:baseline[k[2]].append(lp(B[k]))
        for k in new:
            if k in seen:typ="returning_endpoint"
            elif k[0] in seen_models:typ="new_endpoint_existing_model_id"
            else:
                typ,lag=classify_first_model(k,m1,meta,timing)
                md=meta.get(k[0]);reg=registry.get(k[:2])
                row={"month":m1,"key":list(k),"category":typ,"lag_days":lag,"open_weights":md[1] if md else None,
                     "relative_incumbent_log":lp(B[k])-mean(baseline[k[2]]) if baseline[k[2]] else None,
                     "registry_event_id":reg["event_id"] if reg else None,"registry_date":reg["event_date"] if reg else None,
                     "registry_role":reg["broad_role"] if reg else None,
                     "metadata_date":md[0] if md else None}
                # Require all intermediate calendar months to be supported.
                for h in (1,3):
                    future=months[i+1:i+h+1]
                    row["followup_"+str(h)] = lp(panel[future[-1]][k])-lp(B[k]) if len(future)==h and all(k in panel[z] for z in future) else None
                first.append(row)
                typ="first_model_"+typ
            en[typ].append(lp(B[k]));entries_tot[typ]+=1
        future_union=set().union(*(set(panel[z]) for z in months[i+1:]))
        end_models={k[0] for k in B}
        for k in gone:
            if k in future_union:typ="temporarily_absent_key"
            elif k[0] in end_models:typ="no_return_key_model_still_observed"
            else:typ="no_return_key_model_absent"
            ex[typ].append(lp(A[k]));exit_tot[typ]+=1
        parts={"matched":cb-ca}
        for typ,x in sorted(en.items()):parts["in_"+typ]=len(x)/len(B)*(mean(x)-cb)
        for typ,x in sorted(ex.items()):parts["out_"+typ]=len(x)/len(A)*(ca-mean(x))
        check(abs(math.fsum(parts.values())-(mb-ma))<1e-12,"monthly decomposition")
        transitions.append({"month":m1,"n_start":len(A),"n_end":len(B),"n_common":len(common),
             "n_new":len(new),"n_gone":len(gone),"entry_counts":{k:len(v) for k,v in sorted(en.items())},
             "exit_counts":{k:len(v) for k,v in sorted(ex.items())},"log_parts":parts,"overall_log":mb-ma})
        seen.update(B);seen_models.update(k[0] for k in B)
    total=C.defaultdict(list)
    for r in transitions:
        for k,v in r["log_parts"].items():total[k].append(v)
    totals={k:math.fsum(v) for k,v in sorted(total.items())}
    overall=mean([lp(panel[months[-1]][k]) for k in sorted(panel[months[-1]])])-mean([lp(panel[months[0]][k]) for k in sorted(panel[months[0]])])
    check(abs(math.fsum(totals.values())-overall)<1e-12,"telescoping decomposition")
    check(sum(entries_tot.values())==sum(r["n_new"] for r in transitions),"entry count")
    check(sum(exit_tot.values())==sum(r["n_gone"] for r in transitions),"exit count")
    # Count source model ids once per first-observation month. All endpoints for that ID
    # may differ in archive timestamps; keep mixed timing classes explicit.
    by=C.defaultdict(list)
    for r in first:by[r["key"][0]].append(r)
    check(all(len({r["month"] for r in x})==1 for x in by.values()),"first model month")
    classes=C.Counter()
    for x in by.values():
        cls={r["category"] for r in x}
        classes[next(iter(cls)) if len(cls)==1 else "mixed_endpoint_timing"]+=1
    # Scope of release-near price comparison: only exact model IDs with metadata
    # and every newly observed endpoint agreeing with the near-release classification.
    # Compare model-level equally weighted mean log-relative price to continuing
    # endpoint prices of the same source provider label. Not matched quality.
    near=[]
    for mid,x in sorted(by.items()):
        if not all(r["category"]=="release_same_or_next_month" for r in x):continue
        ow={r["open_weights"] for r in x};check(len(ow)==1 and None not in ow,"weights flag")
        rel=[r["relative_incumbent_log"] for r in x if r["relative_incumbent_log"] is not None]
        z={"source_model_id":mid,"month":x[0]["month"],"open_weights":next(iter(ow)),
           "n_initial_keys":len(x),"n_reference_keys":len(rel),"relative_incumbent_log":mean(rel) if rel else None,
           "metadata_date":x[0]["metadata_date"]}
        for h in (1,3):
            f=[r["followup_"+str(h)] for r in x if r["followup_"+str(h)] is not None]
            z["n_followup_"+str(h)]=len(f);z["followup_"+str(h)]=mean(f) if f else None
        near.append(z)
    groups={}
    for label,flag in (("source_open_weights",True),("source_not_open_weights",False)):
        x=[r for r in near if r["open_weights"] is flag]
        d={"models":len(x),"initial_keys":sum(r["n_initial_keys"] for r in x)}
        for f in ("relative_incumbent_log","followup_1","followup_3"):
            support=[r[f] for r in x if r[f] is not None]
            d[f]={"n_models":len(support),"geometric_mean_relative_pct":pct(mean(support)) if support else None,
                  "median_model_log_relative_pct":pct(median(support)) if support else None}
        groups[label]=d
    # Registry match is only exact string/date context; do not assert service availability.
    reg=[r for r in first if r["registry_event_id"]]
    both=[r for r in reg if r["metadata_date"]]
    eq=[r for r in both if r["metadata_date"]==r["registry_date"]]
    compare={"first_observation_keys_with_exact_registry_context":len(reg),
             "unique_registry_events":len({r["registry_event_id"] for r in reg}),
             "both_metadata_and_registry_keys":len(both),"exact_date_agreement_keys":len(eq),
             "exact_date_disagreement_keys":len(both)-len(eq),
             "date_agreement_distinct_events":len({r["registry_event_id"] for r in eq}),
             "context_rows":[r for r in reg]}
    return {"monthly":transitions,"aggregate":{"entry_counts":dict(entries_tot),"exit_counts":dict(exit_tot),
         "log_parts":totals,"overall_log":overall,"overall_pct":pct(overall),"matched_chain_pct":pct(totals["matched"])},
         "first_observed_model_ids":len(by),"first_observed_endpoint_keys":len(first),"model_timing_classes":dict(classes),
         "near_release_models":near,"near_release_groups":groups,"registry_context":compare}
def cohort_month_audit(panel,cw,near):
    rows=[]
    for r in near:
        ks=[k for k in panel[r["month"]] if k[0]==r["source_model_id"]]
        check(len(ks)==1,"near-release key multiplicity")
        k=ks[0];q=cw.get(k[:2])
        rows.append({"month":r["month"],"provider":k[2],"open":r["open_weights"],
            "logprice":lp(panel[r["month"]][k]),"rel":r["relative_incumbent_log"],
            "theta":float(q["theta"]) if q else None,
            "followup_1":r["followup_1"],"followup_3":r["followup_3"]})
    def strata(rows,field,min_per_group=1):
        bins=C.defaultdict(list)
        for r in rows:
            if r[field] is not None:bins[(r["month"],r["provider"])].append(r)
        out=[]
        for (m,p),rs in sorted(bins.items()):
            op=[r[field] for r in rs if r["open"]];cl=[r[field] for r in rs if not r["open"]]
            if min(len(op),len(cl))<min_per_group:continue
            out.append({"month":m,"provider":p,"open_n":len(op),"not_open_n":len(cl),"open_minus_not_open_log":mean(op)-mean(cl)})
        return out
    def summary(rows,field,minimum):
        ss=strata(rows,field,minimum)
        if not ss:return {"status":"WITHHELD","common_strata":0}
        ds=[r["open_minus_not_open_log"] for r in ss]
        est=mean(ds);loo=[pct(mean(ds[:i]+ds[i+1:])) for i in range(len(ds))] if len(ds)>1 else []
        return {"status":"DESCRIPTIVE","common_strata":len(ds),"open_n":sum(r["open_n"] for r in ss),"not_open_n":sum(r["not_open_n"] for r in ss),
            "equal_stratum_open_vs_not_open_pct":pct(est),"median_stratum_pct":pct(median(ds)),"negative_strata":sum(x<0 for x in ds),
            "loo_pct_range":[min(loo),max(loo)] if loo else None,"strata":ss}
    # On exact crosswalk support, estimate open-minus-not-open log-price
    # contrast with common (month,provider) FE; same rows without/with theta.
    # Equal endpoint weights, no inference or causal interpretation.
    def fit(rs):
        bins=C.defaultdict(list)
        for r in rs:
            if r["theta"] is not None:bins[(r["month"],r["provider"])].append(r)
        groups=[x for _,x in sorted(bins.items()) if {r["open"] for r in x}=={False,True}]
        n0=sum(not r["open"] for x in groups for r in x);n1=sum(r["open"] for x in groups for r in x)
        if min(n0,n1)<10 or len(groups)<3:return {"status":"WITHHELD_SUPPORT","not_open_n":n0,"open_n":n1,"common_strata":len(groups)}
        res=[]
        for x in groups:
            dm=mean([float(r["open"]) for r in x]);qm=mean([r["theta"] for r in x]);ym=mean([r["logprice"] for r in x])
            res.extend((float(r["open"])-dm,r["theta"]-qm,r["logprice"]-ym) for r in x)
        dd=math.fsum(d*d for d,q,y in res);dq=math.fsum(d*q for d,q,y in res);qq=math.fsum(q*q for d,q,y in res);dy=math.fsum(d*y for d,q,y in res);qy=math.fsum(q*y for d,q,y in res)
        if dd<=0 or qq<=0 or dd*qq-dq*dq<=1e-12*dd*qq:return {"status":"WITHHELD_SINGULAR","not_open_n":n0,"open_n":n1,"common_strata":len(groups)}
        b=(qy-dq*dy/dd)/(qq-dq*dq/dd);adj=(dy-dq*b)/dd;un=dy/dd
        check(abs(adj-(dy-dq*qy/qq)/(dd-dq*dq/qq))<1e-10,"FWL")
        return {"status":"DESCRIPTIVE","not_open_n":n0,"open_n":n1,"common_strata":len(groups),
                "unadjusted_pct":pct(un),"quality_adjusted_pct":pct(adj),"quality_slope":b,
                "quality_range_open":[min(r["theta"] for x in groups for r in x if r["open"]),max(r["theta"] for x in groups for r in x if r["open"])],
                "quality_range_not_open":[min(r["theta"] for x in groups for r in x if not r["open"]),max(r["theta"] for x in groups for r in x if not r["open"])],
                "gram":{"dd":dd,"dq":dq,"qq":qq,"dy":dy,"qy":qy}}
    qs=[r for r in rows if r["theta"] is not None]
    lo=max(min(r["theta"] for r in qs if r["open"]==b) for b in (False,True));hi=min(max(r["theta"] for r in qs if r["open"]==b) for b in (False,True))
    within=C.defaultdict(list)
    for r in qs:within[(r["month"],r["provider"])].append(r)
    local=[]
    for x in within.values():
        if {r["open"] for r in x}!={False,True}:continue
        l=max(min(r["theta"] for r in x if r["open"]==b) for b in (False,True));h=min(max(r["theta"] for r in x if r["open"]==b) for b in (False,True))
        local.extend(r for r in x if l<=r["theta"]<=h)
    return {"provider_counts":dict(C.Counter(r["provider"] for r in rows)),"same_month_price":{str(n):summary(rows,"logprice",n) for n in (1,2,3)},
       "same_month_relative_incumbent":summary(rows,"rel",1),"same_month_followup_1":summary(rows,"followup_1",1),
       "same_month_followup_3":summary(rows,"followup_3",1),"strict_quality_full":fit(qs),
       "strict_quality_global_overlap":{"range":[lo,hi],"fit":fit([r for r in qs if lo<=r["theta"]<=hi])},
       "strict_quality_within_stratum_overlap":fit(local)}

def main():
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--registry",type=Path,required=True);p.add_argument("--output",type=Path,required=True);x=p.parse_args()
    f=a.read_archive(x.archive);raw=a.load_panel(f);panel,_=a.filter_panel(raw);cw,_,_,_=a.crosswalk(f)
    meta,timing,receipt=load_extra(f);reg=load_registry(x.registry,f,cw)
    ids={k[0] for m in a.MONTHS for k in panel[m]}
    receipt.update({"eligible_distinct_source_model_ids":len(ids),"literal_id_metadata_matches":len(ids&set(meta)),
        "strict_crosswalk_registry_context_keys":len(reg)})
    result={"schema_version":1,"checkpoint":"62","date_jst":"2026-12-10","runtime":{"python":"3.12","duckdb":"1.4.4","threads":1},
      "archive_sha256":a.ZIP_SHA,"registry_git_blob":REG_BLOB,"base_cp60_analyzer_sha256":hashlib.sha256(Path(a.__file__).read_bytes()).hexdigest(),
      "metadata_audit":receipt,"analysis":main_calc(panel,meta,timing,reg),
      "limits":["Observation window left/right censoring; no full release census","Later model metadata joined by literal ID; aliases and launch-date correctness not guaranteed","Same/next month and archive date criteria are operational, not launch availability proof","Provider/source labels and cohort selection; no fixed-quality comparator","Price comparisons equal-weight by model ID, not user or transaction weights","Registry context requires exact normalized organization and model name with strict upstream crosswalk, unique primary event; not independently verified access","No causal estimate, inference interval or prospective forecast"]}
    result["cohort_month_audit"]=cohort_month_audit(panel,cw,result["analysis"]["near_release_models"])
    x.output.write_text(json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n")
if __name__=="__main__":main()
