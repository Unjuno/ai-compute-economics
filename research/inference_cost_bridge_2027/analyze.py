"""CP65: task-price unit audit and conditional GPU rental break-even.
Observed tariffs and offers, retrospective crosswalk. No hardware benchmarks,
actual cost estimates, quality-equivalent task outcomes or margin claims."""
import argparse, collections as C, csv, gzip, hashlib, io, json, math, sys, tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"measurement_bridge_2027"))
import analyze as a
GPU_BLOB="01ccaca135f21f581c2ab6161d47f5225fa27d3c"
MONTHS=("2026-04","2026-05","2026-06","2026-07")
GPUS=("H100 SXM","A100 SXM4")
RATIOS=(1,3,10)
RATES=(100,500,1000) # illustrative, not benchmark results
def need(x,msg):
    if not x:raise ValueError(msg)
def mean(v):return math.fsum(v)/len(v)
def quant(v):
    x=sorted(v);need(bool(x),"empty quantile")
    def q(p):
        i=(len(x)-1)*p;j=int(i);f=i-j
        return x[j]*(1-f)+x[min(j+1,len(x)-1)]*f
    return {"n":len(x),"min":x[0],"q10":q(.1),"q25":q(.25),"median":q(.5),"q75":q(.75),"q90":q(.9),"max":x[-1]}
def relative(log):return 100*math.expm1(log)
def load_full(files):
    import duckdb
    need(duckdb.__version__=="1.4.4","DuckDB")
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/"panel.parquet";p.write_bytes(files["bundle/data/panel/panel.parquet"])
        c=duckdb.connect(":memory:");c.execute("SET threads=1")
        cu=c.execute("select model_id,reasoning_effort,provider,channel,source,month,price_flag,model_release_date,open_weights,price_input_per_mtok,price_output_per_mtok,tokens_per_task,tokens_per_task_measured,price_blend_1to1,price_blend_3to1,price_blend_10to1,price_task_blend_1to1,price_task_blend_3to1,price_task_blend_10to1 from read_parquet(?)",[str(p)])
        names=[x[0] for x in cu.description];rows=[dict(zip(names,r)) for r in cu.fetchall()];c.close()
    need(len(rows)==21791,"raw row count")
    return rows
def valid(v):return isinstance(v,(int,float)) and math.isfinite(v)
def pos(v):return valid(v) and v>0
def tariff(r,k):
    return k*r["price_input_per_mtok"]+r["price_output_per_mtok"]
def audit_task(rows):
    out={}
    for k,tag in ((1,"1to1"),(3,"3to1"),(10,"10to1")):
        rs=[r for r in rows if pos(r["tokens_per_task"]) and pos(r["price_blend_"+tag]) and pos(r["price_task_blend_"+tag]) and all(valid(r[f]) and r[f]>=0 for f in ("price_input_per_mtok","price_output_per_mtok"))]
        errors=[];factors=[];blend_errors=[]
        for r in rs:
            t=r["tokens_per_task"];u=r["price_blend_"+tag];v=r["price_task_blend_"+tag];bill=tariff(r,k)*t/1e6
            errors.append(abs(v-u*t/1e6)/v)
            blend_errors.append(abs(u-tariff(r,k)/(k+1))/u)
            factors.append(bill/v)
        need(max(errors)<1e-12 and max(blend_errors)<1e-12,"upstream unit identity")
        need(max(abs(x-k-1) for x in factors)<1e-10,"factor identity")
        out[str(k)]={"n_positive_rows":len(rs),"max_relative_proxy_error":max(errors),"max_relative_blend_error":max(blend_errors),"conditional_bill_to_proxy_factor_min":min(factors),"conditional_bill_to_proxy_factor_max":max(factors),"measured_flag_true":sum(r["tokens_per_task_measured"] is True for r in rs)}
    return out
def gpu_prices(path):
    b=path.read_bytes();need(hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()==GPU_BLOB,"GPU input pin")
    rows=list(csv.DictReader(io.StringIO(gzip.decompress(b).decode())));result={}
    for r in rows:
        g=r["gpu_name"];m=r["period_start"][:7]
        if g not in GPUS or m not in MONTHS or r["frequency"]!="monthly":continue
        need(r["stratum_source_instances"]=="vastai-exporter:8622" and r["complete_calendar_count"]=="True","source and support")
        need(int(r["calendar_days"])==int(r["rented_price_observed_days"])==int(r["available_price_observed_days"]),"full prices")
        pr,pa,u=(float(r[k]) for k in ("rented_offer_usd_per_gpu_hour","available_offer_usd_per_gpu_hour","ratio_mean_rented_to_mean_total"))
        need(min(pr,pa)>0 and 0<u<1,"positive offers")
        result.setdefault(m,{})[g]={"rented":pr,"available":pa,"composite":u*pr+(1-u)*pa}
    need(all(set(result[m])==set(GPUS) for m in MONTHS),"GPU support")
    return result
