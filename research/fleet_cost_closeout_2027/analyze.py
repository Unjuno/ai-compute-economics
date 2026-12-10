"""CP69 finite fleet/routing scenarios. CP68 synthetic service rules, not deployment.
No real autoscaler, API latency measurements, or claims of equivalent quality."""
import argparse, base64, bisect, collections, gzip, hashlib, heapq, importlib.util, json, math
from pathlib import Path

CP68_SOURCE="eff0759b27ef81479b1c93896d62c4a1aa752dc5"
CP68_SUMMARY="90f07b80fddb7db1e5c2478ebe950bb8805bb20a"
CP68_PAYLOAD="a69e8f898da861990d1f3fa6c253cef735ecac22"
SLOS=("interactive","relaxed")
ALPHAS=(100,99,95)
CAPS=(10,50)
FLEETS=(1,2,4)
COOLDOWN=60.
THRESHOLDS=(10,40)
# Each policy specifies kind, fleet (initial fixed count), cap, reactive threshold.
POLICIES=(("api_only",0,0,0),)+tuple((d,n,c,0) for d in ("fixed_queue","fixed_hybrid") for n in FLEETS for c in CAPS)+tuple(("reactive_hybrid",1,50,t) for t in THRESHOLDS)
EPS=1e-8
def need(x,m):
    if not x:raise ValueError(m)
def pin(p,h):
    b=Path(p).read_bytes();need(hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()==h,"input pin "+str(p));return b
def load(source,summary,payload):
    pin(source,CP68_SOURCE);s=json.loads(pin(summary,CP68_SUMMARY))
    raw=gzip.decompress(base64.b64decode(pin(payload,CP68_PAYLOAD)))
    need(hashlib.sha256(raw).hexdigest()==s["result_sha256"] and len(raw)==s["result_bytes"],"CP68 payload")
    full=json.loads(raw);need(full["checkpoint"]==s["checkpoint"]=="68","checkpoint")
    spec=importlib.util.spec_from_file_location("cp68_pinned",source);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod,full
class Replica:
    """Independent CP68-style virtual-work replica, capped admission, no queue.
    Reactive replica can cold boot and shut down after idle cooldown."""
    def __init__(self,cap,ts,ft,slo,startup,burn,always):
        self.cap=cap;self.ts=ts;self.ft=ft;self.slo=slo;self.startup=startup;self.burn=burn;self.always=always
        self.t=0.;self.v=0.;self.state="ready" if always else "off";self.since=-startup if always else None
        self.ready_at=0.;self.idle_at=0.;self.paid=0.;self.boot_paid=0.;self.launches=1 if always else 0
        self.h=[];self.jobs={};self.good=[0]*len(slo);self.n=0;self.nm=0;self.done=0;self.done_m=0
    def launch(self):
        need(self.state=="off" and not self.jobs,"launch state");self.state="boot";self.since=self.t
        self.ready_at=self.t+self.startup;self.launches+=1
    def stop(self):
        need(self.state!="off" and not self.jobs,"stop state")
        self.paid+=self.t-self.since
        self.boot_paid+=min(self.startup,self.t-self.since)
        self.state="off";self.since=None;self.h=[]
    def next_work(self):
        need(self.h and self.jobs,"work event")
        return self.t+max(0.,self.h[0][0]-self.v)*self.ts[len(self.jobs)]
    def advance(self,end):
        need(end>=self.t-EPS,"time order")
        while self.t<end-EPS:
            if self.state=="off":self.t=end;break
            if self.state=="boot":
                if self.ready_at>end:self.t=end;break
                self.t=self.ready_at;self.state="ready";self.idle_at=self.t;continue
            if not self.jobs:
                if not self.always and self.idle_at+COOLDOWN<=end:
                    self.t=self.idle_at+COOLDOWN;self.stop();continue
                self.t=end;break
            target=self.next_work();nt=min(end,target)
            self.v+=(nt-self.t)/self.ts[len(self.jobs)];self.t=nt
            if target<=end:
                while self.h and self.h[0][0]<=self.v+1e-10:
                    _,kind,k=heapq.heappop(self.h);j=self.jobs[k]
                    if kind==0:j[1]=self.t
                    else:
                        a,first=j;need(first is not None and a<=first+EPS and first<=self.t+EPS,"latency")
                        self.done+=1
                        if a>=self.burn:
                            self.done_m+=1
                            for i,(x,y) in enumerate(self.slo):self.good[i]+=int(first-a<=x and self.t-a<=y)
                        del self.jobs[k]
                if not self.jobs:self.idle_at=self.t
        if self.t<end:self.t=end
    def admit(self,k,a):
        need(self.state=="ready" and len(self.jobs)<self.cap and abs(self.t-a)<EPS,"admission")
        n=len(self.jobs)+1;self.jobs[k]=[a,None];self.n+=1;self.nm+=int(a>=self.burn)
        heapq.heappush(self.h,(self.v+self.ft[n]/self.ts[n],0,k));heapq.heappush(self.h,(self.v+1.,1,k))
    def finish(self,end):
        self.advance(end)
        while self.jobs:self.advance(max(self.t+1e-7,self.next_work()))
        if self.state!="off":self.stop()
        need(self.done==self.n and self.done_m==self.nm and not self.h,"drain")
        need(0<=self.boot_paid<=self.paid and self.good==sorted(self.good),"replica accounting")
        return [self.n,self.nm,*self.good,self.paid,self.launches,self.boot_paid]
