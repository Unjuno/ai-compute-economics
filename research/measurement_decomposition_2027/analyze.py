"""CP61 exploratory measurement decomposition; CP60 archive and filter unchanged.
Run from source root: PYTHONPATH=research/measurement_bridge_2027 python ...
Only descriptive contrasts. No source downloads, model selection by significance,
causal effects or statistical coverage claims.
"""
import argparse, collections as co, hashlib, json, math, sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"measurement_bridge_2027"))
import analyze as a

def check(x,msg):
    if not x: raise ValueError(msg)

def mean(v):
    return math.fsum(v)/len(v)

def avg(v):
    return mean(v) if v else None

def pct(x):
    return 100*math.expm1(x)

def logprice(r,w=.75):
    return math.log(a.price(r,w))

def split(panel,w):
    A,B=panel[a.START],panel[a.END]
    common=sorted(set(A)&set(B))
    entry=sorted(set(B)-set(A));exit=sorted(set(A)-set(B))
    ma=mean([logprice(A[k],w) for k in sorted(A)])
    mb=mean([logprice(B[k],w) for k in sorted(B)])
    ca=mean([logprice(A[k],w) for k in common])
    cb=mean([logprice(B[k],w) for k in common])
    d={"overall":mb-ma,"matched":cb-ca,"entry":mb-cb,"exit":ca-ma}
    check(abs(d["overall"]-sum(d[k] for k in ("matched","entry","exit")))<1e-12,"endpoint decomposition")
    # Check equivalent weighted-entry and exit formula, independent of reference means.
    en=len(entry)/len(B)*(mean([logprice(B[k],w) for k in entry])-cb)
    ex=len(exit)/len(A)*(ca-mean([logprice(A[k],w) for k in exit]))
    check(abs(en-d["entry"])<1e-12 and abs(ex-d["exit"])<1e-12,"weighted entry/exit")
    model_a={k[0] for k in A};model_b={k[0] for k in B}
    return {"start":len(A),"end":len(B),"matched":len(common),"entry_keys":len(entry),"exit_keys":len(exit),
        "entry_key_model_not_in_start":sum(k[0] not in model_a for k in entry),
        "exit_key_model_not_in_end":sum(k[0] not in model_b for k in exit),
        "log_parts":d,"overall_pct":pct(d["overall"]),"matched_pct":pct(d["matched"]),
        "geometric_prices_usd_per_million":{"start":math.exp(ma),"end":math.exp(mb),"matched_start":math.exp(ca),"matched_end":math.exp(cb)},
        "entry_exit_group_log_means":{"entry":mean([logprice(B[k],w) for k in entry]),"exit":mean([logprice(A[k],w) for k in exit])}}

def provider_mix(panel,w):
    A,B=panel[a.START],panel[a.END];groups={}
    for m,rows in ((a.START,A),(a.END,B)):
        g=co.defaultdict(list)
        for k,r in sorted(rows.items()): g[k[2]].append(logprice(r,w))
        groups[m]=g
    L,R=groups[a.START],groups[a.END];common=sorted(set(L)&set(R))
    n0=sum(len(L[p]) for p in common);n1=sum(len(R[p]) for p in common)
    details=[]
    for p in common:
        s0,s1=len(L[p])/n0,len(R[p])/n1
        x0,x1=mean(L[p]),mean(R[p])
        details.append({"provider":p,"n_start":len(L[p]),"n_end":len(R[p]),"share_start":s0,"share_end":s1,
                        "logmean_start":x0,"logmean_end":x1,"within":.5*(s0+s1)*(x1-x0),
                        "mix":.5*(x0+x1)*(s1-s0)})
    y0=math.fsum(x["share_start"]*x["logmean_start"] for x in details)
    y1=math.fsum(x["share_end"]*x["logmean_end"] for x in details)
    within=math.fsum(x["within"] for x in details);mix=math.fsum(x["mix"] for x in details)
    check(abs(y1-y0-within-mix)<1e-12,"provider midpoint decomposition")
    # non-common providers are omitted from midpoint decomposition, added back separately.
    all0=mean([v for p in sorted(L) for v in L[p]]);all1=mean([v for p in sorted(R) for v in R[p]])
    outside0=y0-all0;outside1=all1-y1
    check(abs(all1-all0-(within+mix+outside0+outside1))<1e-12,"all provider decomposition")
    return {"n_common_provider_labels":len(common),"common_rows":[n0,n1],
        "only_start_labels":sorted(set(L)-set(R)),"only_end_labels":sorted(set(R)-set(L)),
        "log_parts":{"within":within,"mix":mix,"start_outside":outside0,"end_outside":outside1,"overall":all1-all0},
        "providers":details}