def metadata(rows):
    s=C.defaultdict(set)
    for r in rows:
        if r["model_release_date"] and isinstance(r["open_weights"],bool):s[r["model_id"]].add((r["model_release_date"],r["open_weights"]))
    return {k:next(iter(v)) for k,v in s.items() if len(v)==1}
def break_even(g,p,overhead=1.):
    # output native tokens per PAID GPU-second (including idle and prefill).
    return 1e6*g*overhead/(3600*p)
def task_bill(r,k):
    return r["tokens_per_task"]*tariff(r,k)/1e6
def compare_tasks(panel,cw,meta,gpu):
    rs=[]
    for key,r in sorted(panel[MONTHS[-1]].items()):
        n=r["tokens_per_task"]
        if not pos(n) or r["tokens_per_task_measured"] is not True:continue
        c=cw.get(key[:2]);q=float(c["theta"]) if c else None
        flag=meta[key[0]][1] if key[0] in meta else None
        z={"key":list(key),"open_weights":flag,"theta":q,"output_tokens_proxy":n,"input_rate":r["price_input_per_mtok"],"output_rate":r["price_output_per_mtok"]}
        z["conditional_task_bills"]={str(k):task_bill(r,k) for k in RATIOS}
        z["tariff_per_million_output_3to1"]=tariff(r,3)
        rs.append(z)
    need(len(rs)==82,"CP60 eligible measured July support")
    groups={}
    for name,flag in (("all","all"),("source_open_weights",True),("source_not_open_weights",False),("unknown",None)):
        x=[r for r in rs if flag=="all" or r["open_weights"] is flag]
        if not x:continue
        d={"n":len(x),"tokens":quant([r["output_tokens_proxy"] for r in x]),"tariff_3to1":quant([r["tariff_per_million_output_3to1"] for r in x]),"bill_3to1":quant([r["conditional_task_bills"]["3"] for r in x]),"quality_n":sum(r["theta"] is not None for r in x)}
        # On common measured rows, two-factor log-average identity.
        d["geomean_tokens"]=math.exp(mean([math.log(r["output_tokens_proxy"]) for r in x]))
        d["geomean_tariff"]=math.exp(mean([math.log(r["tariff_per_million_output_3to1"]) for r in x]))
        d["geomean_bill"]=math.exp(mean([math.log(r["conditional_task_bills"]["3"]) for r in x]))
        need(abs(d["geomean_bill"]-d["geomean_tokens"]*d["geomean_tariff"]/1e6)<1e-12,"geometric bill identity")
        groups[name]=d
    op=groups["source_open_weights"];cl=groups["source_not_open_weights"]
    d={"tariff_log_ratio":math.log(op["geomean_tariff"]/cl["geomean_tariff"]),"tokens_log_ratio":math.log(op["geomean_tokens"]/cl["geomean_tokens"]),"bill_log_ratio":math.log(op["geomean_bill"]/cl["geomean_bill"])}
    need(abs(d["bill_log_ratio"]-d["tariff_log_ratio"]-d["tokens_log_ratio"])<1e-12,"group cost decomposition")
    d["ordinary_relative_pct"]={k:relative(v) for k,v in d.items()}
    # Compare price versus constructed task bill on identical measured rows.
    # Equal ranks/ties retained separately. Quality point estimate not certified.
    pair={"all":{"n":0,"reversals":0,"ties":0},"quality_linked":{"n":0,"reversals":0,"ties":0}}
    for i,x in enumerate(rs):
        for y in rs[i+1:]:
            v=x["tariff_per_million_output_3to1"]-y["tariff_per_million_output_3to1"];w=x["conditional_task_bills"]["3"]-y["conditional_task_bills"]["3"]
            for name,ok in (("all",True),("quality_linked",x["theta"] is not None and y["theta"] is not None)):
                if not ok:continue
                s=pair[name];s["n"]+=1;s["ties"]+=int(abs(v)<1e-12 or abs(w)<1e-12);s["reversals"]+=int(v*w<0 and abs(v)>=1e-12 and abs(w)>=1e-12)
    # Among the exact quality crosswalk rows, report the observed nondominated set
    # in (theta,price) and (theta,constructed bill); no quality adjusted market price.
    q=[r for r in rs if r["theta"] is not None]
    def frontier(f):
        return sorted([r["key"][0] for r in q if not any(s["theta"]>=r["theta"] and f(s)<=f(r) and (s["theta"]>r["theta"] or f(s)<f(r)) for s in q)])
    fr0=frontier(lambda r:r["tariff_per_million_output_3to1"]);fr1=frontier(lambda r:r["conditional_task_bills"]["3"])
    return {"rows":rs,"groups":groups,"open_minus_not_open":d,"rank_reversals":pair,"frontier":{"n_quality_rows":len(q),"tariff_nondominated":fr0,"bill_nondominated":fr1,"shared":sorted(set(fr0)&set(fr1))}}
