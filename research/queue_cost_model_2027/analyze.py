"""CP68: queue/cost scenarios with capacity anchors from CP67.
Not a calibrated production simulator. Two explicitly hypothetical service
disciplines and timing curves; common arrivals; disjoint tuning/test seeds."""
import argparse, bisect, collections, hashlib, heapq, json, math, random, statistics
from pathlib import Path

CP67_BLOB="38ca0add943dbddf04dd07518fb9f20ad2a22d12"
ENGINES=("sglang","vllm")
LOADS=(.1,.5,2.,5.,10.,16.)
CAPS=(1,10,50)
WAIT=(0.,.05,.2)
PATTERNS=("poisson","periodic_burst")
CURVES=("capacity","tail_padded")
SEEDS=tuple(range(6801,6809))
BURN=60.
HORIZON=480.
END=BURN+HORIZON
MIN_N=20
TARGET=.98
EPS=1e-8
POLICIES=tuple((e,d,c,w) for e in ENGINES for d in ("bulk","fluid") for c in CAPS for w in ((0.,) if d=="fluid" or c==1 else WAIT))
def need(x,msg):
    if not x:raise ValueError(msg)
def read(p):
    b=p.read_bytes()
    need(hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()==CP67_BLOB,"CP67 pin")
    d=json.loads(b);need(d["checkpoint"]=="67","checkpoint")
    return d
def curves(d):
    cells={(r["engine"],r["concurrency"]):r for r in d["analysis"]["cells"]}
    out={}
    for e in ENGINES:
        out[e]={}
        for n in CAPS:
            c=cells[e,n];need(c["pair_comparable"],"paired")
            runs=c["runs"];need(all(r["completed_requests"]==200 and r["output_tokens"]==51200 for r in runs),"support")
            # Slowest of the two closed-loop runs; mean nominal residence
            # n/mu is a capacity-derived surrogate, not measured batch duration.
            s=n*max(r["wall_clock_s"]/r["completed_requests"] for r in runs)
            tt=max(r["ttft_p99_ms"] for r in runs)/1000.
            tail=max(r["latency_p99_ms"] for r in runs)/1000.
            out[e][n]={"capacity_time":s,"p99_ttft":tt,"p99_e2e":tail}
    return out
def table(anchors,kind):
    # interpolate hypothetical full-batch duration, not observed partial batches.
    times=[0.]*51;first=[0.]*51
    for n in range(1,51):
        lo,hi=(1,10) if n<=10 else (10,50)
        w=(n-lo)/(hi-lo)
        def val(field):return (1-w)*anchors[lo][field]+w*anchors[hi][field]
        s=val("capacity_time")
        if kind=="tail_padded":s=max(s,val("p99_e2e"))
        times[n]=s;first[n]=min(s,val("p99_ttft"))
    need(all(times[i]>0 and 0<=first[i]<=times[i] for i in range(1,51)),"positive service")
    return times,first
def arrivals(rate,pattern,seed):
    rng=random.Random(seed)
    out=[]
    # 10s low/high alternation, random phase uniform over full 20s period;
    # each period has mean intensity rate. Generate independent Poisson
    # increments within intensity segments. 540s includes 27 full periods.
    if pattern=="poisson":segments=[(0.,END,rate)]
    else:
        phase=rng.uniform(0.,20.);t=0.;segments=[]
        while t<END-1e-12:
            pos=(t+phase)%20
            # robustly choose exact next phase boundary by indexing time.
            idx=math.floor((t+phase+1e-10)/10.)
            hi=min(END,(idx+1)*10.-phase)
            need(hi>t,"burst segment")
            segments.append((t,hi,rate*(.2 if idx%2==0 else 1.8)));t=hi
    for l,r,x in segments:
        t=l+rng.expovariate(x)
        while t<r:
            out.append(t);t+=rng.expovariate(x)
    need(all(x<y for x,y in zip(out,out[1:])) and all(0<=x<END for x in out),"arrival order")
    return out
def percentile(xs,p):
    return sorted(xs)[max(0,math.ceil(len(xs)*p)-1)] if xs else None
