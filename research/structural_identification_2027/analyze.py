"""CP64: conditional structural-sign and identification diagnostics.
No economic elasticity is fitted. Marketplace count/offer proxies are not
equilibrium transaction quantities/prices. All structural shifts hypothetical.
Python 3.12 stdlib only; fixed CP30, CP54c/e inputs."""
import argparse, collections as C, csv, datetime as dt, gzip, hashlib, io, json, math
from pathlib import Path
PINS={"market_periods.csv.gz":"01ccaca135f21f581c2ab6161d47f5225fa27d3c","weekly_links.csv":"1b693cf25553f80a297da428cf656a7c3a1984e6","weekly_joint_panel.csv":"75b020117513f5872e7822ce7f62cfd17f253c02"}
GPUS=("H100 SXM","A100 SXM4")
PRICES=("rented","available","composite","fisher")
BOUNDS=(0.25,2.0) # illustrative, not estimated or externally calibrated
EPS_GRID=(0.25,0.5,1.,2.)
TOL=1e-10
def need(x,msg):
    if not x: raise ValueError(msg)
def read(path,pin):
    b=path.read_bytes();need(hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()==pin,"Git input pin "+path.name)
    return list(csv.DictReader(io.StringIO((gzip.decompress(b) if path.suffix==".gz" else b).decode())))
def m(x):return math.fsum(x)/len(x)
def log(a,b):return 100*math.log(b/a)
def sign(x):return 1 if x>TOL else (-1 if x< -TOL else 0)
def label(x):return {1:"positive",-1:"negative",0:"zero"}[sign(x)]
def range_label(lo,hi):
    if lo>TOL:return "positive"
    if hi< -TOL:return "negative"
    if abs(lo)<=TOL and abs(hi)<=TOL:return "zero"
    return "not_sign_identified"
def interval(q,ps,side):
    z=[q+side*e*p for p in ps for e in BOUNDS]
    return [min(z),max(z)]
def unrestricted(q,ps,side):
    # strict epsilon>0. With q and adjusted p of opposite nonzero signs,
    # both signs are attainable by varying epsilon; no finite upper bound.
    poss=set()
    for p in ps:
        a,b=sign(q),sign(side*p)
        if a*b==-1:poss.update((-1,0,1))
        elif a==0 and b==0:poss.add(0)
        else:poss.add(a or b)
    return label(next(iter(poss))) if len(poss)==1 else "not_sign_identified"
def structure(q,ps):
    d=interval(q,ps,1);s=interval(q,ps,-1)
    return {"demand_interval":d,"supply_interval":s,"demand_sign_bounded":range_label(*d),"supply_sign_bounded":range_label(*s),"demand_sign_unrestricted":unrestricted(q,ps,1),"supply_sign_unrestricted":unrestricted(q,ps,-1)}
