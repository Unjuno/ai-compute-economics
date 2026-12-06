"""Verify cached public evidence without executing third-party source code."""
import argparse,hashlib,json,zipfile
from pathlib import Path
P=Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--cache-root",type=Path,required=True)
a=parser.parse_args()
def sha(b):return hashlib.sha256(b).hexdigest()
def cached(p):return a.cache_root/Path(p).relative_to("/workspace/ai-compute-collection")
g=json.loads((P/"gpu_source_audit.json").read_text())
b=cached(g["source_archive"]["path"]).read_bytes()
assert sha(b)==g["source_archive"]["sha256"]
assert hashlib.md5(b).hexdigest()==g["source_archive"]["md5"]
with zipfile.ZipFile(cached(g["source_archive"]["path"])) as z:
    for x in g["extracted_members"]:
        assert sha(z.read(x["archive_member"]))==x["sha256"]
        assert sha(cached(x["saved_path"]).read_bytes())==x["sha256"]
for x in g["http_receipts"]:
    b=cached(x["saved_path"]).read_bytes()
    assert sha(b)==x["saved_sha256"] and len(b)==x["saved_bytes"]
    if x["saved_representation"]=="exact_response_body":
        assert sha(b)==x["response_sha256"]
q=json.loads((P/"quality_source_audit.json").read_text())
qp=a.cache_root/"quality_final_probe_20261206"
b=(qp/q["archive"]["filename"]).read_bytes()
assert sha(b)==q["archive"]["sha256"]
assert hashlib.md5(b).hexdigest()==q["archive"]["md5"]
manifest_counts=[]
with zipfile.ZipFile(qp/q["archive"]["filename"]) as z:
    names=z.namelist()
    assert len(names)==len(set(names))==q["archive"]["file_count"]
    for m in q["manifests"]:
        raw=z.read(m["file"]);assert sha(raw)==m["sha256"]
        n=0
        for line in raw.decode().splitlines():
            if not line.strip() or line.lstrip().startswith("#"):continue
            want,rel=line.split(maxsplit=1);rel=rel.lstrip("* ")
            candidates={s for s in ("bundle/"+rel,"bundle/data/raw/"+rel,rel) if s in names}
            assert len(candidates)==1,(m["file"],rel,candidates)
            assert sha(z.read(candidates.pop()))==want,rel
            n+=1
        assert n==m["entries"];manifest_counts.append(n)
    executable_suffixes={".py",".r",".R",".sh",".ipynb",".jl",".m",".do",".qmd"}
    code=[s for s in names if Path(s).suffix in executable_suffixes or Path(s).name.lower() in {"makefile","requirements.txt","pyproject.toml","uv.lock","poetry.lock","environment.yml","environment.yaml"}]
    assert not code,code
    assert sum(s.startswith("bundle/data/raw/usage_captures/") and s.endswith(".html") for s in names)==34
for fn,want in q["input_evidence_sha256"].items(): assert sha((qp/fn).read_bytes())==want,fn
for x in q["public_code_evidence"]:
    raw=(qp/x["local_file"]).read_bytes();assert sha(raw)==x["sha256"]
    git=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    assert git==x["git_blob_sha"]==x["tree_blob_sha"]
print(json.dumps({"status":"PASS","gpu_cached_source_files":len(g["extracted_members"])+len(g["http_receipts"]),"quality_manifest_entries":manifest_counts,"quality_html_captures":34,"quality_analysis_files_in_zip":0,"scope":"integrity and inventory, not source semantics or full estimation reproduction"}))