def record(a,started,first,done,stats,slo):
    if a<BURN:return
    need(a<=started+EPS and started<=first+EPS and first<=done+EPS,"time order")
    x=max(0.,first-a);y=max(0.,done-a);w=max(0.,started-a)
    stats["ttft"].append(x);stats["e2e"].append(y);stats["queue"].append(w)
    for j,lim in enumerate(slo):
        if x<=lim[0] and y<=lim[1]:stats["good"][j]+=1
def bulk(A,cap,wait,ts,ft,slo):
    i=0;t=0.;busy=0.;nb=0;stats={"ttft":[],"e2e":[],"queue":[],"good":[0]*len(slo)};maxq=0
    while i<len(A):
        t=max(t,A[i])
        # A full batch is eligible once cap requests have arrived. Otherwise
        # oldest arrival's timer (not service start) limits batching delay.
        full=A[i+cap-1] if i+cap<=len(A) else math.inf
        start=max(t,min(A[i]+wait,full))
        j=min(i+cap,bisect.bisect_right(A,start,i))
        need(j>i,"nonempty batch")
        n=j-i;done=start+ts[n];first=start+ft[n];busy+=ts[n];nb+=1
        maxq=max(maxq,bisect.bisect_right(A,start,i)-i)
        for x in A[i:j]:record(x,start,first,done,stats,slo)
        i=j;t=done
    return finish(A,t,busy,nb,maxq,stats)
def fluid(A,cap,ts,ft,slo):
    # Idealized processor sharing, one unit of work per request.
    # Active count n sets total processing capacity n/ts[n].
    # Virtual per-job progress integrates 1/ts[n]; two events per request.
    # TTFT is a hypothetical fraction of its work, fixed on admission
    # using the current concurrency anchor, not a real prefill simulation.
    h=[];q=collections.deque();i=0;t=0.;v=0.;active=0;busy=0.;admissions=0;maxq=0
    stats={"ttft":[],"e2e":[],"queue":[],"good":[0]*len(slo)}
    starts={};firsts={}
    def admit(k):
        nonlocal active,admissions
        active+=1;admissions+=1;starts[k]=t
        frac=ft[active]/ts[active]
        heapq.heappush(h,(v+frac,0,k))
        heapq.heappush(h,(v+1.,1,k))
    while i<len(A) or h or q:
        if not active and q:raise ValueError("unserved queue")
        na=A[i] if i<len(A) else math.inf
        ev=t+(max(0.,h[0][0]-v)*ts[active]) if h else math.inf
        nt=min(na,ev);need(nt>=t-EPS and math.isfinite(nt),"event clock")
        if active:
            busy+=nt-t;v+=(nt-t)/ts[active]
        t=nt
        # Handle completed work before admissions at coincident event times.
        if h and ev<=na:
            while h and h[0][0]<=v+1e-10:
                target,kind,k=heapq.heappop(h)
                if kind==0:firsts[k]=t
                else:
                    need(k in firsts and k in starts,"first before completion")
                    record(A[k],starts.pop(k),firsts.pop(k),t,stats,slo);active-=1
            while q and active<cap:admit(q.popleft())
        else:
            if active<cap:admit(i)
            else:q.append(i);maxq=max(maxq,len(q))
            i+=1
    need(not starts and not firsts and active==0 and admissions==len(A),"fluid drain")
    return finish(A,t,busy,admissions,maxq,stats)
def finish(A,t,busy,events,maxq,stats):
    n=len(A)-bisect.bisect_left(A,BURN)
    need(all(len(stats[k])==n for k in ("ttft","e2e","queue")),"request conservation")
    need(0<=busy<=max(END,t)+EPS and all(0<=k<=n for k in stats["good"]),"capacity accounting")
    need(all(x>=y for x,y in zip(stats["good"][1:],stats["good"][:-1])),"nested SLO")
    def rnd(x):return round(x,8) if x is not None else None
    return [n,*stats["good"],rnd(max(END,t)),rnd(busy),events,maxq,
      rnd(percentile(stats["ttft"],.99)),rnd(percentile(stats["e2e"],.99)),rnd(percentile(stats["queue"],.99))]
