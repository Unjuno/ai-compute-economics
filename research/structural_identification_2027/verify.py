"""CP64 independent verification from pinned inputs and saved output.
No import of the analyzer. No inference or structural model validation."""
import argparse, collections, csv, datetime, gzip, hashlib, json, math, statistics
from pathlib import Path
def require(x,m):
    if not x: raise ValueError(m)
def eq(a,b,m):
    require(math.isclose(a,b,rel_tol=1e-9,abs_tol=1e-8),m)
def rows(path,pin):
    raw=path.read_bytes()
    require(hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()==pin,"pin")
    return list(csv.DictReader((gzip.decompress(raw) if path.suffix==".gz" else raw).decode().splitlines()))
def range_sign(a,b):
    if a>1e-10:return "positive"
    if b< -1e-10:return "negative"
    if max(abs(a),abs(b))<=1e-10:return "zero"
    return "not_sign_identified"
def unbounded_sign(q,ps,sgn):
    u=[sgn*p for p in ps];a=min(u);b=max(u)
    if abs(a)<=1e-10 and abs(b)<=1e-10:return range_sign(q,q)
    if q>=-1e-10 and a>=-1e-10 and (q>1e-10 or a>1e-10):return "positive"
    if q<=1e-10 and b<=1e-10 and (q< -1e-10 or b< -1e-10):return "negative"
    return "not_sign_identified"
def verify_struct(q,ps,z,bounds):
    for side,sgn in (("demand",1),("supply",-1)):
        a=min(q+sgn*e*p for e in bounds for p in ps)
        b=max(q+sgn*e*p for e in bounds for p in ps)
        eq(a,z[side+"_interval"][0],"interval lower")
        eq(b,z[side+"_interval"][1],"interval upper")
        require(range_sign(a,b)==z[side+"_sign_bounded"],"bounded sign")
        require(unbounded_sign(q,ps,sgn)==z[side+"_sign_unrestricted"],"unbounded sign")