def panel(inputs):
    data={k:read(Path(v),PINS[k]) for k,v in inputs.items()}
    weekly={}
    for r in data["market_periods.csv.gz"]:
        if r["frequency"]!="weekly" or r["gpu_name"] not in GPUS:continue
        if r["complete_calendar_count"]!="True" or any(int(r[k])!=7 for k in ("calendar_days","observed_count_days","rented_price_observed_days","available_price_observed_days")):continue
        if r["stratum_source_instances"] not in ("backfill","vastai-exporter:8622"):continue
        key=(r["gpu_name"],r["period_end"]);need(key not in weekly,"duplicate")
        R=float(r["mean_rented_state_count"]);A=float(r["mean_available_state_count"]);S=float(r["mean_total_observed_count"])
        pr=float(r["rented_offer_usd_per_gpu_hour"]);pa=float(r["available_offer_usd_per_gpu_hour"])
        need(min(R,A,S,pr,pa)>0 and abs(R+A-S)<1e-7,"positive count identity")
        u=R/S;need(0<u<1 and abs(u-float(r["ratio_mean_rented_to_mean_total"]))<1e-8,"share")
        weekly[key]={"R":R,"A":A,"S":S,"u":u,"pr":pr,"pa":pa,"P":u*pr+(1-u)*pa,"era":r["stratum_source_instances"]}
    J={r["week_ending"]:r for r in data["weekly_joint_panel.csv"]};need(len(J)==124,"CP54c panel")
    out={g:[] for g in GPUS}
    for r in sorted(data["weekly_links.csv"],key=lambda r:(r["model"],r["to"])):
        g,t,t0=r["model"],r["to"],r["from"];need((dt.date.fromisoformat(t)-dt.date.fromisoformat(t0)).days==7,"exact week")
        x,y=weekly[g,t0],weekly[g,t]
        need(x["era"]==y["era"]==r["source_regime"]==J[t]["era"],"source regime")
        q=log(x["R"],y["R"]);stock=log(x["S"],y["S"]);share=log(x["u"],y["u"])
        need(abs(q-stock-share)<TOL,"rented stock-share identity")
        las=(x["u"]*y["pr"]+(1-x["u"])*y["pa"])/x["P"]
        paa=y["P"]/(y["u"]*x["pr"]+(1-y["u"])*x["pa"])
        p={"rented":log(x["pr"],y["pr"]),"available":log(x["pa"],y["pa"]),"composite":log(x["P"],y["P"]),"fisher":50*(math.log(las)+math.log(paa))}
        need(abs(p["fisher"]-100*math.log1p(float(r["fisher_price_change_pct"])/100))<1e-7,"Fisher match")
        key="h100_offer_log_pp" if g==GPUS[0] else "a100_offer_log_pp"
        need(abs(p["rented"]-float(J[t][key]))<1e-7,"CP54c price match")
        out[g].append({"week":t,"era":x["era"],"group":J[t]["group"],"q":q,"stock":stock,"share":share,"price":p,
          "structure":structure(q,list(p.values())),"proxy_signs":{k:label(v) for k,v in p.items()}})
    for g,rows in out.items():
        need(len(rows)==124 and set(r["week"] for r in rows)==set(J),"identical support")
    return out
def counts(rows,proxies):
    r=[]
    for row in rows:
        ps=[row["price"][k] for k in proxies];r.append(structure(row["q"],ps))
    return {k:dict(sorted(C.Counter(x[k] for x in r).items())) for k in ("demand_sign_bounded","supply_sign_bounded","demand_sign_unrestricted","supply_sign_unrestricted")}
def moment(rows,price):
    n=len(rows);x=[r["price"][price] for r in rows];y=[r["q"] for r in rows]
    mx,my=m(x),m(y);vx=m([(u-mx)**2 for u in x]);vy=m([(v-my)**2 for v in y]);c=m([(u-mx)*(v-my) for u,v in zip(x,y)])
    need(vx>0 and vy>0,"nonconstant")
    feasible=[]
    for ed in EPS_GRID:
        den=c+ed*vx
        es=(vy+ed*c)/den if abs(den)>1e-14 else None
        good=es is not None and es>0
        if good:
            d=[v+ed*u for u,v in zip(x,y)];s=[v-es*u for u,v in zip(x,y)]
            cv=m([(u-m(d))*(v-m(s)) for u,v in zip(d,s)])
            need(abs(cv)<1e-8,"orthogonal conditional covariance")
        else:cv=None
        feasible.append({"assumed_demand_elasticity":ed,"implied_supply_elasticity":es if good else None,"conditional_covariance":cv})
    # Even imposing zero covariance supplies only one equation for two elasticities.
    # This is an illustrative covariance restriction, not proof of independence.
    corners=[{"ed":ed,"es":es,"cov":vy+(ed-es)*c-ed*es*vx} for ed in BOUNDS for es in BOUNDS]
    lo=min(z["cov"] for z in corners);hi=max(z["cov"] for z in corners)
    # A bilinear function on a rectangle attains its extrema at corners.
    # The continuous image is an interval, so zero is attainable iff it lies inside.
    ed_domain={"lower":-c/vx,"upper":-vy/c} if c<0 else {"lower":0.0,"upper":None}
    if c<0:need(ed_domain["lower"]<ed_domain["upper"],"nondegenerate covariance")
    return {"n":n,"var_price":vx,"var_quantity":vy,"cov":c,"corr":c/math.sqrt(vx*vy),"orthogonality_diagnostic":feasible,"positive_supply_elasticity_demand_domain_open":ed_domain,"bounded_orthogonality":{"corners":corners,"cov_range":[lo,hi],"zero_attainable":lo<=0<=hi}}
