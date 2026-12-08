from pathlib import Path
import concurrent.futures as cf, datetime as dt, hashlib, json, urllib.request
BASE="https://pricing.us-east-1.amazonaws.com"
ROOT=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def now():return dt.datetime.now(dt.timezone.utc).isoformat()
idx=(ROOT/"version_index.json").read_bytes(); j=json.loads(idx)
assert j["offerCode"]=="AmazonBedrock"
versions=sorted(j["versions"].items(),key=lambda p:p[1]["versionEffectiveBeginDate"])
chosen=[(k,v,"historical") for k,v in versions if v["versionEffectiveBeginDate"][:10]<="2026-11-29" and (not v["versionEffectiveEndDate"] or v["versionEffectiveEndDate"][:10]>"2024-06-02")]
assert len(chosen)==30
chosen+= [(k,v,"prospective_capture") for k,v in versions if k==j["currentVersion"] and k not in {x[0] for x in chosen}]
assert len(chosen)<=31
def acquire(item):
 k,v,scope=item
 url=BASE+v["offerVersionUrl"].replace("/index.json","/us-east-1/index.json")
 r=dict(version=k,scope=scope,valid_from=v["versionEffectiveBeginDate"],valid_to_exclusive=v["versionEffectiveEndDate"],url=url,started_utc=now(),status="unavailable",bytes=None,sha256=None,publication_date=None,filename=None,error=None)
 try:
  with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"AI Compute Economics public research"}),timeout=15) as f:
   r["http_status"]=f.status
   if f.headers.get("Content-Length") and int(f.headers["Content-Length"])>16*1024*1024:raise ValueError("size bound exceeded")
   b=f.read(16*1024*1024+1)
   if len(b)>16*1024*1024:raise ValueError("size bound exceeded")
  doc=json.loads(b)
  assert doc["offerCode"]=="AmazonBedrock" and doc["version"]==k
  filename=f"bedrock_{k}.json";(ROOT/filename).write_bytes(b)
  r.update(status="captured",bytes=len(b),sha256=sha(b),publication_date=doc["publicationDate"],filename=filename)
 except Exception as e:r["error"]=type(e).__name__+": "+str(e)[:250]
 r["finished_utc"]=now()
 return r
with cf.ThreadPoolExecutor(max_workers=6) as pool:
 rows=list(pool.map(acquire,chosen))
receipt={"source":"AWS public Price List files","region":"us-east-1","currency":"USD","index_url":BASE+"/offers/v1.0/aws/AmazonBedrock/index.json","index_bytes":len(idx),"index_sha256":sha(idx),"index_publication_date":j["publicationDate"],"index_capture_time":"2026-12-08 JST; exact initial request timestamp not recorded; version files individually timestamped","selected":rows,"raw_archived_in_repo":False}
(ROOT/"source_receipts.json").write_text(json.dumps(receipt,indent=2)+"\n")
print(json.dumps({"index_publication":j["publicationDate"],"selected":len(rows),"captured":sum(r["status"]=="captured" for r in rows),"bytes":sum(r["bytes"] or 0 for r in rows),"errors":[(r["version"],r["error"]) for r in rows if r["error"]]},indent=2))
for r in rows[:1]+rows[-1:]:
 if r["status"]=="captured":
  d=json.loads((ROOT/r["filename"]).read_bytes());print(r["version"],"products",len(d["products"]),"terms",list(d["terms"]),"examples")
  for k,v in list(d["products"].items())[:3]:
   print(k,v,d["terms"].get("OnDemand",{}).get(k))