def thresholds(panel,meta,gpu):
    eligible={m:{k:r for k,r in panel[m].items() if k[0] in meta and meta[k[0]][1] is True and meta[k[0]][0][:7]<=m} for m in MONTHS}
    common=sorted(set.intersection(*(set(x) for x in eligible.values())))
    need(common,"balanced model keys")
    rows=[];stats={};balanced={}
    for m in MONTHS:
        stats[m]={}
        for g in GPUS:
            v=gpu[m][g];d={}
            for k in RATIOS:
                prices=[tariff(r,k) for r in eligible[m].values()]
                need(all(p>0 for p in prices),"tariff")
                t=[break_even(v["available"],p) for p in prices]
                d[str(k)]={"available_offer_threshold":quant(t),"rented_offer_threshold":quant([break_even(v["rented"],p) for p in prices]),"hypothetical_throughput_counts":{str(speed):sum(b<=speed for b in t) for speed in RATES}}
            stats[m][g]=d
        for k,r in sorted(eligible[m].items()):
            z={"month":m,"key":list(k),"reported_release_date":meta[k[0]][0],"tariffs":{str(k):tariff(r,k) for k in RATIOS},"break_even_available_3to1":{g:break_even(gpu[m][g]["available"],tariff(r,3)) for g in GPUS}}
            rows.append(z)
    for g in GPUS:
        balanced[g]={}
        for k in RATIOS:
            a0,a1=MONTHS[0],MONTHS[-1];lg=math.log(gpu[a1][g]["available"]/gpu[a0][g]["available"])
            lp=mean([math.log(tariff(eligible[a1][j],k)/tariff(eligible[a0][j],k)) for j in common])
            lt=lg-lp
            direct=mean([math.log(break_even(gpu[a1][g]["available"],tariff(eligible[a1][j],k))/break_even(gpu[a0][g]["available"],tariff(eligible[a0][j],k))) for j in common])
            need(abs(lt-direct)<1e-12,"break-even decomposition")
            balanced[g][str(k)]={"n":len(common),"gpu_price_pct":relative(lg),"matched_tariff_pct":relative(lp),"threshold_pct":relative(lt),"log_parts":{"gpu":lg,"minus_tariff":-lp,"threshold":lt}}
    return {"rows":rows,"eligible_counts":{m:len(x) for m,x in eligible.items()},"balanced_key_count":len(common),"summary":stats,"balanced_apr_to_jul":balanced,"assumed_throughputs_output_per_paid_gpu_second":list(RATES)}
def main():
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True);p.add_argument("--gpu",type=Path,required=True);p.add_argument("--output",type=Path,required=True);x=p.parse_args()
    f=a.read_archive(x.archive);full=load_full(f);panel,_=a.filter_panel(a.load_panel(f));cw,_,_,_=a.crosswalk(f);meta=metadata(full);gpu=gpu_prices(x.gpu)
    result={"schema_version":1,"checkpoint":"65","scope":"Unit audit, constructed task-bill proxies and conditional rental-only break-even thresholds; no measured GPU performance or actual costs.","archive_sha256":a.ZIP_SHA,"gpu_git_blob":GPU_BLOB,"cp60_analyzer_sha256":hashlib.sha256(Path(a.__file__).read_bytes()).hexdigest(),"runtime":{"python":"3.12","duckdb":"1.4.4","threads":1},"task_proxy_unit_audit":audit_task(full),"gpu_prices":gpu,"july_measured_output_task_comparison":compare_tasks(panel,cw,meta,gpu),"break_even":thresholds(panel,meta,gpu),"limits":["Output-token proxy is source benchmark aggregate, not invoice, fixed success or known input/cached usage","The assumed input/output ratios are scenarios, not measured","Model access and hardware feasibility not certified by source open-weight flag","Paid GPU-second throughput includes prefill, idle time and all participating GPUs; no throughput measured","GPU offers not executed rental contracts; only direct rental cost, excludes orchestration, networking, storage, tax, quality, reliability and profit","No extrapolation across source regimes, no new causal estimates"]}
    x.output.write_text(json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n")
if __name__=="__main__":main()