def difference(a,b,field):return m([r[field] for r in a])-m([r[field] for r in b])
def contrast(rows):
    a=[r for r in rows if r["group"]=="open_only"];b=[r for r in rows if r["group"]=="closed_only"]
    if min(len(a),len(b))<5:return {"status":"WITHHELD","n_open":len(a),"n_closed":len(b)}
    q=difference(a,b,"q");stock=difference(a,b,"stock");share=difference(a,b,"share")
    need(abs(q-stock-share)<TOL,"contrast identity")
    ps={k:m([r["price"][k] for r in a])-m([r["price"][k] for r in b]) for k in PRICES}
    return {"status":"DESCRIPTIVE","n_open":len(a),"n_closed":len(b),"q":q,"stock":stock,"share":share,"price":ps,"conditional_shifts":structure(q,list(ps.values())),"rented_only":structure(q,[ps["rented"]])}
def paired_windows(rows):
    idx={r["week"]:r for r in rows};out=[]
    for r in rows:
        t=dt.date.fromisoformat(r["week"])
        keys=[(t+dt.timedelta(weeks=k)).isoformat() for k in range(-5,5)]
        if any(k not in idx for k in keys):continue
        seq=[idx[k] for k in keys]
        if len({x["era"] for x in seq})!=1:continue
        for mode in ("post","post_minus_pre"):
            a=seq[5:];b=seq[:5]
            def f(k):return math.fsum(x[k] for x in a)-(math.fsum(x[k] for x in b) if mode=="post_minus_pre" else 0)
            z={"week":r["week"],"group":r["group"],"era":r["era"],"q":f("q"),"stock":f("stock"),"share":f("share"),
               "price":{k:math.fsum(x["price"][k] for x in a)-(math.fsum(x["price"][k] for x in b) if mode=="post_minus_pre" else 0) for k in PRICES},"mode":mode}
            need(abs(z["q"]-z["stock"]-z["share"])<TOL,"window quantity identity")
            out.append(z)
    return out
def run(inputs):
    P=panel(inputs);summary={}
    for g,rows in P.items():
        qrows=paired_windows(rows)
        groups={"all":rows,"backfill":[r for r in rows if r["era"]=="backfill"],"exporter":[r for r in rows if r["era"]=="vastai-exporter:8622"]}
        price_sign_conflicts=sum(len(set(r["proxy_signs"].values()))>1 for r in rows)
        z={"price_sign_disagreement_weeks":price_sign_conflicts,
           "conditional_sign_counts":{name:{"n":len(rs),"all_proxies":counts(rs,PRICES),"rented_only":counts(rs,["rented"])} for name,rs in groups.items()},
           "moment_diagnostics":{name:{k:moment(rs,k) for k in PRICES} for name,rs in groups.items()},
           "event_contrasts":{name:contrast(rs) for name,rs in groups.items()},
           "event_window_contrasts":{}}
        for mode in ("post","post_minus_pre"):
            rr=[r for r in qrows if r["mode"]==mode]
            z["event_window_contrasts"][mode]={"n_all":len(rr),"all":contrast(rr),"backfill":contrast([r for r in rr if r["era"]=="backfill"]),"exporter":contrast([r for r in rr if r["era"]=="vastai-exporter:8622"])}
        summary[g]=z
    return {"schema_version":1,"checkpoint":"64","scope":"Conditional algebraic identification diagnostic, not fitted structural elasticities or causal shock estimates.","input_git_blobs":PINS,"elasticity_bounds_assumed":list(BOUNDS),"elasticity_grid_assumed":list(EPS_GRID),"weekly_panel":P,"summary":summary,
      "limits":["Marketplace rented count and offer price are not verified market-clearing quantity or price","Elasticity range is illustrative and not estimated","Common-proxy signs are conditional on hypothetical log-linear equilibrium equations","Zero-covariance restriction does not imply independence or identify elasticities","Open/closed registry groups are descriptive, overlapping event windows, not treatments","No inference or forecasts"]}
def main():
    p=argparse.ArgumentParser();p.add_argument("--inputs",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    r=run({k:a.inputs/k for k in PINS});a.output.write_text(json.dumps(r,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n")
if __name__=="__main__":main()
