"""CP69 independent accounting, policy selection and explicit-work reference checks."""
import argparse,base64,collections,gzip,hashlib,json,math,random
from pathlib import Path

def need(x,m):
    if not x:raise ValueError(m)
def eq(a,b,m,eps=1e-7):
    if a is None or b is None:need(a is b,m);return
    need(math.isclose(a,b,abs_tol=eps,rel_tol=1e-9),m)
def blob(b):return hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()
def decode(p):return gzip.decompress(base64.b64decode(Path(p).read_bytes()))
def trace(rate,pat,seed,end):
    rng=random.Random(seed)
    if pat=="poisson":segs=[(0.,end,rate)]
    else:
        phase=rng.uniform(0,20);segs=[(max(0.,j*10-phase),min(end,(j+1)*10-phase),rate*(.2 if j%2==0 else 1.8)) for j in range(math.floor(phase/10),math.ceil((end+phase)/10))]
    out=[]
    for a,b,q in segs:
        t=a+rng.expovariate(q)
        while t<b:out.append(t);t+=rng.expovariate(q)
    return out
def timing(a,k,kind):
    lo,hi=(1,10) if k<=10 else (10,50);w=(k-lo)/(hi-lo)
    def get(f):return (1-w)*a[str(lo)][f]+w*a[str(hi)][f]
    s=get("capacity_time")
    if kind=="tail_padded":s=max(s,get("p99_e2e"))
    return s,min(s,get("p99_ttft"))
def hybrid_reference(A,policy,kind,anchor,slo,S,cool,burn,end):
    # Explicit remaining work, not the main analyzer's virtual-time heap.
    d,n,cap,tr=policy;times={k:timing(anchor,k,kind) for k in range(1,cap+1)}
    def replica(always):
        return {"always":always,"on":always,"ready":0.,"t":0.,"idle":0.,"since":-S if always else None,
            "work":[],"paid":0.,"boot":0.,"launches":int(always),"local":0,"lm":0,"good":[0,0]}
    R=[replica(True) for _ in range(n)]
    if d=="reactive_hybrid":R.append(replica(False))
    def stop(r,t):
        r["paid"]+=t-r["since"];r["boot"]+=min(S,t-r["since"]);r["on"]=False;r["since"]=None
    def next_delta(r):
        return min(min(z[1],z[2] if z[3] is None else math.inf) for z in r["work"])*times[len(r["work"])][0]
    def update(r,t):
        while r["t"]<t-1e-8:
            a=r["t"]
            if not r["on"]:r["t"]=t;break
            if a<r["ready"]:
                r["t"]=min(t,r["ready"])
                if r["t"]==r["ready"]:r["idle"]=r["ready"]
                continue
            w=r["work"]
            if not w:
                off=r["idle"]+cool
                if not r["always"] and off<=t:stop(r,off);r["t"]=off
                else:r["t"]=t
                continue
            delta=next_delta(r);at=min(t,a+max(0.,delta));progress=(at-a)/times[len(w)][0]
            for z in w:
                z[1]-=progress
                if z[3] is None:z[2]-=progress
            r["t"]=at
            if a+max(0.,delta)<=t:
                remaining=[]
                for z in w:
                    if z[3] is None and z[2]<=1e-9:z[3]=at
                    if z[1]<=1e-9:
                        need(z[3] is not None,"reference first")
                        if z[0]>=burn:
                            for j,(x,y) in enumerate(slo):r["good"][j]+=int(z[3]-z[0]<=x and at-z[0]<=y)
                    else:remaining.append(z)
                r["work"]=remaining
                if not remaining:r["idle"]=at
        r["t"]=t
    for a in A:
        for r in R:update(r,a)
        if d=="reactive_hybrid" and not R[1]["on"] and len(R[0]["work"])>=tr:
            r=R[1];r["on"]=True;r["since"]=a;r["ready"]=a+S;r["launches"]+=1
        eligible=[(len(r["work"]),i) for i,r in enumerate(R) if r["on"] and r["ready"]<=a and len(r["work"])<cap]
        if eligible:
            _,i=min(eligible);r=R[i];s,f=times[len(r["work"])+1];r["work"].append([a,1.,f/s,None]);r["local"]+=1;r["lm"]+=int(a>=burn)
    for r in R:
        update(r,end)
        while r["work"]:update(r,r["t"]+max(1e-7,next_delta(r)))
        if r["on"]:stop(r,r["t"])
    nall=len(A);nm=sum(a>=burn for a in A);local=sum(r["local"] for r in R);lm=sum(r["lm"] for r in R)
    return [nall,nm,lm,*[sum(r["good"][j] for r in R) for j in range(2)],local,nall-local,nm-lm,sum(r["paid"] for r in R),sum(r["launches"] for r in R),sum(r["boot"] for r in R)]
