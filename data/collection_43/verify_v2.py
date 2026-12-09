"""Independent CP39-43 verifier; no builder import. Python 3.12 stdlib.
Validates frozen-source joins, calendar support, summaries, contrasts, acquisition
coverage and generated artifacts. Does not verify unarchived primary pages or causality.
"""
import csv,gzip,io,json,hashlib,datetime as dt,collections as C,math,unicodedata,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def data(n,f):return ROOT/f"data/collection_{n:02d}"/f
def load(n,f):
    b=data(n,f).read_bytes()
    if f.endswith(".gz"):b=gzip.decompress(b)
    if f.endswith(".json"):return json.loads(b)
    return list(csv.DictReader(io.StringIO(b.decode())))
def unique(rows,key):
    r={key(x):x for x in rows}
    assert len(r)==len(rows)
    return r
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def near(x,y,tol=1.1e-7):
    if x=="" or y=="": assert x==y,(x,y)
    else:assert abs(float(x)-float(y))<=tol,(x,y)
def median(a):
    if not a:return ""
    x=sorted(a);i=len(x)//2
    return x[i] if len(x)%2 else (x[i-1]+x[i])/2
def quantile(a,k):
    x=sorted(a);i=(len(x)-1)*k
    return x[math.floor(i)]*(1-i%1)+x[math.ceil(i)]*(i%1)