def verify_contrast(a,b,z,bounds,prices):
    require(z["n_open"]==len(a) and z["n_closed"]==len(b),"contrast sizes")
    if min(len(a),len(b))<5:
        require(z["status"]=="WITHHELD","support gate");return
    require(z["status"]=="DESCRIPTIVE","status")
    for key in ("q","stock","share"):
        eq(statistics.mean(r[key] for r in a)-statistics.mean(r[key] for r in b),z[key],"contrast "+key)
    for p in prices:
        eq(statistics.mean(r["price"][p] for r in a)-statistics.mean(r["price"][p] for r in b),z["price"][p],"contrast price")
    verify_struct(z["q"],list(z["price"].values()),z["conditional_shifts"],bounds)
    verify_struct(z["q"],[z["price"]["rented"]],z["rented_only"],bounds)
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--inputs",type=Path,required=True);ap.add_argument("--result",type=Path,default=Path(__file__).with_name("result.json"));args=ap.parse_args()
    x=json.loads(args.result.read_text());require(x["checkpoint"]=="64","checkpoint");bounds=x["elasticity_bounds_assumed"]
    pins=x["input_git_blobs"];data={k:rows(args.inputs/k,v) for k,v in pins.items()}
    J={r["week_ending"]:r for r in data["weekly_joint_panel.csv"]}
    W={(r["gpu_name"],r["period_end"]):r for r in data["market_periods.csv.gz"] if r["frequency"]=="weekly"}
    L={(r["model"],r["to"]):r for r in data["weekly_links.csv"]};require(len(J)==124 and len(L)==248,"source sizes")
    checks=0
    for g,rr in x["weekly_panel"].items():
        require(len(rr)==124 and {z["week"] for z in rr}==set(J),"support")
        S=x["summary"][g];prices=tuple(rr[0]["price"])
        for r in rr:
            t=r["week"];src=L[g,t];u,v=W[g,src["from"]],W[g,t]
            require((datetime.date.fromisoformat(t)-datetime.date.fromisoformat(src["from"])).days==7,"weekly lag")
            require(r["group"]==J[t]["group"] and r["era"]==J[t]["era"],"group/regime")
            require(u["complete_calendar_count"]==v["complete_calendar_count"]=="True","complete counts")
            require(u["stratum_source_instances"]==v["stratum_source_instances"]==r["era"],"no bridge")
            for k,s in (("q","mean_rented_state_count"),("stock","mean_total_observed_count")):
                eq(r[k],100*(math.log(float(v[s]))-math.log(float(u[s]))),"quantity")
            eq(r["share"],r["q"]-r["stock"],"share identity")
            for k,s in (("rented","rented_offer_usd_per_gpu_hour"),("available","available_offer_usd_per_gpu_hour")):
                eq(r["price"][k],100*(math.log(float(v[s]))-math.log(float(u[s]))),"state price")
            eq(r["price"]["composite"],100*math.log1p(float(src["total_change_pct"])/100),"composite")
            eq(r["price"]["fisher"],100*math.log1p(float(src["fisher_price_change_pct"])/100),"Fisher")
            verify_struct(r["q"],list(r["price"].values()),r["structure"],bounds);checks+=1
        require(sum(len(set(r["proxy_signs"].values()))>1 for r in rr)==S["price_sign_disagreement_weeks"],"proxy signs")
        for era in ("all","backfill","exporter"):
            rs=[r for r in rr if era=="all" or r["era"]==("backfill" if era=="backfill" else "vastai-exporter:8622")]
            sc=S["conditional_sign_counts"][era];require(sc["n"]==len(rs),"era count")
            for name,pp in (("all_proxies",prices),("rented_only",("rented",))):
                for side,sgn in (("demand",1),("supply",-1)):
                    c0=collections.Counter();c1=collections.Counter()
                    for r in rs:
                        ps=[r["price"][k] for k in pp];q=r["q"];vals=[q+sgn*p*e for p in ps for e in bounds]
                        c0[range_sign(min(vals),max(vals))]+=1;c1[unbounded_sign(q,ps,sgn)]+=1
                    require(dict(c0)==sc[name][side+"_sign_bounded"] and dict(c1)==sc[name][side+"_sign_unrestricted"],"count aggregate");checks+=1
            for k in prices:
                z=S["moment_diagnostics"][era][k];p=[r["price"][k] for r in rs];q=[r["q"] for r in rs];n=len(rs)
                vx=statistics.pvariance(p);vy=statistics.pvariance(q);c=statistics.covariance(p,q)*(n-1)/n
                for v,s in ((vx,"var_price"),(vy,"var_quantity"),(c,"cov"),(statistics.correlation(p,q),"corr")):eq(v,z[s],"moment "+s)
                vals=[]
                for row in z["bounded_orthogonality"]["corners"]:
                    d=[q0+row["ed"]*p0 for p0,q0 in zip(p,q)];s=[q0-row["es"]*p0 for p0,q0 in zip(p,q)]
                    cv=statistics.covariance(d,s)*(n-1)/n;eq(cv,row["cov"],"corner covariance");vals.append(cv)
                eq(min(vals),z["bounded_orthogonality"]["cov_range"][0],"cov min");eq(max(vals),z["bounded_orthogonality"]["cov_range"][1],"cov max")
                require((min(vals)<=0<=max(vals))==z["bounded_orthogonality"]["zero_attainable"],"orthogonality feasibility")
                for row in z["orthogonality_diagnostic"]:
                    e=row["assumed_demand_elasticity"];f=row["implied_supply_elasticity"]
                    if f is not None:
                        require(f>0,"positive supply elasticity")
                        eq(statistics.covariance([q0+e*p0 for p0,q0 in zip(p,q)],[q0-f*p0 for p0,q0 in zip(p,q)])*(n-1)/n,0.,"cov zero")
                checks+=1
            verify_contrast([r for r in rs if r["group"]=="open_only"],[r for r in rs if r["group"]=="closed_only"],S["event_contrasts"][era],bounds,prices);checks+=1
        idx={datetime.date.fromisoformat(r["week"]):r for r in rr};w=collections.defaultdict(list)
        for t,r in sorted(idx.items()):
            before=[idx.get(t-datetime.timedelta(weeks=k)) for k in range(5,0,-1)];after=[idx.get(t+datetime.timedelta(weeks=k)) for k in range(5)]
            if None in before+after or len({v["era"] for v in before+after})!=1:continue
            for mode in ("post","post_minus_pre"):
                def agg(f):return sum(f(a) for a in after)-(sum(f(a) for a in before) if mode=="post_minus_pre" else 0)
                z={"group":r["group"],"era":r["era"],"price":{p:agg(lambda a:a["price"][p]) for p in prices}}
                z.update({k:agg(lambda a:a[k]) for k in ("q","stock","share")});w[mode].append(z)
        for mode,rs0 in w.items():
            require(len(rs0)==S["event_window_contrasts"][mode]["n_all"],"window size")
            for era in ("all","backfill","exporter"):
                rs=[r for r in rs0 if era=="all" or r["era"]==("backfill" if era=="backfill" else "vastai-exporter:8622")]
                verify_contrast([r for r in rs if r["group"]=="open_only"],[r for r in rs if r["group"]=="closed_only"],S["event_window_contrasts"][mode][era],bounds,prices);checks+=1
    print(f"PASS CP64: {checks} check groups; pinned input, price/quantity, sign intervals, moments and event-window arithmetic.")
if __name__=="__main__":main()