def main():
    here=Path(__file__).resolve().parent;prior=here.parent/"queue_cost_model_2027"
    p=argparse.ArgumentParser();p.add_argument("--cp68-source",type=Path,default=prior/"analyze.py");p.add_argument("--cp68-summary",type=Path,default=prior/"summary.json");p.add_argument("--cp68-payload",type=Path,default=prior/"result.json.gz.b64");p.add_argument("--summary",type=Path,default=here/"summary.json");p.add_argument("--encoded",type=Path,default=here/"result.json.gz.b64");x=p.parse_args()
    s=json.loads(x.summary.read_text());raw=decode(x.encoded);need(len(raw)==s["raw_bytes"] and hashlib.sha256(raw).hexdigest()==s["raw_sha256"],"CP69 hash")
    r=json.loads(raw);need(r["checkpoint"]=="69","checkpoint")
    for k,v in r.items():
        if k not in ("scenarios","optimization"):need(s[k]==v,"summary field "+k)
    for key,path in (("cp68_source_blob",x.cp68_source),("cp68_summary_blob",x.cp68_summary),("cp68_encoded_blob",x.cp68_payload)):
        need(blob(path.read_bytes())==r["inputs"][key],"input pin "+key)
    cpraw=decode(x.cp68_payload);need(hashlib.sha256(cpraw).hexdigest()==r["inputs"]["cp68_raw_sha256"],"CP68 raw hash");cp=json.loads(cpraw)
    a=cp["analysis"];need(r["slos"]=={k:cp["slo_ms"][k] for k in ("interactive","relaxed")},"SLO source")
    eq(r["startup_seconds"],a["startup_seconds_conservative"]["vllm"],"startup");eq(r["hourly_gpu_rate"],cp["source_hourly_price"],"hourly")
    need(r["tariffs"]==[{"label":t["label"],"usd_per_request":(917.2*t["input"]+256*t["output"])/1e6} for t in cp["july_named_tariffs"]],"tariff pin")
    burn=r["burn_seconds"];end=burn+r["measure_seconds"];S=r["startup_seconds"];g=r["hourly_gpu_rate"];cool=r["cooldown_seconds"];anchor=a["anchors"]["vllm"]
    traces={}
    for rate,pat,seed,n,nm,h in a["arrival_trace_receipts"]:
        A=trace(rate,pat,seed,end);need(len(A)==n and sum(t>=burn for t in A)==nm,"trace counts")
        need(hashlib.sha256(json.dumps(A,separators=(",",":"),allow_nan=False).encode()).hexdigest()==h,"trace hash");traces[rate,pat,seed]=A
    need(len(traces)==r["trace_count"]==96,"trace grid")
    old={tuple(v[:7]):v for v in a["scenarios"]};rows=r["scenarios"];idx={tuple(v[:7]):v for v in rows}
    expected={(u,p,c,*k) for u in r["loads"] for p in r["patterns"] for c in r["curves"] for k in r["policies"]}
    need(len(idx)==len(rows)==s["scenario_count"]==360 and set(idx)==expected,"scenario grid")
    checks=match=0;blocks=collections.defaultdict(list)
    for rowid,v in enumerate(rows):
        u,p,c,d,n,k,threshold,mu,rs=v;blocks[u,p,c].append((rowid,v));need(len(rs)==8,"replicates")
        eq(mu,n*k/timing(anchor,k,c)[0] if k else None,"capacity")
        for i,(seed,z) in enumerate(zip(r["seeds"],rs)):
            A=traces[u,p,seed];N=len(A);M=sum(t>=burn for t in A)
            need(z[:2]==[N,M] and z[5]+z[6]==N and z[2]+z[7]==M and 0<=z[3]<=z[4]<=z[2],"conservation")
            need(z[2]<=z[5] and z[7]<=z[6] and 0<=z[10]<=z[8],"accounting")
            if d=="api_only":need(z==[N,M,0,0,0,0,N,M,0.,0,0.],"API only")
            elif d in ("fixed_queue","fixed_hybrid"):
                need(z[9]==n and z[8]>=n*(end+S)-1e-6,"fixed paid")
                eq(z[10],n*S,"fixed startup")
                if d=="fixed_queue":need(z[6:8]==[0,0],"no remote")
            else:
                need(z[9]>=1 and z[8]>=end+S-1e-6 and S<=z[10]<=z[9]*S+1e-6,"reactive paid")
            if d=="fixed_queue" and n==1:
                y=old[u,p,c,"vllm","fluid",k,0.][-1][i]
                need(z[3:5]==[y[2],y[3]],"CP68 compliance");eq(z[8],y[5]+S,"CP68 billing");match+=1
            checks+=1
    need(match==r["one_gpu_cp68_exact_matches"]==384,"baseline matches")
    tariffs={v["label"]:v["usd_per_request"] for v in r["tariffs"]}
    def evaluate(rs,j,alpha,price):
        n=sum(v[1] for v in rs);gs=[v[j]+(alpha*v[7])//100 for v in rs];f=[z/v[1] if v[1] else 0. for z,v in zip(gs,rs)]
        co=[1000*(v[8]*g/3600+v[6]*price)/z if z else None for z,v in zip(gs,rs)]
        return [n,sum(gs),sum(gs)/n if n else None,min(f),max(co) if all(v is not None for v in co) else None,
            all(v[1]>=r["min_n"] and p>=r["target"] for v,p in zip(rs,f)),sum(v[7] for v in rs),sum(v[8] for v in rs),sum(v[9] for v in rs)]
    opt=r["optimization"];need(len(opt)==s["optimization_count"]==1440,"selection count");seen=set();stats=collections.defaultdict(collections.Counter);pc=collections.defaultdict(collections.Counter)
    for z in opt:
        u,p,c,slo,alpha,label,i,tune,test=z;key=tuple(z[:6]);need(key not in seen,"selection identity");seen.add(key);j=3 if slo=="interactive" else 4
        candidates=[]
        for rid,v in blocks[u,p,c]:
            if v[3]=="fixed_queue" and u>=v[7]:continue
            e=evaluate(v[-1][:4],j,alpha,tariffs[label])
            if e[5]:candidates.append((e[4],rid,e))
        if not candidates:need(i is tune is test is None,"empty selection")
        else:
            cost,rid,e=min(candidates,key=lambda x:x[:2]);need(i==rid,"policy minimum")
            for q,h in ((tune,e),(test,evaluate(rows[i][-1][4:],j,alpha,tariffs[label]))):
                for x0,y0 in zip(q,h):
                    if isinstance(y0,float):eq(x0,y0,"metrics")
                    else:need(x0==y0,"metrics")
            stats[str(alpha)]["selected"]+=1;stats[str(alpha)]["heldout_pass"]+=int(test[5]);pc[str(alpha)][rows[i][3]]+=1
        checks+=1
    need(s["optimization_summary"]=={k:{**dict(v),"selected_policy_counts":dict(pc[k])} for k,v in stats.items()},"summary optimization")
    selected=[o[:6]+[rows[o[6]][3:7] if o[6] is not None else None,o[7],o[8]] for o in opt if o[3]=="relaxed" and o[2]=="capacity" and o[5]=="azure"]
    need(s["illustrative_high_price_relaxed_capacity"]==selected,"illustrative selection table")
    burst=[]
    for policy in r["policies"]:
        if policy[2]!=50 or policy[1]>2:continue
        v=idx[10.,"periodic_burst","capacity",*policy][-1][4:];n=sum(q[1] for q in v)
        burst.append({"policy":policy,"n":n,"local_relaxed_fraction":sum(q[4] for q in v)/n,"remote_fraction":sum(q[7] for q in v)/n,"mean_gpu_hours":sum(q[8] for q in v)/4/3600,"mean_launches":sum(q[9] for q in v)/4,"worst_relaxed_usd_per_1000_good_alpha95_high_price":evaluate(v,4,95,tariffs["azure"])[4],"min_relaxed_fraction_alpha95":evaluate(v,4,95,tariffs["azure"])[3]})
    need(len(burst)==len(s["burst10_policy_comparison"]),"burst report count")
    for v,w in zip(burst,s["burst10_policy_comparison"]):
        for k,h in v.items():
            if isinstance(h,float):eq(h,w[k],"burst report "+k)
            else:need(h==w[k],"burst report "+k)
    # Fixed reference coordinates, both curves and arrival patterns, one separate seed.
    # Check dynamic boot/cooldown and overflow independently of heap implementation.
    slo=[tuple(z/1000 for z in r["slos"][name]) for name in ("interactive","relaxed")]
    refs=0
    for u in (2.,10.):
        for p in r["patterns"]:
            for c in r["curves"]:
                for policy in (("fixed_hybrid",1,50,0),("fixed_hybrid",2,50,0),("reactive_hybrid",1,50,10),("reactive_hybrid",1,50,40)):
                    z=hybrid_reference(traces[u,p,6805],policy,c,anchor,slo,S,cool,burn,end);v=idx[u,p,c,*policy][-1][4]
                    need(z[:8]==v[:8] and z[9]==v[9],"reference counts")
                    eq(z[8],v[8],"reference paid",2e-6);eq(z[10],v[10],"reference startup",2e-6);refs+=1
    print(f"PASS CP69: {checks} run/selection checks, 96 trace hashes, {match} CP68 baseline links, {refs} explicit-work hybrid reference replays.")
if __name__=="__main__":main()