def norm(x):return " ".join(unicodedata.normalize("NFKC",x).casefold().split())
def main():
    m=load(43,"manifest.json")
    for p,h in m["input_hashes"].items():assert digest(ROOT/p)==h,p
    for f in m["outputs"]:
        p=ROOT/f["path"];assert p.stat().st_size==f["bytes"] and digest(p)==f["sha256"],f["path"]
    cand=load(39,"candidate_dispositions.csv.gz")
    orig=unique(load(6,"epoch_candidate_ledger.csv.gz"),lambda r:r["source_row"])
    audit=unique(load(33,"candidate_context_audit.csv.gz"),lambda r:r["source_row"])
    events=unique(load(33,"final_event_register.csv.gz"),lambda r:r["event_id"])
    assert len(cand)==len(orig)==len(audit)==890 and len(events)==292
    assert set(r["source_row"] for r in cand)==set(orig)==set(audit)
    dup_fields=("organization","model","publication_date_epoch","accessibility_epoch","open_weights_epoch","base_model_epoch","foundation_model_epoch")
    seen={}
    for r in sorted(cand,key=lambda r:int(r["source_row"])):
        i=r["source_row"];o=orig[i];a=audit[i]
        assert r["organization"]==o["organization"] and r["model"]==o["model"] and r["epoch_date"]==o["publication_date_epoch"] and r["source_urls_json"]==o["source_urls_json"]
        same=[v for v in events.values() if norm(v["organization"])==norm(o["organization"]) and norm(v["model_family"])==norm(o["model"])]
        x={v["event_id"] for v in same if v["event_date"]==o["publication_date_epoch"]}
        if a["cp33_new_exact_source_context"]:x.add(a["cp33_new_exact_source_context"])
        assert set(filter(None,r["registry_context_event_ids"].split(";")))==x
        assert set(filter(None,r["shared_exact_source_url_event_ids"].split(";")))=={v["event_id"] for v in events.values() if v["source_url"] in json.loads(o["source_urls_json"])}
        k=tuple(norm(o[f]) for f in dup_fields);prior=seen.get(k,"");seen.setdefault(k,i)
        assert r["duplicate_of_source_row"]==prior
        want="OUTSIDE_PRICE_PERIOD" if a["inside_frozen_price_dates"]!="True" else "DUPLICATE_KEY_REVIEW" if prior else "REGISTRY_CONTEXT_LINKED" if x else "HOLD_DATE_MISMATCH" if same else "HOLD_CONTEXT_ONLY" if a["any_tracked_context"]=="True" else "HOLD_NO_TRACKED_CONTEXT"
        assert r["disposition"]==want and r["reason"] and r["exact_revision_availability_verified"]=="not_certified_by_this_audit"
    s=load(42,"summary.json");assert s["candidate_dispositions"]==dict(C.Counter(r["disposition"] for r in cand))
    ep=unique(load(39,"model_release_impact_database.csv.gz"),lambda r:r["event_id"])
    prof=unique(load(34,"model_event_profiles.csv.gz"),lambda r:r["event_id"])
    btc=unique(load(36,"btc_model_event_profiles.csv.gz"),lambda r:r["event_id"])
    assert set(ep)==set(prof)==set(btc)==set(events)
    win=unique(load(36,"btc_cp35_windows.csv.gz"),lambda r:(r["anchor_week_start"],r["horizon_weeks_after_anchor"]))
    orig35=unique(load(35,"joint_weekly_windows.csv.gz"),lambda r:(r["anchor_week_start"],r["horizon_weeks_after_anchor"]))
    assert set(win)==set(orig35) and len(win)==475
    for k,r in orig35.items():assert all(win[k][col]==v for col,v in r.items())
    outs=("token_sensitivity","h100_sxm_rented_offer","a100_sxm4_rented_offer")
    for i,r in ep.items():
        p=prof[i];z=btc[i];e=events[i];assert all(r[k]==e[k] for k in ("organization","model_family","event_date","event_stage","source_url","broad_role","core_role"))
        assert r["anchor_week_start"]==p["anchor_week_start"]
        for h in (0,1,2,4):
            w=win.get((r["anchor_week_start"],str(h)))
            assert r[f"common_h{h}_support"]==str(bool(w and e["broad_role"]!="out_of_scope"))
            if h in (1,4):
                assert r[f"hashrate_h{h}_pct"]==z[f"hashrate_eh_s_h{h}_pct"] and r[f"btc_price_h{h}_pct"]==z[f"btc_usd_h{h}_pct"]
                for y in outs:
                    y0="token_scope_fix_timing" if y=="token_sensitivity" else y
                    assert r[f"{y}_h{h}_pct"]==p[f"{y0}_h{h}_change"]
        w=win.get((r["anchor_week_start"],"4"))
        if r["broad_role"]=="out_of_scope":assert r["attribution_gate"]=="OUT_OF_SCOPE"
        elif w is None:assert r["attribution_gate"]=="UNSUPPORTED_COMMON_WINDOW"
        else:assert int(w["post_org_days"])>1 and r["attribution_gate"]=="OVERLAPPING_REGISTERED_ORG_DAYS"
        assert r["causal_effect"]=="not_identified"
    assert dict(C.Counter(r["attribution_gate"] for r in ep.values()))==s["event_attribution_gates"]
    context=unique([r for r in load(34,"calendar_context.csv.gz") if r["frequency"]=="weekly"],lambda r:(r["anchor_period_start"],r["horizon_periods_after_anchor"],r["date_shift_days"]))
    stat=unique(load(40,"reaction_summary.csv"),lambda r:(r["sample"],r["horizon"],r["date_shift"],r["definition"],r["group"],r["outcome"]))
    old=unique(load(35,"joint_cohort_summary.csv"),lambda r:(r["horizon_weeks_after_anchor"],r["date_shift_days"],r["event_definition"],r["group"]))
    contrast=unique(load(40,"open_closed_contrasts.csv"),lambda r:(r["sample"],r["horizon"],r["date_shift"],r["definition"],r["outcome"]))
    expected=set()
    for (date,h),r in win.items():
        for shift in ("-1","0","1"):
            c=context[date,h,shift]
            for role in ("broad","core"):
                for y in outs:expected.add(("all",h,shift,role,c[role+"_group"],y))
        if h=="4":
            c=context[date,h,"0"];reg=r["h100_source_regime"]+"|"+r["a100_source_regime"]
            phase=str(((dt.date.fromisoformat(date)-dt.date(2024,6,3)).days//7)%5)
            for k in ("era:"+reg,"phase:"+phase):
                for y in outs:expected.add((k,h,"0","broad",c["broad_group"],y))
    assert set(stat)==expected
    for key,r in stat.items():
        sample,h,shift,role,group,y=key; rows=[]
        for (date,hh),w in win.items():
            if h!=hh:continue
            c=context[date,h,shift]
            if c[role+"_group"]!=group:continue
            if sample.startswith("era:") and sample!="era:"+w["h100_source_regime"]+"|"+w["a100_source_regime"]:continue
            if sample.startswith("phase:") and int(sample.split(":")[1])!=((dt.date.fromisoformat(date)-dt.date(2024,6,3)).days//7)%5:continue
            rows.append((w,c))
        a=[float(w[y+"_post"]) for w,c in rows];pre=[w for w,c in rows if w["complete_pre_post_all_series"]=="True"]
        assert len(a)==int(r["n"]) and len(pre)==int(r["n_common_pre"])
        assert (sum(v>0 for v in a),sum(v<0 for v in a),sum(v==0 for v in a))==tuple(int(r[k]) for k in ("n_positive","n_negative","n_zero"))
        near(r["median_pct"],median(a));near(r["q1_pct"],quantile(a,.25));near(r["q3_pct"],quantile(a,.75));near(r["median_abs_pct"],median(list(map(abs,a))))
        near(r["median_pre_pct"],median([float(w[y+"_pre"]) for w in pre]));near(r["median_post_pct_on_pre_support"],median([float(w[y+"_post"]) for w in pre]));near(r["median_net_log_pp"],median([float(w[y+"_net_additive"]) for w in pre]))
        assert int(r["n_multiple_registered_org_days"])==sum(int(c["post_org_days"])>1 for w,c in rows)
        assert int(r["n_later_registered"])==sum(int(c["later_records"])>0 for w,c in rows)
        if sample=="all":
            o=old[h,shift,role,group];assert int(o["unique_anchor_weeks"])==len(a)
            near(o[y+"_median_post"],r["median_pct"]);near(o[y+"_median_net_additive_complete_pre_post"],r["median_net_log_pp"])
        if sample.startswith("phase:"):
            ds=sorted(dt.date.fromisoformat(w["anchor_week_start"]) for w,c in rows)
            assert all((b-a).days>=35 for a,b in zip(ds,ds[1:]))
    expected_contrasts={(a,h,d,r,y) for a,h,d,r,g,y in expected}
    assert set(contrast)==expected_contrasts
    for (a,h,d,r,y),v in contrast.items():
        o=stat.get((a,h,d,r,"open_only",y),{});c=stat.get((a,h,d,r,"closed_only",y),{})
        n0=int(o.get("n",0));n1=int(c.get("n",0));m0=int(o.get("n_common_pre",0));m1=int(c.get("n_common_pre",0))
        assert (n0,n1,m0,m1)==tuple(int(v[k]) for k in ("open_n","closed_n","open_pre_n","closed_pre_n"))
        nmin=5 if a.startswith("phase:") else 1
        near(v["open_minus_closed_median_pp"],float(o["median_pct"])-float(c["median_pct"]) if min(n0,n1)>=nmin else "")
        near(v["open_minus_closed_net_log_pp"],float(o["median_net_log_pp"])-float(c["median_net_log_pp"]) if min(m0,m1)>=nmin else "")
    for y in outs:
        p=[float(v["open_minus_closed_median_pp"]) for k,v in contrast.items() if k[0].startswith("phase:") and k[-1]==y and v["open_minus_closed_median_pp"]!=""]
        assert len(p)==s["phase_ranges"][y]["n"];near(min(p),s["phase_ranges"][y]["low"]);near(max(p),s["phase_ranges"][y]["high"])
    # Independent EIA dimensional arithmetic and actual source-cell locators.
    ea=load(41,"eia_state_power.csv");assert len(ea)==392==s["electricity_rows"]
    assert len({(r["state"],r["sector"],r["month"]) for r in ea})==392
    assert {r["state"] for r in ea}==set("TX NC GA NY WA PA KY".split())
    assert {r["sector"] for r in ea}=={"industrial","commercial"}
    errs=[]
    for r in ea:
        assert r["workbook_sheet"]=="Monthly-States" and r["price_cell"]==("P" if r["sector"]=="industrial" else "L")+r["workbook_row"]
        assert r["data_status"] in ("Final","Preliminary") and float(r["sales_mwh"])>0
        errs.append(abs(float(r["revenue_thousand_usd"])*1000/(float(r["sales_mwh"])*1000)*100-float(r["price_cents_kwh"])))
    near(max(errs),s["eia_price_arithmetic_max_abs_cents_kwh"]);assert max(errs)<.01
    mc=load(41,"mittal_region_coverage.csv");assert len(mc)==363==s["mittal_region_groups"] and sum(int(r["n_source_rows"]) for r in mc)==7550
    for r in mc:
        months=r["months_present"].split(";");assert len(set(months))==len(months)==int(r["n_months"])<=28
        assert months==sorted(months) and months[0]==r["first_month"] and months[-1]==r["last_month"]
        assert r["facility_mapping"]=="unverified" and r["market_quantity_available"]=="no" and r["actual_paid_rate"]=="no"
    assert sum(int(r["n_months"])==28 for r in mc)==85
    fm=load(41,"facility_final_gates.csv");assert len(fm)==14 and all(r["final_gate"]=="UNCERTAIN_NO_CAUSAL_ESTIMATE" for r in fm)
    assert len(load(41,"facility_electricity_context.csv"))==len(load(38,"milestones.csv"))==48
    index=load(43,"compute_index_panel.csv");assert index==load(36,"aligned_weekly_levels.csv") and len(index)==131
    doc=data(43,"dashboard.html").read_text();j=json.loads(doc.split('<script id="data" type="application/json">',1)[1].split('</script>',1)[0])
    assert j["levels"]==index and len(j["events"])==292
    fields=list(j["events"][0]);assert j["events"]==[{k:r[k] for k in fields} for r in ep.values()]
    assert len(load(42,"final_gates.csv"))==8
    print(json.dumps({"status":"PASS","candidate_rows":len(cand),"event_rows":len(ep),"joint_windows":len(win),"reaction_rows":len(stat),"contrasts":len(contrast),"electricity_rows":len(ea),"coverage_groups":len(mc),"facility_gates":len(fm),"input_hashes":len(m["input_hashes"]),"generated_output_hashes":len(m["outputs"]),"scope":"frozen-data joins, arithmetic, and artifacts; not causal or original-source validity"},indent=2))
if __name__=="__main__":main()