def calc_policy(mod,A,policy,ts,ft,slo,S):
    d,n,c,tr=policy;nm=sum(a>=mod.BURN for a in A)
    need(d in ("fixed_hybrid","reactive_hybrid"),"hybrid policy")
    reps=[Replica(c,ts,ft,slo,S,mod.BURN,True) for _ in range(n)]
    if d=="reactive_hybrid":reps.append(Replica(c,ts,ft,slo,S,mod.BURN,False))
    for i,a in enumerate(A):
        for r in reps:r.advance(a)
        if d=="reactive_hybrid" and reps[1].state=="off" and len(reps[0].jobs)>=tr:reps[1].launch()
        eligible=[(len(r.jobs),i,r) for i,r in enumerate(reps) if r.state=="ready" and len(r.jobs)<r.cap]
        if eligible:min(eligible,key=lambda x:x[:2])[2].admit(i,a)
    rs=[r.finish(mod.END) for r in reps];local=sum(r[0] for r in rs);lm=sum(r[1] for r in rs)
    good=[sum(r[2+j] for r in rs) for j in range(len(slo))]
    paid=sum(r[2+len(slo)] for r in rs);launches=sum(r[3+len(slo)] for r in rs);boot=sum(r[4+len(slo)] for r in rs)
    need(0<=local<=len(A) and 0<=lm<=nm and good==sorted(good) and all(g<=lm for g in good),"routing conservation")
    return [len(A),nm,lm,*good,local,len(A)-local,nm-lm,round(paid,8),launches,round(boot,8)]
def api_only(A,nm):
    return [len(A),nm,0,0,0,0,len(A),nm,0.,0,0.]
def score(run,j,alpha,price,g):
    n=run[1];local=run[3+j];remote=run[7]
    good=local+(alpha*remote)//100
    cost=run[8]*g/3600+run[6]*price
    return good,good/n if n else 0.,1000*cost/good if good else None
def eval_runs(rs,j,alpha,price,g,minimum,target):
    q=[score(r,j,alpha,price,g) for r in rs];n=sum(r[1] for r in rs);good=sum(x[0] for x in q)
    vals=[x[2] for x in q];worst=max(vals) if all(x is not None for x in vals) else None
    return [n,good,good/n if n else None,min(x[1] for x in q),worst,all(r[1]>=minimum and x[1]>=target for r,x in zip(rs,q)),
            sum(r[7] for r in rs),sum(r[8] for r in rs),sum(r[9] for r in rs)]
