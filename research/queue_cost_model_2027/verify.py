"""CP68 independent saved-result verifier, including reference queue replay.
No external requests, dependencies or production-service claim."""
import argparse, base64, bisect, collections, gzip, hashlib, json, math, random, statistics
from pathlib import Path
def need(x,m):
    if not x:raise ValueError(m)
def eq(x,y,m,tol=1e-7):
    if x is None or y is None:need(x is y,m);return
    need(math.isclose(x,y,rel_tol=1e-8,abs_tol=tol),m)
def gt(b):return hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()
def trace(rate,pattern,seed,end):
    rng=random.Random(seed);out=[]
    if pattern=="poisson":intervals=[(0.,end,rate)]
    else:
        phase=rng.uniform(0,20)
        intervals=[(max(0.,j*10-phase),min(end,(j+1)*10-phase),rate*(.2 if j%2==0 else 1.8)) for j in range(math.floor(phase/10),math.ceil((end+phase)/10))]
    for a,b,v in intervals:
        t=a+rng.expovariate(v)
        while t<b:out.append(t);t+=rng.expovariate(v)
    return out
def timing(anchor,k,kind):
    l,h=(1,10) if k<=10 else (10,50)
    z=(k-l)/(h-l)
    def val(f):return (1-z)*anchor[str(l)][f]+z*anchor[str(h)][f]
    s=val("capacity_time")
    if kind=="tail_padded":s=max(s,val("p99_e2e"))
    return s,min(s,val("p99_ttft"))
def reference(A,cap,wait,kind,discipline,anchor,burn,end,slo):
    # Independent small direct implementation. Explicit per-request remaining
    # work, rather than the analyzer's virtual-time heap.
    times={i:timing(anchor,i,kind) for i in range(1,cap+1)}
    rec=[];busy=0.;events=0;maxq=0
    if discipline=="bulk":
        h=0;t=0.
        while h<len(A):
            oldest=A[h];full=A[h+cap-1] if h+cap<=len(A) else math.inf
            start=max(t,oldest,min(oldest+wait,full))
            j=h
            while j<len(A) and A[j]<=start:j+=1
            maxq=max(maxq,j-h)
            j=min(j,h+cap);s,f=times[j-h];t=start+s;busy+=s;events+=1
            rec.extend((a,start,start+f,t) for a in A[h:j]);h=j
    else:
        t=0.;i=0;queue=collections.deque();jobs={}
        def admit(j):
            nonlocal events
            s,f=times[len(jobs)+1]
            jobs[j]={"left":1.,"first_left":f/s,"first":None,"start":t}
            events+=1
        while i<len(A) or jobs or queue:
            nxt=A[i] if i<len(A) else math.inf
            if jobs:
                dur=times[len(jobs)][0]
                rem=min(min(z["left"],z["first_left"] if z["first"] is None else math.inf) for z in jobs.values())
                target=t+max(0.,rem)*dur
            else:target=math.inf
            nt=min(nxt,target);need(math.isfinite(nt),"reference clock")
            if jobs:
                dt=nt-t;busy+=dt;progress=dt/dur
                for z in jobs.values():
                    z["left"]-=progress
                    if z["first"] is None:z["first_left"]-=progress
            t=nt
            if target<=nxt:
                finished=[]
                for j,z in jobs.items():
                    if z["first"] is None and z["first_left"]<=1e-9:z["first"]=t
                    if z["left"]<=1e-9:
                        need(z["first"] is not None,"reference first")
                        rec.append((A[j],z["start"],z["first"],t));finished.append(j)
                for j in finished:del jobs[j]
                while queue and len(jobs)<cap:admit(queue.popleft())
            else:
                if len(jobs)<cap:admit(i)
                else:queue.append(i);maxq=max(maxq,len(queue))
                i+=1
    z=[(max(0.,first-a),max(0.,finish-a),max(0.,start-a)) for a,start,first,finish in rec if a>=burn]
    n=len(z);need(len(rec)==len(A),"reference drain")
    good=[sum(x<=a and y<=b for x,y,w in z) for a,b in slo]
    def p99(k):return sorted(v[k] for v in z)[math.ceil(.99*n)-1] if n else None
    return [n,*good,max(end,t),busy,events,maxq,p99(0),p99(1),p99(2)]
