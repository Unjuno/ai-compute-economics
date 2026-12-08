"""CP39-43 bounded v2.0 synthesis. CP01-38 inputs remain immutable.
Python 3.12 standard library. --check rebuilds generated artifacts without writing.
CP41 frozen extracted EIA rows and Mittal coverage are separate acquisition inputs.
"""
import argparse, collections as C, csv, datetime as dt, gzip, hashlib, html, io, json, math, statistics as st, unicodedata
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; BASE="data/collection_"
INPUTS={}; GENERATED={}
D=dt.date.fromisoformat
OUTCOMES=("token_sensitivity","h100_sxm_rented_offer","a100_sxm4_rented_offer")
PROFILES=("token_scope_fix_timing","h100_sxm_rented_offer","a100_sxm4_rented_offer")
LABELS=dict(zip(OUTCOMES,("トークン感度指数","H100 SXM提示価格","A100 SXM4提示価格")))
MAIN=("open_only","closed_only","mixed")
def read(path):
    b=(ROOT/path).read_bytes(); INPUTS[path]=hashlib.sha256(b).hexdigest()
    if path.endswith(".gz"):b=gzip.decompress(b)
    if path.endswith(".json"):return json.loads(b)
    return list(csv.DictReader(io.StringIO(b.decode("utf-8"))))
def coll(n,name):return read(f"{BASE}{n:02d}/{name}")
def save(n,name,rows):
    assert rows
    s=io.StringIO(newline=""); w=csv.DictWriter(s,list(rows[0]),lineterminator="\n");w.writeheader();w.writerows(rows)
    b=s.getvalue().encode()
    if name.endswith(".gz"):b=gzip.compress(b,mtime=0)
    GENERATED[f"{BASE}{n:02d}/{name}"]=b
def txt(path,s): GENERATED[path]=s.encode()
def js(n,name,obj):txt(f"{BASE}{n:02d}/{name}",json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False)+"\n")
def fmt(x):return "" if x is None else round(x,8)
def norm(s):return " ".join(unicodedata.normalize("NFKC",s).casefold().split())
def median(x):return fmt(st.median(x)) if x else ""
def quantile(x,q):
    x=sorted(x);k=(len(x)-1)*q;i=int(k)
    return fmt(x[i]+(x[min(i+1,len(x)-1)]-x[i])*(k-i))