def select(rows,rate,pat,kind,sidx,seed_idx,price,startups,tariffs,require_capacity):
    candidates=[]
    for row in rows:
        if tuple(row[:3])!=(rate,pat,kind):continue
        _,_,_,e,d,cap,w,mu,runs=row
        if require_capacity and rate>=mu:continue
        ss=[runs[i] for i in seed_idx]
        if any(v[0]<MIN_N or v[1+sidx]/v[0]<TARGET for v in ss):continue
        # Charge startup and the full horizon (burn-in + measurement + drain)
        # to good measurement-window arrivals. No separately simulated warmup
        # or idle startup requests. One always-on paid GPU.
        cost=max(1000*price*(v[5]+startups[e])/3600/v[1+sidx] for v in ss)
        candidates.append((cost,e,d,cap,w,row))
    if not candidates:return None
    cost,e,d,cap,w,row=min(candidates,key=lambda x:x[:5])
    return {"policy":[e,d,cap,w],"tuning_upper_usd_per_1000_good":cost}
def eval_policy(row,sidx,indices,price,startups,tariffs):
    _,_,_,e,d,cap,w,mu,rs=row
    v=[rs[i] for i in indices];n=sum(z[0] for z in v);good=sum(z[1+sidx] for z in v)
    f=[z[1+sidx]/z[0] if z[0] else 0. for z in v]
    costs=[1000*price*(z[5]+startups[e])/3600/z[1+sidx] if z[1+sidx] else None for z in v]
    worst=max(costs) if all(x is not None for x in costs) else None
    return {"n":n,"good":good,"pooled_fraction":good/n if n else None,"minimum_seed_fraction":min(f),
       "all_seeds_98pct":all(z[0]>=MIN_N and p>=TARGET for z,p in zip(v,f)),
       "worst_usd_per_1000_good":worst,"api_labels_met_if_latency_eligible":[t["label"] for t in tariffs
       if worst is not None and all(z[0]>=MIN_N and p>=TARGET for z,p in zip(v,f)) and worst<=1000*(917.2*t["input"]+256*t["output"])/1e6]}
def run(d):
    anchor=curves(d);st={e:max(r["startup_s"] for c in d["analysis"]["cells"] if c["engine"]==e and c["pair_comparable"] for r in c["runs"]) for e in ENGINES}
    names=("strict","interactive","relaxed","batch_like")
    slo=[tuple(x/1000 for x in d["slo_ms"][s]) for s in names]
    trace={};receipts=[];rows=[]
    for rate in LOADS:
        for pat in PATTERNS:
            for seed in SEEDS:
                A=arrivals(rate,pat,seed);trace[rate,pat,seed]=A
                payload=json.dumps(A,separators=(",",":"),allow_nan=False).encode()
                receipts.append([rate,pat,seed,len(A),len(A)-bisect.bisect_left(A,BURN),hashlib.sha256(payload).hexdigest()])
            for kind in CURVES:
                for e,disc,cap,wait in POLICIES:
                    ts,ft=table(anchor[e],kind)
                    fn=bulk if disc=="bulk" else fluid
                    rr=[]
                    for seed in SEEDS:
                        A=trace[rate,pat,seed]
                        rr.append(fn(A,cap,wait,ts,ft,slo) if disc=="bulk" else fn(A,cap,ts,ft,slo))
                    rows.append([rate,pat,kind,e,disc,cap,wait,cap/ts[cap],rr])
    price=d["analysis"]["price_scenarios"]["source_hourly_rate"];tariffs=d["analysis"]["tariffs"];opt=[]
    index={tuple(r[:7]):r for r in rows}
    for rate in LOADS:
        for pat in PATTERNS:
            for kind in CURVES:
                for si,s in enumerate(names):
                    # One policy selected on seeds 6801-6804 only; evaluated
                    # unchanged on 6805-6808. No inference to real demand.
                    a=select(rows,rate,pat,kind,si,range(4),price,st,tariffs,True)
                    o={"rate":rate,"arrival":pat,"timing":kind,"slo":s,"selection":a}
                    if a:
                        row=index[(rate,pat,kind,*a["policy"])]
                        o["test"]=eval_policy(row,si,range(4,8),price,st,tariffs)
                    else:o["test"]=None
                    opt.append(o)
    return {"anchors":anchor,"startup_seconds_conservative":st,"slo_names":names,
      "trace_columns":["rate","pattern","seed","all_arrivals","measured_arrivals","sha256"],
      "arrival_trace_receipts":receipts,
      "scenario_columns":["rate","arrival_pattern","timing_curve","engine","discipline","cap","batch_wait_s","assumed_full_capacity_req_s","runs_in_seed_order"],
      "run_columns":["n","good_strict","good_interactive","good_relaxed","good_batch_like","paid_horizon_seconds_excluding_startup","busy_seconds","batches_or_admissions","max_queue_or_waiting_at_batch_start","synthetic_ttft_p99_s","synthetic_e2e_p99_s","synthetic_queue_p99_s"],
      "scenarios":rows,"tune_test":opt}
