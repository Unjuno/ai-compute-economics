"""Independent CP44 verification; does not import builder.
Checks exact hashes, panel support, classifications, rates, and optional raw-byte extraction.
Python 3.12 stdlib. No historical effective-date or invoice certification.
"""
import argparse,csv,collections as C,datetime as dt,decimal as dec,gzip,hashlib,io,json,re
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
D=dec.Decimal
def h(b):return hashlib.sha256(b).hexdigest()
def j(p):return json.loads(p.read_bytes())
def read(n):
    b=(HERE/n).read_bytes()
    return list(csv.DictReader(io.StringIO((gzip.decompress(b) if n.endswith(".gz") else b).decode())))
def dtz(s):return dt.datetime.fromisoformat(s.replace("Z","+00:00"))
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--cache",type=Path);a=ap.parse_args()
    man=j(HERE/"manifest.json")
    for n,d in man["inputs"].items():assert h((HERE/n).read_bytes())==d,n
    for o in man["outputs"]:
        b=(HERE/o["file"]).read_bytes();assert len(b)==o["bytes"] and h(b)==o["sha256"],o["file"]
    oldp=ROOT/"data/collection_29/repricing_evidence_29.csv.gz";assert h(oldp.read_bytes())==man["cp29_input_sha256"]
    r=j(HERE/"source_receipts.json");idx=j(HERE/"version_index.json");assert h((HERE/"version_index.json").read_bytes())==r["index_sha256"]
    vv=sorted(idx["versions"].items(),key=lambda v:v[1]["versionEffectiveBeginDate"])
    expected=[k for k,v in vv if v["versionEffectiveBeginDate"][:10]<="2026-11-29" and (not v["versionEffectiveEndDate"] or v["versionEffectiveEndDate"][:10]>"2024-06-02")]
    expected.append(idx["currentVersion"]);assert len(expected)==31
    p=json.loads(gzip.decompress((HERE/"rate_panel.json.gz").read_bytes()))
    versions=p["versions"];assert [x["version"] for x in versions]==expected==[x["version"] for x in r["selected"]]
    meta=p["metadata"];assert len(set(map(tuple,meta)))==len(meta)
    schema=p["schema"];metadata=[dict(zip(schema,x)) for x in meta];rows={}
    ver=read("versions.csv");assert len(ver)==31
    for v,rr,z in zip(versions,r["selected"],ver):
        assert v["status"]==rr["status"]=="captured"
        assert v["version"]==rr["version"]==z["version"]
        indexed=idx["versions"][v["version"]]
        assert v["valid_from"]==indexed["versionEffectiveBeginDate"]==rr["valid_from"] and v["valid_to_exclusive"]==indexed["versionEffectiveEndDate"]==rr["valid_to_exclusive"]
        assert z["publication_date"]==v["publication_date"]==rr["publication_date"]
        assert rr["url"]=="https://pricing.us-east-1.amazonaws.com"+indexed["offerVersionUrl"].replace("/index.json","/us-east-1/index.json")
        d={}
        for i,price,date in v["rows"]:
            m=metadata[i];k=(m["sku"],m["offer_term_code"],m["rate_code"])
            assert k not in d and D(price)>=0
            dtz(date);d[k]=(m,D(price),date)
        rows[v["version"]]=d
        assert int(z["usd_ondemand_rate_rows"])==len(d)
        assert int(z["positive_rates"])==sum(x[1]>0 for x in d.values())
        assert int(z["zero_rates"])==sum(x[1]==0 for x in d.values())
        assert int(z["term_date_equals_version_begin"])==sum(x[2]==v["valid_from"] for x in d.values())
        assert int(z["distinct_term_dates"])==len({x[2] for x in d.values()})
        assert abs(float(z["publication_delay_days"])-(dtz(v["publication_date"])-dtz(v["valid_from"])).total_seconds()/86400)<1e-10
        if a.cache:
            b=(a.cache/rr["filename"]).read_bytes();assert len(b)==rr["bytes"] and h(b)==rr["sha256"]
            doc=json.loads(b);raw={}
            for sku,ts in doc["terms"]["OnDemand"].items():
                product=doc["products"][sku]
                for t in ts.values():
                    for dim in t["priceDimensions"].values():
                        if "USD" not in dim["pricePerUnit"]:continue
                        key=(sku,t["offerTermCode"],dim["rateCode"]);assert key not in raw;raw[key]=(product,t,dim)
            assert set(raw)==set(d)
            for k,(product,t,dim) in raw.items():
                m,price,date=d[k];attrs=product["attributes"]
                payload=dict(productFamily=product.get("productFamily",""),attributes=attrs,termAttributes=t["termAttributes"],unit=dim["unit"],beginRange=dim["beginRange"],endRange=dim["endRange"],appliesTo=dim["appliesTo"])
                assert h(json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode())==m["non_description_metadata_sha256"]
                assert price==D(dim["pricePerUnit"]["USD"]) and date==t["effectiveDate"]
                desc=dim["description"];assert h(desc.encode())==m["description_sha256"]
                prefix,_,rest=desc.partition(" ")
                # Independently separate the leading dollar amount (only ASCII decimal, no grouping).
                valid=bool(re.fullmatch(r"\$[0-9]+(?:\.[0-9]+)?",prefix)) and D(prefix[1:])==price
                assert m["description_amount_removed_sha256_or_blank"]==(h((" "+rest).encode()) if valid else "")
                assert m["usage_type"]==attrs.get("usagetype","") and m["unit"]==dim["unit"]
    transitions=read("monthly_transitions.csv");changed=read("changed_rates.csv")
    actual={(v["from_version"],v["to_version"],v["sku"],v["offer_term_code"],v["rate_code"]):v for v in changed}
    assert len(actual)==len(changed)
    used=set();classes=C.Counter();tot=C.Counter()
    for a1,b1,z in zip(versions[:29],versions[1:30],transitions):
        x=rows[a1["version"]];y=rows[b1["version"]];shared=set(x)&set(y)
        assert a1["valid_to_exclusive"]==b1["valid_from"]
        count=C.Counter(entry_rate_keys=len(set(y)-set(x)),exit_rate_keys=len(set(x)-set(y)),matched_rate_keys=len(shared))
        for k in shared:
            m,p0,t=x[k];n,p1,u=y[k]
            if p0==p1:count["unchanged_amount"]+=1;continue
            if min(p0,p1)<=0:count["zero_transition"]+=1;continue
            key=(a1["version"],b1["version"],*k);v=actual[key];used.add(key)
            same_meta=m["non_description_metadata_sha256"]==n["non_description_metadata_sha256"]
            if same_meta:
                if m["description_sha256"]==n["description_sha256"]:c="strict_metadata_description_same"
                elif m["description_amount_removed_sha256_or_blank"]==n["description_amount_removed_sha256_or_blank"]!="":c="secondary_amount_text_only"
                else:c="other_description_changed"
            else:c="metadata_changed"
            assert c==v["classification"];classes[c]+=1;count[c]+=1
            assert p0==D(v["prior_usd_per_unit"]) and p1==D(v["new_usd_per_unit"])
            assert abs(D(v["change_pct"])-100*(p1-p0)/p0)<=D(".0000000051")
            assert t==v["prior_term_effective_date"] and u==v["new_term_effective_date"]
            assert v["term_date_status"]=="equals_current_version_begin" and u==b1["valid_from"]
            assert v["usage_type_before"]==m["usage_type"] and v["usage_type_after"]==n["usage_type"]
        for k in ("entry_rate_keys","exit_rate_keys","matched_rate_keys","unchanged_amount","zero_transition","strict_metadata_description_same","secondary_amount_text_only","metadata_changed","other_description_changed"):
            assert int(z[k])==count[k];tot[k]+=count[k]
        assert sum(count[k] for k in ("unchanged_amount","zero_transition","strict_metadata_description_same","secondary_amount_text_only","metadata_changed","other_description_changed"))==len(shared)
    assert used==set(actual)
    s=j(HERE/"summary.json")
    assert len(transitions)==29 and len(changed)==s["positive_amount_changed"]==31
    assert sum(len(rows[v["version"]]) for v in versions[:30])==s["historical_rate_observations"]==14618
    assert sum(len(x) for x in rows.values())==s["all_rate_observations"]
    assert classes==C.Counter(s["classes"]) and tot["matched_rate_keys"]==s["matched_rate_transitions"]
    for c,name in [("strict_metadata_description_same","strict"),("secondary_amount_text_only","secondary")]:
        rr=[x for x in changed if x["classification"]==c];z=s[name]
        assert z["n"]==len(rr) and z["cuts"]==sum(D(x["change_pct"])<0 for x in rr) and z["rises"]==sum(D(x["change_pct"])>0 for x in rr)
        assert z["distinct_skus"]==len({x["sku"] for x in rr})
    old=list(csv.DictReader(io.StringIO(gzip.decompress(oldp.read_bytes()).decode())))
    oldkeys={(x["week_ending"],x["provider"],x["model_key"]) for x in old if x["provider"] in {"bedrock","bedrock_converse","bedrock_mantle"} and x["cp29_any_context"]!="True"}
    cx=read("cp29_literal_context.csv");assert oldkeys=={(x["week_ending"],x["provider"],x["model_key"]) for x in cx} and len(cx)==58
    labels={x["usage_type"] for x in metadata if x["usage_type"]}
    for x in cx:
        found={y for y in labels if "-"+x["model_key"]+"-" in "-"+y+"-"}
        assert len(found)==int(x["matching_usage_labels"]) and x["effective_pair_confirmed"]=="no"
    print(json.dumps({"status":"PASS","versions":len(versions),"historical_observations":s["historical_rate_observations"],"matched_transitions":tot["matched_rate_keys"],"changed_rates":len(changed),"cp29_context_rows":len(cx),"raw_version_files_verified":31 if a.cache else 0,"scope":"source hashes, identity, arithmetic and recorded term dates; not day-level effective price or billing verification"},indent=2))
if __name__=="__main__":main()