def build():
    design=coll(39,"design.json")
    a=coll(6,"epoch_candidate_ledger.csv.gz"); b={r["source_row"]:r for r in coll(33,"candidate_context_audit.csv.gz")}; q={r["source_row"]:r for r in coll(16,"candidate_review_queue.csv.gz")}
    e=coll(33,"final_event_register.csv.gz"); p=coll(34,"model_event_profiles.csv.gz"); bt={r["event_id"]:r for r in coll(36,"btc_model_event_profiles.csv.gz")}
    assert len(a)==len(b)==len(q)==890 and len(e)==len(p)==len(bt)==292
    ek=C.defaultdict(list); exact=C.defaultdict(list); ur=C.defaultdict(list); ids={r["event_id"]:r for r in e}
    for r in e:
        k=(norm(r["organization"]),norm(r["model_family"]))
        ek[k].append(r);exact[k+(r["event_date"],)].append(r);ur[r["source_url"]].append(r)
    seen={}; candidates=[]
    for r in sorted(a,key=lambda x:int(x["source_row"])):
        i=r["source_row"];z=b[i];v=q[i];assert (r["model"],r["organization"])==(z["model"],z["organization"])
        k=(norm(r["organization"]),norm(r["model"])); date=r["publication_date_epoch"]
        dup=tuple(norm(r[x]) for x in ("organization","model","publication_date_epoch","accessibility_epoch","open_weights_epoch","base_model_epoch","foundation_model_epoch"))
        prior=seen.get(dup,"");seen.setdefault(dup,i)
        ex=exact.get(k+(date,),[]);family=ek.get(k,[]);explicit=z["cp33_new_exact_source_context"]
        links=sorted({x["event_id"] for x in ex}|({explicit} if explicit else set()))
        assert all(x in ids for x in links)
        urls=json.loads(r["source_urls_json"]);urlmatches=sorted({x["event_id"] for u in urls for x in ur.get(u,[])})
        if z["inside_frozen_price_dates"]!="True":status,why="OUTSIDE_PRICE_PERIOD","Epoch date outside frozen price range; retain candidate"
        elif prior:status,why="DUPLICATE_KEY_REVIEW","Same normalized candidate key as earlier row; preserve both"
        elif links:status,why="REGISTRY_CONTEXT_LINKED","Exact normalized organization/model/date or explicit CP33 source-row link; not exact access verification"
        elif family:status,why="HOLD_DATE_MISMATCH","Same normalized organization/model with another event date; cannot infer access date"
        elif z["any_tracked_context"]=="True":status,why="HOLD_CONTEXT_ONLY","Retrieval or family-level context; no strict registry identity/date link"
        else:status,why="HOLD_NO_TRACKED_CONTEXT","No tracked primary/family context in CP33"
        candidates.append(dict(source_row=i,organization=r["organization"],model=r["model"],epoch_date=date,epoch_accessibility=r["accessibility_epoch"],base_model=r["base_model_epoch"],foundation_model=r["foundation_model_epoch"],source_urls_json=r["source_urls_json"],prior_context=z["any_tracked_context"],cp16_review_state=v["review_queue_state"],possible_date_placeholder=v["possible_date_placeholder"],duplicate_of_source_row=prior,registry_context_event_ids=";".join(links),same_org_model_other_event_ids=";".join(sorted(x["event_id"] for x in family if x["event_date"]!=date)),shared_exact_source_url_event_ids=";".join(urlmatches),disposition=status,reason=why,exact_revision_availability_verified="not_certified_by_this_audit"))
    save(39,"candidate_dispositions.csv.gz",candidates)
    panel=coll(36,"btc_cp35_windows.csv.gz"); ctx={(r["anchor_period_start"],r["horizon_periods_after_anchor"],r["date_shift_days"]):r for r in coll(34,"calendar_context.csv.gz") if r["frequency"]=="weekly"}
    win={(r["anchor_week_start"],r["horizon_weeks_after_anchor"]):r for r in panel}
    assert len(win)==len(panel)==475
    event_rows=[]
    for r in p:
        d=r["anchor_week_start"];row={k:r[k] for k in ("event_id","organization","model_family","event_date","event_stage","weight_status","scope","date_basis","source_url","broad_role","core_role","org_day_cluster","anchor_week_start","anchor_week_ending","other_registered_org_days_5_links")}
        for lbl,prof in zip(OUTCOMES,PROFILES):
            for h in (1,4):
                row[f"{lbl}_h{h}_pct"]=r[f"{prof}_h{h}_change"]
                row[f"{lbl}_h{h}_support"]="observed" if row[f"{lbl}_h{h}_pct"]!="" else "out_of_scope_or_incomplete_source_calendar_support"
            for suffix in ("h4_pre_change","h4_net_additive","h4_series_id","peak_abs_week_offset","peak_week_change_pct","first_abs_ge_0_5pct_offset"):
                row[f"{lbl}_{suffix}"]=r[f"{prof}_{suffix}"]
        for h in (0,1,2,4):
            w=win.get((d,str(h)))
            row[f"common_h{h}_support"]=str(bool(w and r["broad_role"]!="out_of_scope"))
            row[f"common_h{h}_reason"]="joint_full_post_support" if row[f"common_h{h}_support"]=="True" else "out_of_scope" if r["broad_role"]=="out_of_scope" else "missing_or_incomplete_joint_window"
            if h in (1,4):
                row[f"hashrate_h{h}_pct"]=bt[r["event_id"]][f"hashrate_eh_s_h{h}_pct"]
                row[f"btc_price_h{h}_pct"]=bt[r["event_id"]][f"btc_usd_h{h}_pct"]
        w=win.get((d,"4")); row["attribution_gate"]="OUT_OF_SCOPE" if r["broad_role"]=="out_of_scope" else "UNSUPPORTED_COMMON_WINDOW" if not w else "OVERLAPPING_REGISTERED_ORG_DAYS" if int(w["post_org_days"])>1 else "NO_CREDIBLE_COUNTERFACTUAL"
        row["causal_effect"]="not_identified";event_rows.append(row)
    save(39,"model_release_impact_database.csv.gz",event_rows)
    g=C.defaultdict(list)
    for r in panel:
        d=r["anchor_week_start"];h=int(r["horizon_weeks_after_anchor"]);regime=r["h100_source_regime"]+"|"+r["a100_source_regime"]
        for off in (-1,0,1):
            c=ctx[d,str(h),str(off)]
            for role in ("broad","core"):
                g[("all",h,off,role,c[role+"_group"])].append((r,c))
        if h==4:
            c=ctx[d,"4","0"];group=c["broad_group"]
            g[("era:"+regime,h,0,"broad",group)].append((r,c))
            phase=((D(d)-D("2024-06-03")).days//7)%5
            g[("phase:"+str(phase),h,0,"broad",group)].append((r,c))
    stats=[]
    for (s,h,off,role,group),rs in sorted(g.items()):
        ds=sorted(D(r["anchor_week_start"]) for r,c in rs)
        if s.startswith("phase:"):assert all((b-a).days>=35 for a,b in zip(ds,ds[1:]))
        for y in OUTCOMES:
            post=[float(r[y+"_post"]) for r,c in rs];pre=[r for r,c in rs if r["complete_pre_post_all_series"]=="True"]
            stats.append(dict(sample=s,horizon=h,date_shift=off,definition=role,group=group,outcome=y,n=len(post),median_pct=median(post),q1_pct=quantile(post,.25),q3_pct=quantile(post,.75),n_positive=sum(x>0 for x in post),n_negative=sum(x<0 for x in post),n_zero=sum(x==0 for x in post),median_abs_pct=median([abs(x) for x in post]),n_common_pre=len(pre),median_pre_pct=median([float(r[y+"_pre"]) for r in pre]),median_post_pct_on_pre_support=median([float(r[y+"_post"]) for r in pre]),median_net_log_pp=median([float(r[y+"_net_additive"]) for r in pre]),n_multiple_registered_org_days=sum(int(c["post_org_days"])>1 for r,c in rs),n_later_registered=sum(int(c["later_records"])>0 for r,c in rs)))
    save(40,"reaction_summary.csv",stats)
    keys={(r["sample"],r["horizon"],r["date_shift"],r["definition"],r["group"],r["outcome"]):r for r in stats}
    contrasts=[]
    for s,h,off,role,y in sorted({(r["sample"],r["horizon"],r["date_shift"],r["definition"],r["outcome"]) for r in stats}):
        o=keys.get((s,h,off,role,"open_only",y));c=keys.get((s,h,off,role,"closed_only",y));no=o["n"] if o else 0;nc=c["n"] if c else 0
        enough=no>=5 and nc>=5 if s.startswith("phase:") else no>0 and nc>0
        pn=o["n_common_pre"] if o else 0;cn=c["n_common_pre"] if c else 0
        pre_enough=pn>=5 and cn>=5 if s.startswith("phase:") else pn>0 and cn>0
        contrasts.append(dict(sample=s,horizon=h,date_shift=off,definition=role,outcome=y,open_n=no,closed_n=nc,open_minus_closed_median_pp=fmt(o["median_pct"]-c["median_pct"]) if enough else "",open_pre_n=pn,closed_pre_n=cn,open_minus_closed_net_log_pp=fmt(o["median_net_log_pp"]-c["median_net_log_pp"]) if pre_enough else "",status="descriptive_only" if enough else "withheld_small_or_empty_group"))
    save(40,"open_closed_contrasts.csv",contrasts)
    # Index panel is a registry of separate measurements, never an aggregate of hashes and prices.
    levels=coll(36,"aligned_weekly_levels.csv"); save(43,"compute_index_panel.csv",levels)
    electricity=coll(41,"eia_state_power.csv"); coverage=coll(41,"mittal_region_coverage.csv"); receipts=coll(41,"source_receipts.json")
    fac=coll(38,"identification_gates.csv"); src=coll(38,"sources.csv"); ms=coll(38,"milestones.csv")
    sources=[
        dict(source="EIA-861M",url=receipts["eia"]["source_page"],availability="392 state-sector-month rows from workbook",period="2024-06..2026-09",region="7 states",quantity="state electricity sales MWh; not facility meters",decision="context_only",blocker="state retail sector average, not site price or same GPU market"),
        dict(source="Mittal pinned provider panel",url=receipts["mittal"]["url"],availability="raw exact hash checked; coverage aggregates published",period="2024-06..2026-09",region="provider-specific region strings",quantity="n_quotes is quote count not available GPU stock",decision="coverage_only",blocker="no facility verified region mapping, transactions or matched capacity panel"),
        dict(source="Vast official market metrics",url="https://github.com/vast-ai/docs/blob/main/host/market-metrics.mdx",availability="host key required; no unauthorized access attempted",period="history available per docs; coverage not verified",region="current locations endpoint separate from history",quantity="historical count and price according to docs",decision="not_acquired",blocker="authorization; historical region cross-tab not documented"),
        dict(source="gpurentalprices",url="https://huggingface.co/datasets/gpurentalprices/gpu-rental-prices",availability="public card reviewed; no raw download in bounded audit",period="starts 2026-07-05",region="provider offers",quantity="not established",decision="future_candidate",blocker="short history and no verified facility matched quantity"),
        dict(source="Lantern Works v1",url="https://doi.org/10.17632/2pmw5nzx4x.1",availability="public archive description reviewed; no raw download",period="2026-10-27..2026-11-28 archive",region="tracked cloud offers",quantity="not established",decision="future_candidate",blocker="short history and no verified facility matched quantity")]
    save(41,"source_access_gates.csv",sources)
    states={"Texas US":"TX","North Carolina US":"NC","Georgia US":"GA","New York US":"NY","Washington US":"WA","Pennsylvania US":"PA","Kentucky US":"KY"}
    ep={(r["month"],r["state"],r["sector"]):r for r in electricity}
    state_context=[]
    for r in ms:
        state=states.get(r["region"],"");lo=r["event_date_low"][:7];hi=r["event_date_high"][:7]
        out={k:r[k] for k in ("record_id","facility_id","region","metric","status","event_date_low","event_date_high")}
        out["eia_state"]=state;out["state_context_month"]=lo if lo==hi else ""
        for sec in ("industrial","commercial"):
            out[sec+"_cents_kwh"]=ep.get((lo,state,sec),{}).get("price_cents_kwh","") if lo==hi and r["status"]!="plan_or_commitment" else ""
        out["context_status"]="same_state_same_month_only" if out["industrial_cents_kwh"]!="" else "no_monthly_context_or_plan"
        out["causal_use"]="no";state_context.append(out)
    save(41,"facility_electricity_context.csv",state_context)
    gates=[]
    for r in fac:
        state=next((states.get(x["region"],"") for x in ms if x["facility_id"]==r["facility_id"]),"")
        gates.append(dict(**r,state_eia_context="yes" if state else "no",same_market_gpu_price_and_quantity="not_verified",eligible_counterfactual="not_verified",final_gate="UNCERTAIN_NO_CAUSAL_ESTIMATE"))
    save(41,"facility_final_gates.csv",gates)
    eia_error=max(abs(100*float(r["revenue_thousand_usd"])/float(r["sales_mwh"])-float(r["price_cents_kwh"])) for r in electricity)
    primary=[r for r in stats if r["sample"]=="all" and r["horizon"]==4 and r["date_shift"]==0 and r["definition"]=="broad"]
    pc=[r for r in contrasts if r["sample"]=="all" and r["horizon"]==4 and r["date_shift"]==0 and r["definition"]=="broad"]
    phases=[r for r in contrasts if r["sample"].startswith("phase:") and r["open_minus_closed_median_pp"]!=""]
    phase_ranges={y:dict(n=sum(r["outcome"]==y for r in phases),low=min([r["open_minus_closed_median_pp"] for r in phases if r["outcome"]==y],default=None),high=max([r["open_minus_closed_median_pp"] for r in phases if r["outcome"]==y],default=None)) for y in OUTCOMES}
    primary_n=sum(r["n"] for r in primary if r["outcome"]==OUTCOMES[0])
    er={y:[r for r in contrasts if r["sample"].startswith("era:") and r["outcome"]==y] for y in OUTCOMES}
    event_c=C.Counter(r["attribution_gate"] for r in event_rows)
    cp37=coll(37,"summary.json");cp36=coll(36,"manifest.json")
    gaps=coll(33,"final_acquisition_gaps.csv")
    final_gates=[dict(gate="candidate_dispositions",status="PASS_BOUNDED",evidence="890 original candidate row IDs with explicit dispositions; not exact revision completeness",remaining="new primary availability evidence for held rows"),dict(gate="price_reaction",status="PASS_DESCRIPTIVE",evidence="292 event profiles; 475 joint calendar windows; fixed common support, period and phase sensitivity",remaining="precise reaction timing and individual causal attribution not identified"),dict(gate="regional_electricity_and_facilities",status="PASS_CONTEXT_ONLY",evidence="392 state-sector-month observations; pinned regional quote coverage; 14 facility gates",remaining="actual facility meter, treatment quantity, same market GPU quantity and valid comparison"),dict(gate="btc_forecast",status="FAIL_LOCKED_INCREMENTAL_GATE",evidence="CP37 69 pseudo-OOS weeks; 0/3 primary outcomes pass",remaining="real-time vintages or unused evaluation sample"),dict(gate="causal_model_effect",status="UNCERTAIN",evidence="registered overlap; no verified fixed-revision counterfactual",remaining="credible exposure variation and effective price timestamps"),dict(gate="facility_causal_effect",status="UNCERTAIN",evidence="0/14 facility gates ready",remaining="matched regional outcome and controls"),dict(gate="actual_payment_quality_task_cost",status="UNCERTAIN",evidence="CP33 unresolved actual paid prices and fixed task costs",remaining="itemized settlements, usage, task success, effective prices"),dict(gate="reproducible_delivery",status="PASS_GENERATED_ARTIFACTS",evidence="frozen-input builder and separate verifier; CI status external to static artifacts",remaining="external raw workbook/panel bytes held in acquisition cache, optional raw check")]
    save(42,"final_gates.csv",final_gates)
    summary=dict(candidate_rows=len(candidates),candidate_dispositions=dict(sorted(C.Counter(r["disposition"] for r in candidates).items())),candidate_context_links=sum(bool(r["registry_context_event_ids"]) for r in candidates),candidate_exact_availability_certified=0,registry_records=len(event_rows),event_attribution_gates=dict(sorted(event_c.items())),h4_main_common_records=sum(r["broad_role"] in ("open_weight_release","closed_service_candidate") and r["common_h4_support"]=="True" for r in event_rows),h4_main_common_weeks=len({r["anchor_week_start"] for r in event_rows if r["broad_role"] in ("open_weight_release","closed_service_candidate") and r["common_h4_support"]=="True"}),h4_primary_weeks=primary_n,h4_primary_all_have_later_events=all(int(r["later_records"])>0 for r in panel if r["horizon_weeks_after_anchor"]=="4"),reaction_rows=len(stats),contrast_rows=len(contrasts),primary=primary,primary_contrasts=pc,phase_ranges=phase_ranges,era_contrasts=er,cp37_test_weeks=cp37["test_weeks"],cp37_primary_pass=sum(r["signal"]=="EXPLORATORY_SIGNAL" for r in cp37["primary"]),electricity_rows=len(electricity),electricity_months=len({r["month"] for r in electricity}),electricity_latest=max(r["month"] for r in electricity),electricity_states=sorted({r["state"] for r in electricity}),eia_price_arithmetic_max_abs_cents_kwh=fmt(eia_error),mittal_region_groups=len(coverage),mittal_region_input_rows=sum(int(r["n_source_rows"]) for r in coverage),mittal_region_full_28_month_groups=sum(r["n_months"]=="28" for r in coverage),facility_gates=len(gates),facility_ready=0,facility_rows_with_eia_context=sum(r["context_status"]=="same_state_same_month_only" for r in state_context),frozen_price_cutoff="2026-11-29",limits="Bounded descriptive v2.0; not causal identification, live forecast, full market or complete release census. EIA state retail averages not facility electricity prices. GPU offers not transactions.")
    js(42,"summary.json",summary)
    return summary,event_rows,levels,final_gates,pc,primary
def render(s,events,levels,gates,pc,primary):
    f=lambda x:f"{x:+.3f}" if isinstance(x,(int,float)) else "—"
    tab="\n".join("| "+r["group"]+" | "+str(r["n"])+" | "+LABELS[r["outcome"]]+" | "+f(r["median_pct"])+" | "+f(r["q1_pct"])+" ～ "+f(r["q3_pct"])+" | "+str(r["n_positive"])+"/"+str(r["n_negative"])+"/"+str(r["n_zero"])+" |" for r in primary)
    ct="\n".join(f"| {LABELS[r['outcome']]} | {r['open_n']}/{r['closed_n']} | {f(r['open_minus_closed_median_pp'])} | {f(r['open_minus_closed_net_log_pp'])} | {s['phase_ranges'][r['outcome']]['n']} | {f(s['phase_ranges'][r['outcome']]['low'])} ～ {f(s['phase_ranges'][r['outcome']]['high'])} |" for r in pc)
    counts="\n".join(f"| {k} | {v} |" for k,v in s["candidate_dispositions"].items())
    gt="\n".join(f"| {r['gate']} | {r['status']} | {r['remaining']} |" for r in gates)
    report=f"""# AI Compute Economics v2.0 — bounded research report (CP43)

## 結論

固定した研究範囲（価格期間 2024-06-02〜2026-11-29）におけるモデル公開とAI計算価格、BTC、設備転用の記述的分析を統合した。価格変動はモデル種別・期間・価格定義で異なる。個別モデルへの因果帰属、世界市場の実支払価格、品質調整済みタスク費用、BTC指標による実時間予測力は識別していない。負の結果・欠測も成果として保存する。

## 1. モデル公開台帳

890候補は元の行IDを維持し、CP06/16/33の根拠を追跡可能にした。候補を市場全体の完全母集団と扱わない。正規化組織・モデル名・日付の一致、またはCP33の明示リンクは登録文脈の照合であり、モデル改訂版の実際のアクセス時点の認証ではない。共有URLだけで同一モデルとしない。

| 判定 | 行数 |
|---|---:|
{counts}

登録済みイベント292件の全てに価格反応（または欠測理由）、BTCのH1/H4、重複・帰属ゲートを付与した。主要 broad-role でH4共通支持があるのは{s['h4_main_common_records']}記録・{s['h4_main_common_weeks']}暦週。H4の全{s['h4_primary_weeks']}共通窓に後続登録イベントが存在する。個別の因果ランキングは禁止。

## 2. 価格反応（記述）

主要窓H4は公開週を含む5週リンク。単位は普通%（価格変化）、群間の中央値差はpp。IQRは標本内のばらつきであり信頼区間ではない。0は観測上変化なし。時点ラベルは完全な同期価格を保証しない。open-only/closed-onlyは反対の主要分類がないという意味で、他イベントや交絡のない処置群ではない。

| 群 | 暦週 | 系列 | 中央値% | Q1–Q3% | 正/負/ゼロ |
|---|---:|---|---:|---:|---:|
{tab}

| 系列 | open/closed週 | 中央値差pp | 等長前期間差の中央値差 log pp | 有効位相数 | 非重複位相別中央値差pp範囲 |
|---|---:|---:|---:|---:|---:|
{ct}

5つの位相はアンカー週番号 mod 5 により固定。各位相の窓はリンクを共有しないが、位相間は重複し、独立した実験ではない。各群5件以上の位相のみ差を表示。比較に使える件数、取得区間、日付±1日・core/broad、H0/1/2/4の全条件は反応・コントラスト表で監査できる。等長前後の差は単なる時系列対比で、DiDではない。効果推定の符号・精度・遅延を因果として保証しない。

## 3. BTC・電力・地域

CP36の121週条件付き関連とCP37の{s['cp37_test_weeks']}週擬似外標本検証を維持。頑健な追加予測改善{s['cp37_primary_pass']}/3、再探索なし。BTCハッシュレートをAI FLOPS、設備の電力、GPU台数に換算しない。CP38の14施設・施設群にEIA-861Mの州別商業・工業電力価格（{s['electricity_rows']}行、{len(s['electricity_states'])}州、{s['electricity_months']}か月、2026年9月まで）を追加。州平均の小売価格は施設の実際の契約単価ではない。施設事象{s['facility_rows_with_eia_context']}行に同州同月の文脈を付与した（処置アウトカムではない）。

Mittalのピン済み生データを再取得し、元SHA-256一致を確認。2024-06〜2026-09のH100 SXM、A100 40/80GB SXMの正のindex対象観測{s['mittal_region_input_rows']}行から、提供者・地域ラベル・GPU・市場区分の{s['mittal_region_groups']}系列を調べ、28か月すべてあるのは{s['mittal_region_full_28_month_groups']}系列。地域ラベルが施設所在地に対応するとは限らず、quote countは供給量ではない。元提供者別価格はライセンスの不確かさから再配布せず、集約カバレッジのみ保存。Vast公式APIのホストキー要件を確認し、認証回避せず未取得。短期間の公開新規データ候補はアクセスゲートに記録。対応する市場別GPU取引・数量と適格対照がないため、施設因果推定可能は0/{s['facility_gates']}。

## 4. 研究モデルと変数定義

公開・アクセス変更、性能、需要、供給、採掘採算、電力・資本制約を機構仮説として分離する。価格変化、数量変化、相関、予測、因果は別の測定対象。

|変数|意味|単位・型|定義・条件|
|---|---|---|---|
|P_t|時点tの同一定義価格または指数|USD/GPU-hour、指数点、実スカラー|正値、同一系列・取得区間|
|R|普通価格変化|無次元、百分率表示、実スカラー|100*(P_end/P_start−1)|
|L|加法的価格変化|無次元、log pp、実スカラー|100*ln(P_end/P_start)|
|N|等長前後の加法変化差|log pp、実スカラー|L_post−L_pre、完全共通支持|
|E|電力販売量|MWh、実スカラー|州・月・部門別EIA販売量、正値|
|V|電力販売収入|千USD、実スカラー|同じ州・月・部門|
|p_e|平均電力価格|cent/kWh、実スカラー|100*V/E、出典の丸め・集計方式に依存|

価格比の単位は相殺される。千USD/MWhはUSD/kWhと同じ換算値なので100倍でcent/kWh。EIA公表価格と収入/販売量からの算術値の最大絶対差は{s['eia_price_arithmetic_max_abs_cents_kwh']} cent/kWh（原資料の丸め・集計差を含み、施設単価の検証ではない）。ASIC hashrate EH/s とGPU価格、MW/MWhの直接換算は行わない。

## 5. 終了ゲート

|項目|結果|未解決条件|
|---|---|---|
{gt}

H: 公開・設備・BTCが計算資源価格に関連する方向は固定しない。T: 事前固定の標本、時点、ベースライン、位相・取得区間感度、独立検算。D: 記述研究完了と因果・予測の達成を分離。C: 共通需要ショック、価格カタログ改訂、供給構成、設備新設、採掘効率と移設。U: 観測の選択、価格定義、日付ずれ、改訂、母集団不足を残す。全測定誤差の合成値や因果区間は識別されていない。

## 6. 再現と成果物

- [候補台帳・イベントDB](../data/collection_39/README.md)
- [価格反応・位相感度](../data/collection_40/README.md)
- [地域電力・施設ゲート](../data/collection_41/README.md)
- [統合結果・未解決ゲート](../data/collection_42/README.md)
- [指標パネル・ダッシュボード](../data/collection_43/README.md)
- [CP35基礎研究](final_research_v1_0_ja.md) / [CP36関連](btc_hashrate_ja.md) / [CP37予測](btc_forecast_ja.md) / [CP38施設](mining_ai_conversion_ja.md)

Python 3.12標準ライブラリ、CPU float64; 既存CP36/37再現には既存依存関係とNode 22+。速度ベンチマークではない。凍結ファイルの再生成: python data/collection_43/build_v2.py --check。別実装: python data/collection_43/verify_v2.py。CP41の元workbook及びproviderパネルは取得キャッシュを必要とする（URLとSHA-256保存、凍結subsetとカバレッジはリポジトリ内）。Coin Metrics CommunityデータはCC BY-NC 4.0。商用利用を許諾するものではない。Mittal由来集約カバレッジはCC BY 4.0のコンパイルに由来。既存出典条件を継承する。

研究をこの固定範囲で終了する。新規因果設計は識別に足るデータが得られた時のみ開始する。研究ゴールの強い因果・真の実効価格・実時間予測部分は未達である。
"""
    txt("reports/final_research_v2_0_ja.md",report)
    # No external CDN or JavaScript dependency; offline chart and searchable event table.
    display_fields=("event_date","organization","model_family","source_url","broad_role","token_sensitivity_h4_pct","h100_sxm_rented_offer_h4_pct","a100_sxm4_rented_offer_h4_pct","hashrate_h4_pct","attribution_gate")
    dashboard_events=[{k:r[k] for k in display_fields} for r in events]
    dashboard_summary={k:s[k] for k in ("candidate_rows","registry_records","h4_primary_weeks","facility_ready")}
    j=json.dumps(dict(levels=levels,events=dashboard_events,summary=dashboard_summary),ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    dashboard="""<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>AI Compute Economics v2.0</title>
<style>body{font:15px system-ui,sans-serif;background:#f5f7fa;color:#182638;margin:0}main{max-width:1200px;margin:auto;padding:24px}h1{font-size:30px;margin:0 0 8px}h2{font-size:19px}p,small{line-height:1.6}section{background:white;padding:18px;margin:14px 0;border:1px solid #d6dee7;border-radius:10px}.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:12px}.kpi{padding:12px;background:#edf2f6;border-radius:6px}.kpi b{display:block;font-size:25px}select,input{font:inherit;padding:8px;border:1px solid #8796a8;border-radius:5px}table{width:100%;border-collapse:collapse;font-size:13px}th,td{text-align:left;padding:8px;border-bottom:1px solid #dde4ec}th{background:#e8eef4;position:sticky;top:0}.scroll{overflow:auto;max-height:460px}svg{width:100%;height:auto}a{color:#1758a0}.muted{color:#556579}.negative{color:#a04435}.positive{color:#176e5c}</style>
<main><h1>AI Compute Economics v2.0</h1><p>2024-06-02 – 2026-11-29 | CP43 固定標本・記述研究。因果効果と実取引価格ではない。</p><div class="kpis" id="k"></div>
<section><h2>市場時系列</h2><label>系列 <select id="series"></select></label><div id="chart"></div><p class="muted" id="unit"></p></section>
<section><h2>公開別価格反応</h2><p>H4は公開週を含む5週間の変化。重複したイベントは独立標本ではない。空欄は欠測。</p><label>検索 <input id="search" placeholder="モデル / 組織"></label> <label>分類 <select id="role"><option value="">すべて</option></select></label><p id="count"></p><div class="scroll"><table><thead><tr><th>日付</th><th>組織・モデル</th><th>トークン %</th><th>H100 %</th><th>A100 %</th><th>BTC hash %</th><th>帰属ゲート</th></tr></thead><tbody id="rows"></tbody></table></div></section>
<section><h2>研究の限界</h2><p>GPUは提示価格、tokenはカタログ指数。BTCは採掘ハッシュレート。EIAは州別平均電力価格であり施設の実支払ではない。CC BY-NC 4.0 Coin Metrics Community Data; other sources retain original terms.</p><p><a href="../../reports/final_research_v2_0_ja.md">統合研究報告</a> · <a href="../collection_42/final_gates.csv">終了ゲート</a> · <a href="../collection_39/model_release_impact_database.csv.gz">イベントDB</a> · <a href="../collection_36/NOTICE.md">BTC出典・ライセンス</a></p></section></main>
<script id="data" type="application/json">"""+j+"""</script><script>
const D=JSON.parse(document.querySelector('#data').textContent), $=s=>document.querySelector(s), mk=(t,x)=>{let e=document.createElement(t);e.textContent=x;return e};
for(const [name,n] of [['候補行',D.summary.candidate_rows],['イベント',D.summary.registry_records],['H4共通窓',D.summary.h4_primary_weeks],['因果推定可能施設',D.summary.facility_ready]]){let x=mk('div','');x.className='kpi';x.append(mk('b',n),mk('span',name));$('#k').append(x)}
const S=[['token_sensitivity','トークン感度指数','指数点'],['token_raw','トークンraw指数','指数点'],['h100_offer','H100 SXM 提示価格','USD/GPU-hour','h100_regime'],['a100_offer','A100 SXM4 提示価格','USD/GPU-hour','a100_regime'],['hashrate_eh_s','BTC hash','EH/s'],['btc_usd','BTC価格','USD/BTC'],['h100_stock','H100観測台数','市場掲載台数','h100_regime'],['a100_stock','A100観測台数','市場掲載台数','a100_regime']];
S.forEach((s,i)=>{let o=mk('option',s[1]);o.value=i;$('#series').append(o)});function plot(){const [key,title,unit,reg]=S[+$('#series').value],a=D.levels,vs=a.filter(x=>x[key]!==''&&Number.isFinite(+x[key])).map(x=>+x[key]);if(!vs.length){$('#chart').textContent='No observations';return}let lo=Math.min(...vs),hi=Math.max(...vs);if(lo===hi){lo-=1;hi+=1}const X=i=>64+i/(a.length-1)*710,Y=v=>208-(v-lo)/(hi-lo)*174;let path='',prev=null;for(let i=0;i<a.length;i++){let r=a[i];if(r[key]===''||!Number.isFinite(+r[key])){prev=null;continue}let connect=prev&&(!reg||r[reg]===prev[reg]);path+=(connect?' L':' M')+X(i).toFixed(2)+' '+Y(+r[key]).toFixed(2);prev=r}let grid='';for(let i=0;i<5;i++){let v=lo+i*(hi-lo)/4,y=Y(v);grid+='<line x1="64" x2="774" y1="'+y+'" y2="'+y+'" stroke="#d6dee7"/><text x="56" y="'+(y+4)+'" text-anchor="end" font-size="11">'+v.toFixed(2)+'</text>'}$('#chart').innerHTML='<svg viewBox="0 0 800 242" role="img" aria-label="'+title+'">'+grid+'<path d="'+path+'" fill="none" stroke="#166c87" stroke-width="2"/><text x="64" y="230" font-size="11">'+a[0].week_ending+'</text><text x="774" y="230" text-anchor="end" font-size="11">'+a.at(-1).week_ending+'</text></svg>';$('#unit').textContent=unit+'。欠測・GPU取得区間の境界は線を切断。異なる単位は合成しない。'}$('#series').onchange=plot;plot();
for(const r of [...new Set(D.events.map(x=>x.broad_role))].sort()){let o=mk('option',r);o.value=r;$('#role').append(o)}
const num=v=>v===''?'—':(Number(v)>0?'+':'')+Number(v).toFixed(2);function show(){let q=$('#search').value.toLowerCase(),role=$('#role').value,rs=D.events.filter(r=>(!role||r.broad_role===role)&&(r.model_family+' '+r.organization).toLowerCase().includes(q));$('#count').textContent=rs.length+' / '+D.events.length+' 件';let b=$('#rows');b.replaceChildren();for(let r of rs){let tr=mk('tr','');let a=mk('td',r.event_date),m=mk('td',''),l=mk('a',r.organization+' / '+r.model_family);if(/^https?:\\/\\//.test(r.source_url)){l.href=r.source_url;l.rel='noopener noreferrer';l.target='_blank'}m.append(l);tr.append(a,m);for(const k of ['token_sensitivity_h4_pct','h100_sxm_rented_offer_h4_pct','a100_sxm4_rented_offer_h4_pct','hashrate_h4_pct']){let t=mk('td',num(r[k]));tr.append(t)}tr.append(mk('td',r.attribution_gate));b.append(tr)}}$('#search').oninput=show;$('#role').onchange=show;show();
</script></html>"""
    # In source string the two backslashes are JavaScript regexp escaping in emitted HTML.
    txt(f"{BASE}43/dashboard.html",dashboard+"\n")
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--check",action="store_true");a=ap.parse_args()
    s,*rest=build();render(s,*rest)
    m=dict(checkpoint=43,design_commit="00f7711242ef9815a58a92b8a57a42c840d4a343",input_hashes=INPUTS,outputs=[dict(path=p,bytes=len(b),sha256=hashlib.sha256(b).hexdigest()) for p,b in sorted(GENERATED.items())])
    txt(f"{BASE}43/manifest.json",json.dumps(m,indent=2)+"\n")
    for p,b in GENERATED.items():
        t=ROOT/p
        if a.check: assert t.read_bytes()==b,p
        else:t.parent.mkdir(parents=True,exist_ok=True);t.write_bytes(b)
    print(json.dumps({k:v for k,v in s.items() if k not in ("primary","primary_contrasts","era_contrasts")},indent=2,ensure_ascii=False))
if __name__=="__main__":main()
