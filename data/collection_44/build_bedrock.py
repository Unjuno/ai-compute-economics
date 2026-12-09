"""CP44 official AmazonBedrock regional SKU audit. Python 3.12 stdlib.
Extraction optional from exact cached AWS bytes; builds from compact frozen factual panel.
No model alias equivalence, historical live-vintage, invoice or causal claim.
"""
import argparse,csv,collections as C,datetime as dt,decimal as dec,gzip,hashlib,io,json,re
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
D=dec.Decimal
def sha(b):return hashlib.sha256(b).hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def fp(x):return sha(canon(x))
def jb(x):return (json.dumps(x,ensure_ascii=False,indent=2)+"\n").encode()
def cb(rows):
    assert rows
    o=io.StringIO(newline="");w=csv.DictWriter(o,list(rows[0]),lineterminator="\n");w.writeheader();w.writerows(rows);return o.getvalue().encode()
def read_csv(p):
    b=p.read_bytes()
    return list(csv.DictReader(io.StringIO((gzip.decompress(b) if p.suffix==".gz" else b).decode())))
def extract(cache):
    receipt=json.loads((HERE/"source_receipts.json").read_text())
    idx=(cache/"version_index.json").read_bytes()
    assert sha(idx)==receipt["index_sha256"] and idx==(HERE/"version_index.json").read_bytes()
    index=json.loads(idx); assert index["offerCode"]=="AmazonBedrock"
    meta=[];mapping={};versions=[]
    for r in receipt["selected"]:
        out=dict(version=r["version"],scope=r["scope"],valid_from=r["valid_from"],valid_to_exclusive=r["valid_to_exclusive"],publication_date=r["publication_date"],status=r["status"],rows=[])
        if r["status"]!="captured":
            versions.append(out);continue
        b=(cache/r["filename"]).read_bytes();assert len(b)==r["bytes"] and sha(b)==r["sha256"]
        doc=json.loads(b);assert doc["version"]==r["version"] and doc["publicationDate"]==r["publication_date"]
        terms=doc["terms"].get("OnDemand",{});seen=set(); rows=[]
        for sku,ts in sorted(terms.items()):
            p=doc["products"][sku];a=p["attributes"];assert p["sku"]==sku and a["regionCode"]=="us-east-1"
            for termkey,t in sorted(ts.items()):
                assert t["sku"]==sku
                for rc,dim in sorted(t["priceDimensions"].items()):
                    if "USD" not in dim["pricePerUnit"]:continue
                    key=(sku,t["offerTermCode"],dim["rateCode"]);assert key not in seen and rc==key[2];seen.add(key)
                    amount=D(dim["pricePerUnit"]["USD"]);assert amount.is_finite() and amount>=0
                    desc=dim["description"];match=re.match(r"^\$([0-9]+(?:\.[0-9]+)?)(?=\s)",desc)
                    norm_hash=sha(desc[match.end():].encode()) if match and D(match.group(1))==amount else ""
                    attr={"productFamily":p.get("productFamily",""),"attributes":a,"termAttributes":t["termAttributes"],"unit":dim["unit"],"beginRange":dim["beginRange"],"endRange":dim["endRange"],"appliesTo":dim["appliesTo"]}
                    md=[*key,fp(attr),sha(desc.encode()),norm_hash,dim["unit"],a.get("usagetype",""),a.get("model",a.get("titanModel",a.get("titanModelUnit",""))),a.get("feature",""),a.get("inferenceType","")]
                    mdkey=tuple(md)
                    if mdkey not in mapping:mapping[mdkey]=len(meta);meta.append(md)
                    rows.append([mapping[mdkey],format(amount.normalize(),"f"),t["effectiveDate"]])
        out["rows"]=rows;versions.append(out)
    panel=dict(schema=["sku","offer_term_code","rate_code","non_description_metadata_sha256","description_sha256","description_amount_removed_sha256_or_blank","unit","usage_type","model_label","feature","inference_type"],metadata=meta,versions=versions)
    return gzip.compress(canon(panel)+b"\n",mtime=0)