def main():
    p=argparse.ArgumentParser();here=Path(__file__).resolve().parent
    p.add_argument("--cp67",type=Path,default=here.parent/"slo_cost_frontier_2027"/"result.json")
    p.add_argument("--summary",type=Path,default=here/"summary.json")
    p.add_argument("--encoded",type=Path,default=here/"result.json.gz.b64");args=p.parse_args()
    summary=json.loads(args.summary.read_text())
    raw=gzip.decompress(base64.b64decode(b"".join(args.encoded.read_bytes().split()),validate=True))
    need(hashlib.sha256(raw).hexdigest()==summary["result_sha256"] and len(raw)==summary["result_bytes"],"payload pin")
    r=json.loads(raw);a=r["analysis"];b=args.cp67.read_bytes();need(gt(b)==r["cp67_git_blob"],"CP67 pin");cp=json.loads(b)
    for k,v in r.items():
        if k!="analysis":need(summary[k]==v,"summary metadata")
    for k,v in summary["analysis"].items():
        if k not in ("scenario_count","replicate_count","trace_count"):need(a[k]==v,"summary analysis")
    need(r["slo_ms"]==cp["slo_ms"] and r["july_named_tariffs"]==cp["analysis"]["tariffs"],"source definitions")
    eq(r["source_hourly_price"],cp["analysis"]["price_scenarios"]["source_hourly_rate"],"source price")
    seeds=r["seeds"];need(seeds==list(range(6801,6809)) and seeds[:4]==r["tuning_seeds"] and seeds[4:]==r["test_seeds"],"seed split")
    burn=r["burn_s"];end=burn+r["measurement_s"];rates=r["load_req_s"];names=a["slo_names"];slo=[tuple(z/1000 for z in r["slo_ms"][s]) for s in names]
    capset=(1,10,50);engines=("sglang","vllm")
    inputs={(c["engine"],c["concurrency"]):c for c in cp["analysis"]["cells"]}
    for e in engines:
        for n in capset:
            q=a["anchors"][e][str(n)];rs=inputs[e,n]["runs"]
            eq(q["capacity_time"],n*max(t["wall_clock_s"] for t in rs)/200,"anchor")
            eq(q["p99_ttft"],max(t["ttft_p99_ms"] for t in rs)/1000,"ttft")
            eq(q["p99_e2e"],max(t["latency_p99_ms"] for t in rs)/1000,"e2e")
        eq(a["startup_seconds_conservative"][e],max(t["startup_s"] for n in capset for t in inputs[e,n]["runs"]),"startup")
    traces={};counts={}
    for rate,pattern,seed,n,nm,sha in a["arrival_trace_receipts"]:
        A=trace(rate,pattern,seed,end);k=(rate,pattern,seed);need(k not in traces,"unique arrival trace")
        need(n==len(A) and nm==sum(t>=burn for t in A),"arrival counts")
        need(hashlib.sha256(json.dumps(A,separators=(",",":"),allow_nan=False).encode()).hexdigest()==sha,"arrival hash")
        traces[k]=A;counts[k]=nm
    need(len(traces)==summary["analysis"]["trace_count"]==96,"trace grid")
    rows=a["scenarios"];need(len(rows)==summary["analysis"]["scenario_count"]==480,"scenario count")
    expected={(rate,p,c,e,d,k,w) for rate in rates for p in ("poisson","periodic_burst") for c in ("capacity","tail_padded") for e in engines for d in ("bulk","fluid") for k in capset for w in ((0.,) if d=="fluid" or k==1 else (0.,.05,.2))}
    index={tuple(z[:7]):z for z in rows};need(set(index)==expected and len(index)==len(rows),"scenario identities")
    checks=0
    for z in rows:
        rate,p,c,e,d,k,w,mu,rs=z
        eq(mu,k/timing(a["anchors"][e],k,c)[0],"capacity")
        need(len(rs)==8,"replicates")
        for seed,v in zip(seeds,rs):
            n,*good=v[:5]
            need(n==counts[rate,p,seed] and all(isinstance(g,int) and 0<=g<=n for g in good) and good==sorted(good),"compliance support")
            need(v[5]>=end and 0<=v[6]<=v[5]+1e-6 and v[7]>=0 and v[8]>=0,"paid and busy")
            need(v[11]<=v[9]+1e-7 and v[9]<=v[10]+1e-7,"percentile order")
            checks+=1
    need(checks==summary["analysis"]["replicate_count"]==3840,"run count")
    price=r["source_hourly_price"];target=r["required_per_seed_fraction"];minimum=r["min_arrivals_per_seed"];start=a["startup_seconds_conservative"]
    def eligible(rs,j):return all(v[0]>=minimum and v[j]/v[0]>=target for v in rs)
    def costs(rs,e,j):
        return max(1000*price*(v[5]+start[e])/(3600*v[j]) for v in rs) if all(v[j]>0 for v in rs) else None
    def evaluate(rs,e,j):
        n=sum(v[0] for v in rs);g=sum(v[j] for v in rs);f=min(v[j]/v[0] if v[0] else 0 for v in rs);c=costs(rs,e,j);ok=eligible(rs,j)
        return {"n":n,"good":g,"pooled_fraction":g/n if n else None,"minimum_seed_fraction":f,"all_seeds_98pct":ok,"worst_usd_per_1000_good":c,"api_labels_met_if_latency_eligible":[t["label"] for t in r["july_named_tariffs"] if ok and c is not None and c<=.001*(917.2*t["input"]+256*t["output"])]}
    seen=set()
    for o in a["tune_test"]:
        rate,p,c,s=o["rate"],o["arrival"],o["timing"],o["slo"];q=(rate,p,c,s);need(q not in seen,"unique selection");seen.add(q)
        j=names.index(s)+1
        candidates=[(costs(z[-1][:4],z[3],j),*z[3:7],z) for z in rows if z[:3]==[rate,p,c] and rate<z[7] and eligible(z[-1][:4],j)]
        if not candidates:need(o["selection"] is None and o["test"] is None,"no selection")
        else:
            best=min(candidates,key=lambda x:x[:5]);cost,e,d,k,w,z=best
            need(o["selection"]["policy"]==[e,d,k,w],"selection objective");eq(o["selection"]["tuning_upper_usd_per_1000_good"],cost,"tuning cost")
            exp=evaluate(z[-1][4:],e,j)
            for k,v in exp.items():
                u=o["test"][k]
                if isinstance(v,float):eq(u,v,"test "+k)
                else:need(u==v,"test "+k)
        checks+=1
    need(len(seen)==96,"selection grid")
    # Select reference comparisons by fixed coordinates, independent of results.
    # Full original traces, not regenerated shorter surrogates.
    refs=0
    for rate in (.1,.5,2.):
        for p in ("poisson","periodic_burst"):
            for c in ("capacity","tail_padded"):
                for e in engines:
                    for d,k,w in (("bulk",1,0.),("bulk",10,.2),("fluid",10,0.),("fluid",50,0.)):
                        z=index[rate,p,c,e,d,k,w];seed=seeds[4];ex=reference(traces[rate,p,seed],k,w,c,d,a["anchors"][e],burn,end,slo)
                        v=z[-1][4]
                        need(ex[:5]==v[:5] and ex[7:9]==v[7:9],"independent reference counts")
                        for j in (5,6,9,10,11):eq(ex[j],v[j],"independent reference timing",tol=2e-6)
                        refs+=1
    print(f"PASS CP68: {checks} saved run/selection checks, 96 regenerated arrival hashes, {refs} independent explicit-queue reference replays.")
if __name__=="__main__":main()