def selftest():
    ts=[0.]+[1. for _ in range(50)];ft=[0.]+[.1 for _ in range(50)];s=[(.2,1.1),(.3,2.),(.5,3.),(1.,4.)]
    a=[BURN+1,BURN+3];x=bulk(a,1,0.,ts,ft,s);y=fluid(a,1,ts,ft,s)
    need(x[:7]==y[:7] and x[-3:]==y[-3:],"single server")
    a=[BURN+1,BURN+1.25];x=bulk(a,1,0.,ts,ft,s);y=fluid(a,1,ts,ft,s)
    need(x[:7]==y[:7] and x[-3:]==y[-3:] and abs(x[-1]-.75)<EPS,"single server queue")
def main():
    p=argparse.ArgumentParser();p.add_argument("--cp67",type=Path,required=True);p.add_argument("--output",type=Path,required=True);x=p.parse_args()
    selftest();d=read(x.cp67)
    r={"schema_version":1,"checkpoint":"68","scope":"Synthetic arrival and service-discipline sensitivity anchored to closed-loop measured capacity; not a production queue or observed SLO/billing.",
      "cp67_git_blob":CP67_BLOB,"seeds":SEEDS,"tuning_seeds":SEEDS[:4],"test_seeds":SEEDS[4:],
      "load_req_s":LOADS,"burn_s":BURN,"measurement_s":HORIZON,"slo_ms":d["slo_ms"],"required_per_seed_fraction":TARGET,"min_arrivals_per_seed":MIN_N,
      "source_hourly_price":d["analysis"]["price_scenarios"]["source_hourly_rate"],"july_named_tariffs":d["analysis"]["tariffs"],
      "design":{"burst":"random phase, 10s alternating 0.2x and 1.8x intensity; same long-run mean",
      "bulk":"non-overlapping batches, timer oldest wait; duration linearly interpolated at 1/10/50",
      "fluid":"work-conserving capped PS; rate per active request 1/s(n); first-token work fraction fixed on admission",
      "capacity":"slower measured 200-request wall-clock anchor n*t/200, not real batch timing",
      "tail_padded":"max of nominal service time and interpolated maximum observed E2E p99; stress scenario, not bound",
      "selection":"minimum worst seed cost among all 4 tuning seeds >=98%, >=20 arrivals, mean lambda < full-capacity; lexicographic tie; holdout unchanged",
      "cost":"one GPU at reported $3.49/hour; pay full burn/measurement/drain horizon plus conservative source startup; no other charges; no early shutdown"},
      "limits":["Arrival processes synthetic, not real workload; rates/SLOs/seed counts analyst-selected",
        "Closed-loop concurrency is not batch size or production service-time distribution; two hypothetical disciplines and interpolation illustrate model uncertainty",
        "Deterministic timing proxies, p99 anchors are not random latency quantiles or future bounds; no cache or quality model",
        "Finite seed splits are scenario checks, not statistical calibration, no population confidence claim",
        "Historical API comparator assumes same average lengths and compliant output; no actual API SLO or billed cost",
        "No new market or GPU observations, causal effects, or prospective forecasts"],
      "analysis":run(d)}
    x.output.write_text(json.dumps(r,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n")
if __name__=="__main__":main()