def build(panel):
    assert len(panel["versions"])==31
    meta=[dict(zip(panel["schema"],m)) for m in panel["metadata"]]
    def vals(v):
        d={}
        for i,p,t in v["rows"]:
            m=meta[i];k=(m["sku"],m["offer_term_code"],m["rate_code"]);assert k not in d
            d[k]=(m,D(p),t)
        return d
    vrows=[]; changes=[]; comparisons=[]; all_keys=set();hist=panel["versions"][:-1]
    assert len(hist)==30 and all(v["scope"]=="historical" for v in hist)
    for v in panel["versions"]:
        d=vals(v);all_keys.update(d)
        vrows.append(dict(version=v["version"],scope=v["scope"],valid_from=v["valid_from"],valid_to_exclusive=v["valid_to_exclusive"],publication_date=v["publication_date"],capture_status=v["status"],usd_ondemand_rate_rows=len(d),positive_rates=sum(p>0 for m,p,t in d.values()),zero_rates=sum(p==0 for m,p,t in d.values()),term_date_equals_version_begin=sum(t==v["valid_from"] for m,p,t in d.values()),term_date_before_begin=sum(t<v["valid_from"] for m,p,t in d.values()),term_date_after_begin=sum(t>v["valid_from"] for m,p,t in d.values()),distinct_term_dates=len({t for m,p,t in d.values()}),publication_delay_days=(dt.datetime.fromisoformat(v["publication_date"].replace("Z","+00:00"))-dt.datetime.fromisoformat(v["valid_from"].replace("Z","+00:00"))).total_seconds()/86400 if v["publication_date"] else ""))
    for a,b in zip(hist,hist[1:]):
        assert a["valid_to_exclusive"]==b["valid_from"]
        x,y=vals(a),vals(b);common=x.keys()&y.keys();entry=y.keys()-x.keys();exit=x.keys()-y.keys()
        counts=C.Counter()
        for k in sorted(common):
            m,p,t=x[k];n,q,u=y[k]
            if p==q:counts["unchanged_amount"]+=1;continue
            if p<=0 or q<=0:counts["zero_transition"]+=1;continue
            if m["non_description_metadata_sha256"]!=n["non_description_metadata_sha256"]:cls="metadata_changed"
            elif m["description_sha256"]==n["description_sha256"]:cls="strict_metadata_description_same"
            elif m["description_amount_removed_sha256_or_blank"] and m["description_amount_removed_sha256_or_blank"]==n["description_amount_removed_sha256_or_blank"]:cls="secondary_amount_text_only"
            else:cls="other_description_changed"
            counts[cls]+=1
            date_status=("equals_current_version_begin" if u==b["valid_from"] else "within_current_version_interval" if b["valid_from"]<u<b["valid_to_exclusive"] else "before_current_version" if u<b["valid_from"] else "after_current_version")
            changes.append(dict(from_version=a["version"],to_version=b["version"],from_valid_begin=a["valid_from"],to_valid_begin=b["valid_from"],to_publication_date=b["publication_date"],sku=k[0],offer_term_code=k[1],rate_code=k[2],unit_before=m["unit"],unit_after=n["unit"],usage_type_before=m["usage_type"],usage_type_after=n["usage_type"],model_label_before=m["model_label"],model_label_after=n["model_label"],feature_after=n["feature"],inference_type_after=n["inference_type"],prior_usd_per_unit=str(p),new_usd_per_unit=str(q),change_pct=str(((q/p-1)*100).quantize(D("0.00000001"))),classification=cls,prior_term_effective_date=t,new_term_effective_date=u,term_date_status=date_status))
        comparisons.append(dict(from_version=a["version"],to_version=b["version"],to_valid_begin=b["valid_from"],complete=str(a["status"]==b["status"]=="captured"),entry_rate_keys=len(entry),exit_rate_keys=len(exit),matched_rate_keys=len(common),unchanged_amount=counts["unchanged_amount"],zero_transition=counts["zero_transition"],strict_metadata_description_same=counts["strict_metadata_description_same"],secondary_amount_text_only=counts["secondary_amount_text_only"],other_description_changed=counts["other_description_changed"],metadata_changed=counts["metadata_changed"]))
    # Exact literal model ID in provider usage label, delimiter-bounded; not alias matching.
    old=read_csv(ROOT/"data/collection_29/repricing_evidence_29.csv.gz")
    remaining=[r for r in old if r["provider"] in ("bedrock","bedrock_converse","bedrock_mantle") and r["cp29_any_context"]!="True"]
    all_usage=sorted({m["usage_type"] for m in meta if m["usage_type"]})
    context=[]
    for r in remaining:
        k=r["model_key"];ids=[u for u in all_usage if re.search(r"(?:^|-)"+re.escape(k)+r"(?:-|$)",u)]
        context.append(dict(week_ending=r["week_ending"],provider=r["provider"],model_key=k,matching_usage_labels=len(ids),example_usage_label=ids[0] if ids else "",assessment="literal_label_context_only" if ids else "no_exact_literal_usage_label",effective_pair_confirmed="no",reason="No validated mapping of both input/output rates and exact region/revision/tier/effective date; do not promote CP29 context or alter masks"))
    strict=[r for r in changes if r["classification"]=="strict_metadata_description_same"]
    secondary=[r for r in changes if r["classification"]=="secondary_amount_text_only"]
    def stat(rs):
        return dict(n=len(rs),cuts=sum(D(r["change_pct"])<0 for r in rs),rises=sum(D(r["change_pct"])>0 for r in rs),distinct_skus=len({r["sku"] for r in rs}),token_unit_rows=sum(r["unit_after"].lower() in ("1k tokens","tokens","1k token","token","1m tokens") for r in rs),term_date_status=dict(sorted(C.Counter(r["term_date_status"] for r in rs).items())))
    hist_v=vrows[:-1];current=vrows[-1]
    summary=dict(checkpoint=44,region="us-east-1",historical_versions=len(hist),captured_historical_versions=sum(v["status"]=="captured" for v in hist),historical_rate_observations=sum(r["usd_ondemand_rate_rows"] for r in hist_v),all_rate_observations=sum(r["usd_ondemand_rate_rows"] for r in vrows),historical_first_rates=hist_v[0]["usd_ondemand_rate_rows"],historical_last_rates=hist_v[-1]["usd_ondemand_rate_rows"],latest_observed_version=current["version"],latest_observed_rates=current["usd_ondemand_rate_rows"],latest_publication_date=current["publication_date"],adjacent_monthly_transitions=len(comparisons),matched_rate_transitions=sum(r["matched_rate_keys"] for r in comparisons),unchanged_amount=sum(r["unchanged_amount"] for r in comparisons),zero_transitions=sum(r["zero_transition"] for r in comparisons),entry_rate_keys=sum(r["entry_rate_keys"] for r in comparisons),exit_rate_keys=sum(r["exit_rate_keys"] for r in comparisons),positive_amount_changed=len(changes),classes=dict(sorted(C.Counter(r["classification"] for r in changes).items())),strict=stat(strict),secondary=stat(secondary),historical_term_dates_equal_version_begin=sum(r["term_date_equals_version_begin"] for r in hist_v),historical_term_dates_before_begin=sum(r["term_date_before_begin"] for r in hist_v),historical_term_dates_after_begin=sum(r["term_date_after_begin"] for r in hist_v),remaining_cp29_bedrock_rows=len(context),remaining_cp29_literal_context_rows=sum(r["matching_usage_labels"]>0 for r in context),new_confirmed_fixed_revision_price_pairs=0,limits="Versioned provider list-price records and SKU-rate comparisons, not billed rates or day-level price change proof. Monthly file validity and term dates may be reset; publication dates later than month start. December capture is a prospective baseline only. No existing catalogue mask updated.")
    outputs={"versions.csv":cb(vrows),"monthly_transitions.csv":cb(comparisons),"changed_rates.csv":cb(changes),"cp29_literal_context.csv":cb(context),"summary.json":jb(summary)}
    manifest={"checkpoint":44,"design_commit":"52827bbe8b16d6090cdea8eb39246a81bf4e6ef8","secondary_design_commit":"bb89a818115f3440dc746c30deafb85bab98d921","inputs":{n:sha((HERE/n).read_bytes()) for n in ("design.json","description_diagnostic.json","source_receipts.json","version_index.json","rate_panel.json.gz")},"cp29_input_sha256":sha((ROOT/"data/collection_29/repricing_evidence_29.csv.gz").read_bytes()),"outputs":[{"file":n,"bytes":len(b),"sha256":sha(b)} for n,b in outputs.items()]}
    outputs["manifest.json"]=jb(manifest)
    return outputs,summary,changes
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--cache",type=Path);ap.add_argument("--check",action="store_true");a=ap.parse_args()
    if a.cache:
        panel=extract(a.cache)
        if a.check:assert panel==(HERE/"rate_panel.json.gz").read_bytes()
        else:(HERE/"rate_panel.json.gz").write_bytes(panel)
    p=json.loads(gzip.decompress((HERE/"rate_panel.json.gz").read_bytes()))
    out,s,c=build(p)
    for n,b in out.items():
        if a.check:assert (HERE/n).read_bytes()==b,n
        else:(HERE/n).write_bytes(b)
    print(json.dumps(s,indent=2));print("First 8 comparable changes:")
    for r in [x for x in c if x["classification"] in ("strict_metadata_description_same","secondary_amount_text_only")][:8]:
        print(r["to_valid_begin"],r["model_label_after"],r["usage_type_after"],r["prior_usd_per_unit"],r["new_usd_per_unit"],r["change_pct"],r["classification"])
if __name__=="__main__":main()
