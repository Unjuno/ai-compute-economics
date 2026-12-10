"""Independent CP63 checks from saved month panel (stdlib, offline).
Raw-data reproduction remains the separate analyzer."""
import json,math,statistics as st
from pathlib import Path
import argparse
def need(x,msg):
    if not x:raise ValueError(msg)
def near(a,b,msg):
    if a is None or b is None:need(a is b,msg);return
    need(math.isclose(a,b,abs_tol=1e-9,rel_tol=1e-9),msg)
def r(x,y):
    return st.correlation(x,y) if len(x)>=8 and max(x)>min(x) and max(y)>min(y) else None
def rank(x):
    return [1+sum(v<w for v in x)+(sum(v==w for v in x)-1)/2 for w in x]
def check_assoc(rows,x,y,a):
    rs=[z for z in rows if z.get(x) is not None and z.get(y) is not None]
    xs=[z[x] for z in rs];ys=[z[y] for z in rs]
    need(a["n"]==len(rs) and a["months"]==[z["month"] for z in rs],"support")
    near(a["pearson"],r(xs,ys),"Pearson")
    near(a["spearman"],r(rank(xs),rank(ys)),"rank")
    xr=[u-st.mean(t[x] for t in rs if t["era"]==z["era"]) for u,z in zip(xs,rs)]
    yr=[u-st.mean(t[y] for t in rs if t["era"]==z["era"]) for u,z in zip(ys,rs)]
    near(a["within_era_pearson"],r(xr,yr),"within-era")
    bf=[z for z in rs if z["era"]=="backfill"]
    near(a["backfill_pearson"],r([z[x] for z in bf],[z[y] for z in bf]),"backfill")
    loo=[r(xs[:i]+xs[i+1:],ys[:i]+ys[i+1:]) for i in range(len(rs))]
    loo=[v for v in loo if v is not None]
    if loo:
        near(a["loo_range"][0],min(loo),"leave-one min")
        near(a["loo_range"][1],max(loo),"leave-one max")
    else:need(a["loo_range"] is None,"leave-one unsupported")
def main():
    p=argparse.ArgumentParser();p.add_argument("--result",type=Path,default=Path(__file__).with_name("result.json"));x=p.parse_args()
    a=json.loads(x.result.read_text());panel=a["monthly_panel"];checks=0
    need(len(panel)==18 and [z["month"] for z in panel if z["gpu"] is None]==["2026-03","2026-04"],"calendar")
    need(a["gpu_valid_link_count"]==16,"GPU count")
    need(sum(z["features"]["near_total"] for z in panel)==224,"cohort total")
    near(sum(z["features"]["external_matched_price"] for z in panel),-4.114744107442797,"CP62 matched chain")
    for g in ("H100 SXM","A100 SXM4"):
        rows=[{"month":z["month"],**z["features"],**z["gpu"][g]} for z in panel if z["gpu"] is not None]
        for z in rows:
            near(z["rented"],z["stock"]+z["share"],"quantity")
            near(z["composite_pct"],z["state_price_pp"]+z["state_mix_pp"],"price parts");checks+=2
        for era,v in a["regime_summary"][g].items():
            q=[z for z in rows if z["era"]==era];need(len(q)==v["n_links"],"regime n")
            for k,w in v["cumulative_pct"].items():
                near(w,100*(math.prod(math.exp(z[k]/100) for z in q)-1),"endpoint compounding");checks+=1
        for x,ys in a["associations"][g].items():
            for y,v in ys.items():check_assoc(rows,x,y,v);checks+=1
        for x,v in a["gpu_internal_associations"][g].items():check_assoc(rows,x,"rented_price",v);checks+=1
        idx={z["month"]:z for z in rows}
        for x,ys in a["lag_sensitivity_same_months"][g].items():
            for y,ds in ys.items():
                for d,v in ds.items():
                    rs=[]
                    for z in rows:
                        y0,m0=map(int,z["month"].split("-"));p0=y0*12+m0-1+int(d)
                        y1,m1=divmod(p0,12);target=idx.get(f"{y1:04d}-{m1+1:02d}")
                        if z["month"] in v["months"]:
                            need(target and z["era"]==target["era"],"lag era")
                            rs.append({**z,"target":target[y]})
                    check_assoc(rs,x,"target",v);checks+=1
        cov=a["coverage_diagnostics"][g];xx=[z["near_total"] for z in rows];yy=[z["rented_price"] for z in rows];zz=[z["external_new_keys"] for z in rows]
        rxy,rxz,ryz=r(xx,yy),r(xx,zz),r(yy,zz)
        near(cov["near_total_price_partial_on_new_keys"],(rxy-rxz*ryz)/math.sqrt((1-rxz*rxz)*(1-ryz*ryz)),"partial")
        for v in cov["leave_one_month"]:
            q=[z for z in rows if z["month"]!=v["omitted"]];near(v["pearson"],r([z["near_total"] for z in q],[z["rented_price"] for z in q]),"influence");checks+=1
    print(f"PASS CP63: {checks} arithmetic/support groups; independent stdlib correlations, exact-calendar lag matching, quantity and price identities.")
if __name__=="__main__":main()