def main():
    p=argparse.ArgumentParser();p.add_argument("--cp68-source",type=Path,required=True);p.add_argument("--cp68-summary",type=Path,required=True);p.add_argument("--cp68-payload",type=Path,required=True);p.add_argument("--output",type=Path,required=True);x=p.parse_args()
    mod,cp=load(x.cp68_source,x.cp68_summary,x.cp68_payload)
    a=cp["analysis"];S=a["startup_seconds_conservative"]["vllm"];g=cp["source_hourly_price"];need(S==39.6 and g==3.49,"source price/startup")
    tar=[{"label":r["label"],"usd_per_request":(917.2*r["input"]+256*r["output"])/1e6} for r in cp["july_named_tariffs"]]
    slo_all=[tuple(z/1000 for z in cp["slo_ms"][name]) for name in a["slo_names"]]
    slo=[tuple(z/1000 for z in cp["slo_ms"][name]) for name in SLOS]
    # CP68 fluid requires its four nested SLOs and fixed output schema.
    anchor={int(k):v for k,v in a["anchors"]["vllm"].items()}
    traces={(r[0],r[1],r[2]):r for r in a["arrival_trace_receipts"]}
    baseline={tuple(r[:7]):r for r in a["scenarios"]}
    rows=[];opts=[];matched=0
    for rate in mod.LOADS:
        for pat in mod.PATTERNS:
            A={}
            for seed in mod.SEEDS:
                ar=mod.arrivals(rate,pat,seed);tr=traces[rate,pat,seed]
                need(len(ar)==tr[3] and sum(t>=mod.BURN for t in ar)==tr[4] and hashlib.sha256(json.dumps(ar,separators=(",",":"),allow_nan=False).encode()).hexdigest()==tr[5],"trace pin");A[seed]=ar
            for kind in mod.CURVES:
                ts,ft=mod.table(anchor,kind);block=[]
                for policy in POLICIES:
                    d,n,c,t=policy
                    rs=[]
                    for i,seed in enumerate(mod.SEEDS):
                        ar=A[seed];nm=sum(t0>=mod.BURN for t0 in ar)
                        if d=="api_only":v=api_only(ar,nm)
                        elif d=="fixed_queue":
                            # Round-robin dispatch, independent replicas; full
                            # four-SLO CP68 return retained only for validation.
                            z=[mod.fluid(ar[k::n],c,ts,ft,slo_all) for k in range(n)]
                            if n==1:
                                old=baseline[rate,pat,kind,"vllm","fluid",c,0.][-1][i]
                                need(z[0]==old,"one-GPU baseline exact match");matched+=1
                            v=[len(ar),nm,nm,sum(q[2] for q in z),sum(q[3] for q in z),len(ar),0,0,round(sum(q[5]+S for q in z),8),n,round(n*S,8)]
                        else:v=calc_policy(mod,ar,policy,ts,ft,slo,S)
                        need(len(v)==11 and v[0]==len(ar) and v[1]==nm and v[5]+v[6]==v[0] and v[2]+v[7]==v[1] and 0<=v[3]<=v[4]<=v[2],"run conservation")
                        rs.append(v)
                    row=[rate,pat,kind,*policy,round(n*c/ts[c],12) if c else None,rs]
                    idx=len(rows);rows.append(row);block.append((idx,row))
                for j,name in enumerate(SLOS):
                    for alpha in ALPHAS:
                        for t in tar:
                            candidates=[]
                            for idx,row in block:
                                if row[3]=="fixed_queue" and rate>=row[7]:continue
                                z=eval_runs(row[-1][:4],j,alpha,t["usd_per_request"],g,mod.MIN_N,mod.TARGET)
                                if z[5]:candidates.append((z[4],idx,z))
                            if candidates:
                                cost,idx,z=min(candidates,key=lambda q:q[:2])
                                test=eval_runs(rows[idx][-1][4:],j,alpha,t["usd_per_request"],g,mod.MIN_N,mod.TARGET)
                                opts.append([rate,pat,kind,name,alpha,t["label"],idx,z,test])
                            else:opts.append([rate,pat,kind,name,alpha,t["label"],None,None,None])
    result={"schema_version":1,"checkpoint":"69","scope":"Final synthetic fleet sizing and same-model overflow tariff sensitivity. Not validated production autoscaling, API SLO or actual costs.",
        "inputs":{"cp68_source_blob":CP68_SOURCE,"cp68_summary_blob":CP68_SUMMARY,"cp68_encoded_blob":CP68_PAYLOAD,"cp68_raw_sha256":hashlib.sha256(json.dumps(cp,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()+b"\n").hexdigest()},
        "seeds":list(mod.SEEDS),"tune":list(mod.SEEDS[:4]),"test":list(mod.SEEDS[4:]),"loads":list(mod.LOADS),"patterns":list(mod.PATTERNS),"curves":list(mod.CURVES),"burn_seconds":mod.BURN,"measure_seconds":mod.HORIZON,
        "startup_seconds":S,"cooldown_seconds":COOLDOWN,"hourly_gpu_rate":g,"assumed_api_joint_compliance_pct":list(ALPHAS),"target":mod.TARGET,"min_n":mod.MIN_N,"slos":{k:cp["slo_ms"][k] for k in SLOS},"tariffs":tar,
        "policies":[list(p) for p in POLICIES],"trace_count":len(traces),"one_gpu_cp68_exact_matches":matched,
        "scenario_columns":["rate","pattern","curve","policy","initial_gpus","cap","reactive_threshold","initial_full_capacity_req_s","runs"],
        "run_columns":["arrivals_all","arrivals_measured","local_measured","good_local_interactive","good_local_relaxed","local_all","remote_all","remote_measured","gpu_paid_seconds","launch_count","gpu_boot_paid_seconds"],
        "optimization_columns":["rate","pattern","curve","slo","api_assumed_pct","api_label","chosen_row","tune_metrics","test_metrics"],
        "metric_columns":["n","good","pooled_fraction","min_seed_fraction","max_seed_cost_usd_per_1000_good","pass_all_seeds","remote_measured","paid_gpu_seconds","launch_count"],
        "scenarios":rows,"optimization":opts,
        "limits":["CP68 synthetic arrivals and hypothetical deterministic fluid service; no new observed hardware, arrival, API or billing data","Fixed fleets are always-on independent replicas with round-robin assignment or least-active capped local admission; no measured multi-GPU topology or capacity scaling","Reactive extra replica uses observed worst startup 39.6s as assumed delay, 60s idle cooldown, ideal per-second billing/cancellation, no warmup or launch failures","Remote requests assume same 917.2 input and 256 output native tokens and no discounts; measured compliance unavailable; floor(alpha*remote_n) is assumed lower count, not an inferred guarantee","Only same-model tariff scenarios, not quality-equivalent cross-model routing","Charge burn-in and full per-replica drain plus startup to measurement-window good requests; API charge all overflow; omit other costs; synthetic selection/holdout not future generalization","Analyst-selected policy grid and alpha sensitivity, not preregistration"]}
    # Exact match to the previously verified CP68 raw bytes is checked in load().
    x.output.write_text(json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False,ensure_ascii=False)+"\n")
if __name__=="__main__":main()
