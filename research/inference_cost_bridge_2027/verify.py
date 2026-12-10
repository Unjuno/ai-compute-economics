"""CP65 independent saved-result arithmetic/support checks; no hardware inference."""
import argparse,collections,csv,gzip,hashlib,json,math,statistics
from pathlib import Path
def need(x,m):
    if not x:raise ValueError(m)
def eq(x,y,m):
    need(math.isclose(x,y,rel_tol=1e-9,abs_tol=1e-10),m)
def qcheck(x,s):
    a=sorted(x);need(len(a)==s["n"] and a,"quantile count")
    for name,p in (("min",0),("q10",.1),("q25",.25),("median",.5),("q75",.75),("q90",.9),("max",1)):
        i=(len(a)-1)*p;lo=math.floor(i);hi=math.ceil(i);v=a[lo]+(i-lo)*(a[hi]-a[lo])
        eq(v,s[name],"quantile "+name)
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--gpu",type=Path,required=True);ap.add_argument("--result",type=Path,default=Path(__file__).with_name("result.json"));x=ap.parse_args()
    v=json.loads(x.result.read_text());need(v["checkpoint"]=="65","checkpoint")
    b=x.gpu.read_bytes();need(hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()==v["gpu_git_blob"],"GPU blob")
    G=v["gpu_prices"];check=0
    for r in csv.DictReader(gzip.decompress(b).decode().splitlines()):
        m=r["period_start"][:7];g=r["gpu_name"]
        if r["frequency"]!="monthly" or m not in G or g not in G[m]:continue
        need(r["complete_calendar_count"]=="True" and r["stratum_source_instances"]=="vastai-exporter:8622","regime")
        p=float(r["rented_offer_usd_per_gpu_hour"]);a=float(r["available_offer_usd_per_gpu_hour"]);u=float(r["ratio_mean_rented_to_mean_total"])
        eq(p,G[m][g]["rented"],"rented");eq(a,G[m][g]["available"],"available");eq(u*p+(1-u)*a,G[m][g]["composite"],"composite");check+=3
    for ratio,r in v["task_proxy_unit_audit"].items():
        need(r["n_positive_rows"]==821 and r["measured_flag_true"]==246,"audit receipt counts")
        eq(r["conditional_bill_to_proxy_factor_min"],1+int(ratio),"proxy scale min");eq(r["conditional_bill_to_proxy_factor_max"],1+int(ratio),"proxy scale max")
        need(max(r["max_relative_proxy_error"],r["max_relative_blend_error"])<1e-12,"recorded raw audit");check+=1
    t=v["july_measured_output_task_comparison"];rows=t["rows"];need(len(rows)==82,"task count")
    for r in rows:
        for k,c in r["conditional_task_bills"].items():
            eq(c,r["output_tokens_proxy"]*(int(k)*r["input_rate"]+r["output_rate"])/1e6,"conditional bill");check+=1
        eq(r["tariff_per_million_output_3to1"],3*r["input_rate"]+r["output_rate"],"tariff")
    for name,flag in (("all","all"),("source_open_weights",True),("source_not_open_weights",False),("unknown",None)):
        a=[r for r in rows if flag=="all" or r["open_weights"] is flag];g=t["groups"][name];need(len(a)==g["n"],"group n")
        for f,k,s in (("output_tokens_proxy","tokens","geomean_tokens"),("tariff_per_million_output_3to1","tariff_3to1","geomean_tariff")):
            z=[r[f] for r in a];qcheck(z,g[k]);eq(statistics.geometric_mean(z),g[s],"geomean")
        z=[r["conditional_task_bills"]["3"] for r in a];qcheck(z,g["bill_3to1"]);eq(statistics.geometric_mean(z),g["geomean_bill"],"geomean bill")
        need(sum(r["theta"] is not None for r in a)==g["quality_n"],"quality n");check+=3
    f=t["open_minus_not_open"];a=t["groups"]["source_open_weights"];b=t["groups"]["source_not_open_weights"]
    for k,s in (("tariff_log_ratio","geomean_tariff"),("tokens_log_ratio","geomean_tokens"),("bill_log_ratio","geomean_bill")):
        eq(math.log(a[s]/b[s]),f[k],"ratio");eq(100*(a[s]/b[s]-1),f["ordinary_relative_pct"][k],"relative")
    eq(f["bill_log_ratio"],f["tariff_log_ratio"]+f["tokens_log_ratio"],"bill decomposition")
    q=[r for r in rows if r["theta"] is not None]
    for name,a in (("all",rows),("quality_linked",q)):
        total=tie=rev=0
        for i,x in enumerate(a):
            for y in a[:i]:
                u=x["tariff_per_million_output_3to1"]-y["tariff_per_million_output_3to1"];w=x["conditional_task_bills"]["3"]-y["conditional_task_bills"]["3"];total+=1
                if min(abs(u),abs(w))<1e-12:tie+=1
                elif u*w<0:rev+=1
        need(t["rank_reversals"][name]=={"n":total,"reversals":rev,"ties":tie},"rank changes");check+=1
    for name,cost in (("tariff_nondominated",lambda r:r["tariff_per_million_output_3to1"]),("bill_nondominated",lambda r:r["conditional_task_bills"]["3"])):
        z=[]
        for r in q:
            if not any((s["theta"]>r["theta"] and cost(s)<=cost(r)) or (s["theta"]>=r["theta"] and cost(s)<cost(r)) for s in q):z.append(r["key"][0])
        need(sorted(z)==t["frontier"][name],"frontier");check+=1
    B=v["break_even"];by=collections.defaultdict(dict)
    for r in B["rows"]:
        m=r["month"];key=tuple(r["key"]);need(key not in by[m],"unique key");by[m][key]=r
        need(r["reported_release_date"][:7]<=m,"release month")
        for g,w in r["break_even_available_3to1"].items():
            eq(w*3600*r["tariffs"]["3"]/1e6,G[m][g]["available"],"break-even identity");check+=1
    for m,rs in by.items():
        need(len(rs)==B["eligible_counts"][m],"month count")
        for g,rr in B["summary"][m].items():
            for k,s in rr.items():
                for state in ("available","rented"):
                    vals=[G[m][g][state]*1e6/(3600*r["tariffs"][k]) for r in rs.values()];qcheck(vals,s[state+"_offer_threshold"]);check+=1
                    if state=="available":
                        need({str(n):sum(v0<=n for v0 in vals) for n in B["assumed_throughputs_output_per_paid_gpu_second"]}==s["hypothetical_throughput_counts"],"scenario counts")
    months=sorted(by);keys=set.intersection(*(set(v0) for v0 in by.values()));need(len(keys)==B["balanced_key_count"],"balanced keys")
    lo,hi=months[0],months[-1]
    for g,rr in B["balanced_apr_to_jul"].items():
        for k,s in rr.items():
            need(s["n"]==len(keys),"balanced n")
            g0=G[hi][g]["available"]/G[lo][g]["available"];t0=statistics.geometric_mean(by[hi][j]["tariffs"][k]/by[lo][j]["tariffs"][k] for j in sorted(keys))
            eq(s["gpu_price_pct"],100*(g0-1),"GPU change");eq(s["matched_tariff_pct"],100*(t0-1),"tariff change");eq(s["threshold_pct"],100*(g0/t0-1),"threshold change")
            eq(s["log_parts"]["threshold"],s["log_parts"]["gpu"]+s["log_parts"]["minus_tariff"],"log parts");check+=1
    print(f"PASS CP65: {check} arithmetic/support groups; pinned GPU levels, task bills, rank, scenario thresholds. Raw archive audit checked separately.")
if __name__=="__main__":main()