def balanced(panel,w):
    sets=[set(panel[m]) for m in a.MONTHS]
    both=sorted(sets[0]&sets[-1]);allm=sorted(set.intersection(*sets))
    def summarize(keys):
        if not keys:return {"n":0,"pct":None}
        total=mean([logprice(panel[a.END][k],w)-logprice(panel[a.START][k],w) for k in keys])
        return {"n":len(keys),"pct":pct(total)}
    per_month=[]
    for m,n in zip(a.MONTHS,a.MONTHS[1:]):
        keys=sorted(set(panel[m])&set(panel[n]))
        delta=[logprice(panel[n][k],w)-logprice(panel[m][k],w) for k in keys]
        per_month.append({"month":n,"n":len(keys),"unchanged":sum(abs(x)<1e-12 for x in delta),
                          "up":sum(x>1e-12 for x in delta),"down":sum(x< -1e-12 for x in delta),
                          "log_mean":mean(delta)})
    return {"endpoint_matched":summarize(both),"balanced_every_month":summarize(allm),
            "chain_pct":pct(math.fsum(x["log_mean"] for x in per_month)),"links":per_month}

def endpoint_quality(rows):
    base=a.common_provider_rows(rows)
    m0={r["key"]:r for r in base if r["month"]==a.START}
    m1={r["key"]:r for r in base if r["month"]==a.END}
    shared=sorted(set(m0)&set(m1))
    paired=[x for k in shared for x in (m0[k],m1[k])]
    check(all(m0[k]["theta"]==m1[k]["theta"] and m0[k]["theta_model_id"]==m1[k]["theta_model_id"] for k in shared),"fixed quality matches")
    fit=a.fit(base,"theta")
    pair=a.fit(paired,"theta")
    check(pair["status"]=="DESCRIPTIVE","paired fit support")
    check(abs(pair["quality_adjusted_log"]-pair["time_only_log"])<1e-12,"paired orthogonality")
    direct=mean([math.log(m1[k]["prices"]["3:1"]/m0[k]["prices"]["3:1"]) for k in shared])
    check(abs(direct-pair["time_only_log"])<1e-12,"pair means")
    g=fit["gram"];gamma=g["dq"]/g["dd"];beta=fit["quality_coefficient"]
    wedge=fit["quality_adjusted_log"]-fit["time_only_log"]
    check(abs(wedge+beta*gamma)<1e-12,"FWL decomposition")
    # For each provider common in both periods, separate provider-specific quality shift
    # and price shift. Provider time FE weights n0*n1/(n0+n1).
    details=[]
    for p in sorted(set(r["provider"] for r in base)):
        x=[r for r in base if r["provider"]==p and r["month"]==a.START]
        y=[r for r in base if r["provider"]==p and r["month"]==a.END]
        q0,q1=mean([r["theta"] for r in x]),mean([r["theta"] for r in y])
        l0,l1=mean([math.log(r["prices"]["3:1"]) for r in x]),mean([math.log(r["prices"]["3:1"]) for r in y])
        wt=(len(x)*len(y)/(len(x)+len(y)))/g["dd"]
        details.append({"provider":p,"n_start":len(x),"n_end":len(y),"time_FE_weight":wt,
             "quality_delta":q1-q0,"logprice_delta":l1-l0,"weighted_quality_delta":wt*(q1-q0),
             "weighted_quality_adjustment":-wt*beta*(q1-q0)})
    check(abs(math.fsum(x["time_FE_weight"] for x in details)-1)<1e-12,"FE weight sum")
    check(abs(math.fsum(x["weighted_quality_delta"] for x in details)-gamma)<1e-12,"gamma sum")
    check(abs(math.fsum(x["weighted_quality_adjustment"] for x in details)-wedge)<1e-12,"wedge sum")
    # provider-specific convex range overlap; absent common-support provider labels dropped.
    support=[];trimmed=[]
    for p in sorted(set(r["provider"] for r in base)):
        x=[r for r in base if r["provider"]==p and r["month"]==a.START]
        y=[r for r in base if r["provider"]==p and r["month"]==a.END]
        lo=max(min(r["theta"] for r in x),min(r["theta"] for r in y))
        hi=min(max(r["theta"] for r in x),max(r["theta"] for r in y))
        xs=[r for r in x if lo<=r["theta"]<=hi];ys=[r for r in y if lo<=r["theta"]<=hi]
        if xs and ys:trimmed.extend(xs+ys)
        support.append({"provider":p,"low":lo,"high":hi,"n_start":len(x),"n_end":len(y),"kept_start":len(xs),"kept_end":len(ys)})
    trimfit=a.fit(trimmed,"theta")
    loo={p:a.fit([r for r in base if r["provider"]!=p],"theta") for p in sorted(set(r["provider"] for r in base))}
    # All model leave-one-out fits, not selected after looking at results.
    models=sorted(set(r["theta_model_id"] for r in base))
    lomo=[]
    for m in models:
        f=a.fit([r for r in base if r["theta_model_id"]!=m],"theta")
        lomo.append({"quality_model":m,"status":f["status"],"n_start":f["n_start"],"n_end":f["n_end"],"adjusted_pct":f.get("quality_adjusted_pct"),"quality_beta":f.get("quality_coefficient")})
    valid=[f for f in lomo if f["adjusted_pct"] is not None]
    lo=min(valid,key=lambda r:r["adjusted_pct"]);hi=max(valid,key=lambda r:r["adjusted_pct"])
    x0=list(m0.values());x1=list(m1.values())
    gl=max(r["theta"] for r in x0);ll=min(r["theta"] for r in x0)
    return {"full_fit":fit,"paired_fixed_score_fit":pair,"matched_keys":len(shared),
            "quality_time_projection_gamma":gamma,"quality_wedge_log":wedge,"provider_wedge_decomposition":details,
            "end_above_start_quality_max":sum(r["theta"]>gl for r in x1),
            "end_below_start_quality_min":sum(r["theta"]<ll for r in x1),"end_count":len(x1),
            "provider_specific_overlap":support,"provider_overlap_fit":trimfit,"leave_one_provider_out":loo,
            "leave_one_quality_model_out":{"n_attempted":len(lomo),"n_estimable":len(valid),"min":lo,"max":hi,"all":lomo}}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--archive",required=True,type=Path);p.add_argument("--output",required=True,type=Path)
    x=p.parse_args()
    f=a.read_archive(x.archive);raw=a.load_panel(f);panel,counts=a.filter_panel(raw)
    cw,e,alt,_=a.crosswalk(f);q,_=a.quality_rows(panel,cw,e,alt)
    result={"schema_version":1,"checkpoint":"61","parent_checkpoint":"60","date_jst":"2026-12-10",
            "scope":"Exploratory endpoint-composition, matched-price, quality-common-support, and influence diagnostics. No causal identification or inference.",
            "archive_sha256":a.ZIP_SHA,"cp60_analyzer_sha256":hashlib.sha256(Path(a.__file__).read_bytes()).hexdigest(),
            "start":a.START,"end":a.END,"runtime":{"python":"3.12","duckdb":"1.4.4","threads":1},
            "endpoint_composition":{label:split(panel,w) for label,w in a.BLENDS.items()},
            "provider_composition_3to1":provider_mix(panel,.75),"matched_price_3to1":balanced(panel,.75),
            "quality":endpoint_quality(q)}
    x.output.write_text(json.dumps(result,sort_keys=True,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
if __name__=="__main__":main()
