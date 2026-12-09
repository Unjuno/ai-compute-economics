"""CP60 independent descriptive measurement bridge. Python 3.12, DuckDB 1.4.4.
No source code from the upstream ZIP is executed. No network in analysis.
"""
import argparse
import collections as co
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import tempfile
import zipfile

ZIP_SHA = "7560ba942b61be85b9d9c4504ea5ac332fe1dbc693998cef7cf1e6c98efbacf7"
MANIFEST_SHA = "7892e6de33db5054d52df7d8776de39f9655220e4a9047e366be123495665a84"
PANEL_BLOB = "c108c6e2eecb2d47a1b1c8699cd3c8cc8741d638"
START, END, AUG = "2025-01", "2026-07", "2026-08"
MONTHS = [f"{y:04d}-{m:02d}" for y in (2025, 2026) for m in range(1, 13) if f"{y:04d}-{m:02d}" <= END]
BLENDS = {"1:1": .5, "3:1": .75, "10:1": 10/11}
def sha(b): return hashlib.sha256(b).hexdigest()
def require(x, m):
    if not x: raise ValueError(m)
def valid(v):
    return isinstance(v, (int, float)) and math.isfinite(v)
def number(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (ValueError, TypeError):
        return None
def csvrows(b):
    return list(csv.DictReader(io.StringIO(b.decode("utf-8"))))
def mean(xs):
    return math.fsum(xs)/len(xs)
def change(a,b):
    require(a>0 and b>0,"nonpositive level")
    return 100*(b/a-1)
def summary(a,b):
    return {"start":a,"end":b,"change_pct":change(a,b)}
def read_archive(path):
    raw=Path(path).read_bytes()
    require(len(raw)==4226504 and sha(raw)==ZIP_SHA,"archive identity")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist()
        require(len(names)==86 and len(set(names))==86,"archive names")
        require(sum(i.file_size for i in z.infolist())==91148850,"archive size")
        manifest=z.read("bundle/MANIFEST.sha256")
        require(sha(manifest)==MANIFEST_SHA,"manifest hash")
        files={}
        for line in manifest.decode().splitlines():
            h,p=line.split(None,1);k="bundle/"+p.strip()
            require(k not in files and k in names,"manifest membership")
            b=z.read(k);require(sha(b)==h,"member hash "+k);files[k]=b
        require(len(files)==85 and set(names)==set(files)|{"bundle/MANIFEST.sha256"},"manifest coverage")
        return files
def external_series(files):
    rows=csvrows(files["bundle/results/phase3/index_series.csv"])
    groups=co.defaultdict(dict)
    for r in rows:
        k=(r["unit"],r["estimator"]);m=r["month"]
        require(m not in groups[k],"duplicate upstream index")
        groups[k][m]=float(r["index"])
    return groups
def project_series(path):
    b=Path(path).read_bytes()
    require(hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()==PANEL_BLOB,"project panel identity")
    rows=csvrows(b)
    require(len(rows)==131 and len({r["week_ending"] for r in rows})==131,"project panel length")
    monthly={}
    for r in sorted(rows,key=lambda r:r["week_ending"]):
        monthly[r["week_ending"][:7]]=r
    return rows,monthly
def load_panel(files):
    import duckdb
    require(duckdb.__version__=="1.4.4","DuckDB version")
    b=files["bundle/data/panel/panel.parquet"]
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/"panel.parquet";p.write_bytes(b)
        c=duckdb.connect(":memory:")
        c.execute("SET threads=1")
        cur=c.execute("SELECT model_id, reasoning_effort, provider, channel, source, month, price_flag, channel_role, price_input_per_mtok, price_output_per_mtok, free_tier, deprecated, tokens_per_task, tokens_per_task_measured FROM read_parquet(?)",[str(p)])
        cols=[x[0] for x in cur.description]
        rows=[dict(zip(cols,row)) for row in cur.fetchall()]
        c.close()
    require(len(rows)==21791,"panel row count")
    return rows
def key(r):
    return (r["model_id"],r["reasoning_effort"] or "default",r["provider"],r["channel"],r["source"])
def filter_panel(rows):
    bins=co.defaultdict(list); counts=co.defaultdict(co.Counter)
    for r in rows:
        m=r["month"]
        if m not in MONTHS+[AUG]: continue
        counts[m]["all"]+=1
        if not (r["source"]=="wayback" and r["channel"]=="first_party" and r["channel_role"]=="primary" and r["price_flag"]=="observed"):
            continue
        counts[m]["wayback_primary_observed"]+=1
        if r["free_tier"] is True or r["deprecated"] is True: continue
        if not all(valid(r[k]) and r[k]>0 for k in ("price_input_per_mtok","price_output_per_mtok")):
            continue
        if not all(r[k] for k in ("model_id","provider","channel","source")): continue
        bins[(m,key(r))].append(r)
    panel=co.defaultdict(dict)
    for (m,k),rs in sorted(bins.items()):
        if len(rs)!=1:
            counts[m]["ambiguous_rows_excluded"]+=len(rs);continue
        panel[m][k]=rs[0]
        counts[m]["eligible_unique"]+=1
    return panel,{m:dict(counts[m]) for m in MONTHS+[AUG]}
def price(r,w):
    p=w*r["price_input_per_mtok"]+(1-w)*r["price_output_per_mtok"]
    require(valid(p) and p>0,"blend price")
    return p
def chain(panel):
    out={}
    for name,w in BLENDS.items():
        links=[]
        for a,b in zip(MONTHS,MONTHS[1:]):
            keys=sorted(set(panel[a])&set(panel[b]));by=co.defaultdict(list)
            for k in keys:
                g=math.log(price(panel[b][k],w)/price(panel[a][k],w));by[k[2]].append(g)
            require(keys,"missing main monthly link")
            log_e=mean([v for group in by.values() for v in group]);log_p=mean([mean(v) for v in by.values()])
            links.append({"month":b,"n_matched":len(keys),"n_providers":len(by),"log_endpoint_equal":log_e,"log_provider_equal":log_p})
        le=math.fsum(r["log_endpoint_equal"] for r in links);lp=math.fsum(r["log_provider_equal"] for r in links)
        out[name]={"links":links,"endpoint_equal_pct":100*math.expm1(le),"provider_equal_pct":100*math.expm1(lp)}
    return out
def crosswalk(files):
    rows=csvrows(files["bundle/data/panel/model_crosswalk.csv"])
    bins=co.defaultdict(list)
    for r in rows:
        if r["tier"] in ("1","2") and r["panel_priced"]=="True" and r["panel_model_id"] and number(r["theta"]) is not None:
            bins[(r["panel_model_id"],r["panel_reasoning_effort"] or "default")].append(r)
    usable={}
    for k,v in bins.items():
        if len(v)==1 and v[0]["tier"]=="1" and v[0]["method"]=="exact_normalised":
            usable[k]=v[0]
    eci={r["model_id"]:number(r["eci"]) for r in csvrows(files["bundle/data/panel/criterion_eci.csv"])}
    alt={r["model_id"]:(number(r["theta_z"]),number(r["theta_alt_z"])) for r in csvrows(files["bundle/results/phase3/contamination_theta_pair.csv"])}
    return usable,eci,alt,{"candidate_keys_tier12":len(bins),"ambiguous_keys_excluded":sum(len(v)!=1 for v in bins.values()),"usable_strict_keys":len(usable)}
def quality_rows(panel,cw,eci,alt):
    rows=[]
    counts={}
    for m in (START,END,AUG):
        matched=[]
        for k,r in sorted(panel[m].items()):
            if k[:2] not in cw:continue
            c=cw[k[:2]];mid=c["theta_model_id"]
            a,b=alt.get(mid,(None,None))
            rr={"month":m,"provider":r["provider"],"key":k,"theta_model_id":mid,"theta":float(c["theta"]),"theta_z":a,"theta_alt_z":b,"eci":eci.get(mid),"prices":{label:price(r,w) for label,w in BLENDS.items()},"tokens_per_task":r["tokens_per_task"],"tokens_measured":r["tokens_per_task_measured"] is True}
            matched.append(rr)
        counts[m]={"strict_joined_endpoints":len(matched),"distinct_quality_models":len({r["theta_model_id"] for r in matched}),"providers":len({r["provider"] for r in matched}),"positive_task_token_proxy":sum(valid(r["tokens_per_task"]) and r["tokens_per_task"]>0 for r in matched),"task_token_proxy_measured_in_row":sum(valid(r["tokens_per_task"]) and r["tokens_per_task"]>0 and r["tokens_measured"] for r in matched)}
        if m!=AUG:rows.extend(matched)
    return rows,counts
def common_provider_rows(rows):
    common=set(r["provider"] for r in rows if r["month"]==START)&set(r["provider"] for r in rows if r["month"]==END)
    return [r for r in rows if r["provider"] in common]
def fit(rows, quality, blend="3:1", weights="equal"):
    rows=common_provider_rows([r for r in rows if valid(r[quality])])
    n=[sum(r["month"]==m for r in rows) for m in (START,END)]
    providers=sorted(set(r["provider"] for r in rows))
    if min(n)<10 or len(providers)<2:
        return {"status":"WITHHELD_SUPPORT","n_start":n[0],"n_end":n[1],"providers":providers}
    cells=co.Counter((r["provider"],r["month"]) for r in rows)
    groups=co.defaultdict(list)
    for r in rows:
        w=1. if weights=="equal" else 1/cells[(r["provider"],r["month"])]
        groups[r["provider"]].append((w,float(r["month"]==END),r[quality],math.log(r["prices"][blend])))
    residual=[]
    for _,g in sorted(groups.items()):
        sw=math.fsum(x[0] for x in g)
        mus=[math.fsum(x[0]*x[j] for x in g)/sw for j in (1,2,3)]
        residual.extend((w,d-mus[0],q-mus[1],y-mus[2]) for w,d,q,y in g)
    dd=math.fsum(w*d*d for w,d,q,y in residual)
    dq=math.fsum(w*d*q for w,d,q,y in residual)
    qq=math.fsum(w*q*q for w,d,q,y in residual)
    dy=math.fsum(w*d*y for w,d,q,y in residual)
    qy=math.fsum(w*q*y for w,d,q,y in residual)
    det=dd*qq-dq*dq
    if dd<=0 or qq<=0 or det<=1e-12*dd*qq:
        return {"status":"WITHHELD_SINGULAR","n_start":n[0],"n_end":n[1],"providers":providers}
    t0=dy/dd;t=(dy*qq-qy*dq)/det;beta=(qy*dd-dy*dq)/det
    # Alternative calculation: regress the time and outcome residuals on quality.
    dt=[(w,d-dq/qq*q,y-qy/qq*q) for w,d,q,y in residual]
    t2=math.fsum(w*d*y for w,d,y in dt)/math.fsum(w*d*d for w,d,y in dt)
    require(abs(t-t2)<1e-9,"FWL time coefficient mismatch")
    require(abs(math.fsum(w*d*(y-t*d-beta*q) for w,d,q,y in residual))<1e-8 and abs(math.fsum(w*q*(y-t*d-beta*q) for w,d,q,y in residual))<1e-8,"normal equation residual")
    return {"status":"DESCRIPTIVE","quality":quality,"blend":blend,"weights":weights,"n_start":n[0],"n_end":n[1],"distinct_quality_models":[len({r["theta_model_id"] for r in rows if r["month"]==m}) for m in (START,END)],"providers":providers,"provider_month_counts":[{"provider":p,"start":cells[p,START],"end":cells[p,END]} for p in providers],"quality_range_by_month":[[min(r[quality] for r in rows if r["month"]==m),max(r[quality] for r in rows if r["month"]==m)] for m in (START,END)],"time_only_log":t0,"quality_adjusted_log":t,"quality_coefficient":beta,"time_only_pct":100*math.expm1(t0),"quality_adjusted_pct":100*math.expm1(t),"gram":{"dd":dd,"dq":dq,"qq":qq,"dy":dy,"qy":qy},"fwl_check_abs_error":abs(t-t2)}
def quality_fits(rows):
    base=common_provider_rows(rows)
    low=max(min(r["theta"] for r in base if r["month"]==m) for m in (START,END))
    high=min(max(r["theta"] for r in base if r["month"]==m) for m in (START,END))
    trimmed=[r for r in base if low<=r["theta"]<=high]
    alt_rows=[r for r in base if valid(r["theta_z"]) and valid(r["theta_alt_z"])]
    eci_rows=[r for r in base if valid(r["eci"])]
    return {"main":fit(base,"theta"),"provider_month_equal":fit(base,"theta",weights="provider_month_equal"),"blend_1to1":fit(base,"theta","1:1"),"blend_10to1":fit(base,"theta","10:1"),"theta_overlap_bounds":[low,high],"theta_overlap":fit(trimmed,"theta"),"same_subset_theta_z":fit(alt_rows,"theta_z"),"same_subset_theta_alt_z":fit(alt_rows,"theta_alt_z"),"same_subset_theta_for_eci":fit(eci_rows,"theta"),"same_subset_eci":fit(eci_rows,"eci")}
def compare_periods(project,monthly,ext,files):
    rows=[]
    keys=["token_raw","token_sensitivity","token_dynamic"]
    selected={e:ext["per_token",e] for e in ("e2_matched_chain","e3b_w13")}
    contam={r["month"]:r for r in csvrows(files["bundle/results/phase3/contamination_index_pair.csv"])}
    for m in MONTHS+[AUG]:
        r=monthly[m];row={"month":m,"project_week_ending":r["week_ending"]}
        row.update({k:float(r[k]) for k in keys})
        row.update({e:d[m] for e,d in selected.items()})
        row.update({k:float(contam[m][k]) for k in ("index_baseline","index_excluded")})
        rows.append(row)
    fields=keys+list(selected)+["index_baseline","index_excluded"]
    def changes(last):
        a,b=rows[0],next(r for r in rows if r["month"]==last)
        return {k:summary(a[k],b[k]) for k in fields}
    e2=ext["per_task","e2_matched_chain"];e3=ext["per_task","e3b_w13"]
    common=sorted((set(e2)&set(e3))-{AUG})
    task={"first_month":common[0],"last_month":common[-1],"n_months":len(common),"e2":summary(e2[common[0]],e2[common[-1]]),"e3b":summary(e3[common[0]],e3[common[-1]])}
    wk={r["week_ending"]:r for r in project}
    a,b=wk["2026-01-11"],wk["2026-11-29"]
    paid={"start_week_ending":"2026-01-11","end_week_ending":"2026-11-29","project":{k:summary(float(a[k]),float(b[k])) for k in keys},"openrouter_paid_usd_per_million":summary(.88,.14),"reported_token_multiple":52,"reported_spend_multiple":8.4,"rounded_price_times_quantity":52*.14/.88,"gpu_cross_regime_change":"WITHHELD","gpu_start_regime":a["h100_regime"],"gpu_end_regime":b["h100_regime"]}
    return {"monthly_levels":rows,"main":changes(END),"august_sensitivity":changes(AUG),"upstream_task_common_window":task,"paid_context":paid}
def run(archive,project_path):
    files=read_archive(archive)
    ext=external_series(files);project,monthly=project_series(project_path)
    raw=load_panel(files);panel,counts=filter_panel(raw)
    cw,eci,alt,cwcounts=crosswalk(files)
    q,task=quality_rows(panel,cw,eci,alt)
    return {"schema_version":1,"checkpoint":"60","design_commit":"abd7f60d6a1a8fbaa243afe439423c6afe8a0ac8","scope":"bounded retrospective external-data diagnostic; no causal estimate, actual invoice or new prospective forecast","runtime":{"python":"3.12","duckdb":"1.4.4","threads":1},"archive":{"sha256":ZIP_SHA,"bytes":4226504,"manifest_sha256":MANIFEST_SHA,"verified_payloads":85},"project_blob":PANEL_BLOB,"periods":{"start":START,"end":END,"months":len(MONTHS),"links":len(MONTHS)-1},"panel":{"raw_rows":len(raw),"monthly_filter_counts":counts,"crosswalk":cwcounts,"quality_and_task_support":task},"source_comparison":compare_periods(project,monthly,ext,files),"independent_matched_chain":chain(panel),"independent_quality_fits":quality_fits(q),"limits":["Monthly labels are not identical timestamps or market populations","Exact catalogue key is not proof of unchanged model quality","Author's frozen benchmark values may postdate price observations","Provider FE and time dummy do not identify causal effects","Upstream published index values are read, not re-estimated IRT","Paid aggregate endpoints are rounded public summaries, not gateway microdata","No actual fixed-task billing or success outcomes"]}
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--archive",required=True,type=Path)
    ap.add_argument("--project",default=Path("data/collection_36/aligned_weekly_levels.csv"),type=Path)
    ap.add_argument("--output",required=True,type=Path)
    a=ap.parse_args();result=run(a.archive,a.project)
    a.output.write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n",encoding="utf-8")
if __name__=="__main__":main()
