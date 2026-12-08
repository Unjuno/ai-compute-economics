"""Frozen research branch control plane; does not refresh upstream data.

Use status / verify / reproduce. Rebuilds occur only in a temporary copy.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REG = "research/registry.json"
INV = "research/frozen_inventory.csv"

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def safe_path(path: str) -> str:
    p = PurePosixPath(path)
    if not path or p.is_absolute() or ".." in p.parts or "\\" in path or p.as_posix() != path:
        raise ValueError(f"invalid repository-relative path: {path!r}")
    return path

def read_csv(raw: bytes):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))

def load_registry(root=ROOT):
    root = Path(root)
    registry = json.loads((root / REG).read_text(encoding="utf-8"))
    raw = (root / INV).read_bytes()
    if sha(raw) != registry["inventory_sha256"]:
        raise ValueError("inventory hash mismatch")
    inventory = read_csv(raw)
    if sha((root / "research/datasets.csv").read_bytes()) != registry["dataset_register_sha256"]:
        raise ValueError("dataset register hash mismatch")
    paths = [safe_path(x["path"]) for x in inventory]
    if len(paths) != len(set(paths)) or len(paths) != registry["inventory_files"]:
        raise ValueError("inventory duplicate paths or count mismatch")
    return registry, inventory

def verify_files(root, inventory):
    root = Path(root)
    errors=[]
    for x in inventory:
        path = safe_path(x["path"])
        f=root/path
        if not f.is_file():
            errors.append(f"MISSING {path}")
            continue
        b=f.read_bytes()
        if len(b)!=int(x["bytes"]) or sha(b)!=x["sha256"]:
            errors.append(f"MISMATCH {path}")
    return errors

def git(root, *args):
    return subprocess.check_output(["git","-C",str(root),*args],stderr=subprocess.PIPE)

def verify_historical(root, registry, inventory):
    """Compare original collection tree paths against their exact pinned commits.

    README corrections have an explicit allowlist. Root README/status are moving
    docs; their original bytes are validated only at the historical manifest pin.
    """
    expected={r["path"]:r for r in inventory}
    corrections=set(registry["documented_collection_doc_updates"])
    seen_corrections=set();n=0;original_manifest_entries=0
    for c in registry["checkpoints"]:
        pin=c.get("commit")
        if pin is None:
            continue
        # Fail explicitly if shallow history or missing commit.
        try:
            git(root,"cat-file","-e",pin+"^{commit}")
            git(root,"merge-base","--is-ancestor",pin,"HEAD")
        except subprocess.CalledProcessError as e:
            raise ValueError(f"historical pin unavailable/not ancestor: CP{c['number']} {pin}; fetch full research history") from e
        folder=c.get("collection")
        if not folder:
            continue
        raw=git(root,"ls-tree","-r","-z",pin,"--",safe_path(folder))
        for ent in raw.split(b"\0"):
            if not ent:continue
            meta,path=ent.decode().split("\t",1)
            mode,typ,blob=meta.split()
            if typ!="blob":raise ValueError(f"unexpected tree type: {path}")
            safe_path(path)
            if path not in expected:raise ValueError(f"historical path absent from inventory: {path}")
            b=git(root,"cat-file","blob",blob);n+=1
            if sha(b)!=expected[path]["sha256"]:
                if path not in corrections:raise ValueError(f"unexplained historical collection drift: {path}")
                seen_corrections.add(path)
        if c["number"] in (22,23):
            # These manifests include mutable top-level reports. Verify original
            # manifest at original commit, not against later README/status.
            manifest=json.loads(git(root,"show",f"{pin}:{folder}/manifest.json"))
            for x in manifest["files"]:
                path=safe_path(x["file"]);b=git(root,"show",f"{pin}:{path}")
                if len(b)!=x["bytes"] or sha(b)!=x["sha256"]:raise ValueError(f"historical manifest mismatch: CP{c['number']} {path}")
                original_manifest_entries+=1
    if seen_corrections!=corrections:
        raise ValueError(f"documented drift set does not reconcile: {seen_corrections}")
    for x in registry["staged_inputs"]:
        source=safe_path(x["frozen_path"]);target=safe_path(x["historical_path"])
        b=git(root,"show",f"{x['source_commit']}:{target}")
        if sha(b)!=expected[source]["sha256"]:
            raise ValueError(f"pinned dependency does not match historical bytes: {source}")
    return {"historical_collection_blobs_checked":n,"documented_doc_updates":len(seen_corrections),"historical_manifest_entries_checked":original_manifest_entries,"historical_staged_inputs_checked":len(registry["staged_inputs"])}

def verify(root=ROOT, historical=False):
    root=Path(root)
    r,inv=load_registry(root)
    errors=verify_files(root,inv)
    # Complete inventory for active research collection trees. Ignore interpreter
    # caches only; unexpected added data files require explicit promotion.
    inventory_paths={x["path"] for x in inv}
    actual=set()
    for c in r["checkpoints"]:
        folder=c.get("collection")
        if not folder:continue
        p=root/safe_path(folder)
        for f in p.rglob("*"):
            if f.is_file() and "__pycache__" not in f.parts and f.suffix!=".pyc":
                actual.add(f.relative_to(root).as_posix())
    expected={p for p in inventory_paths if p.startswith("data/collection_")}
    for p in sorted(actual-expected):errors.append(f"UNREGISTERED {p}")
    for p in sorted(expected-actual):errors.append(f"UNLISTED_OR_MISSING {p}")
    datasets=read_csv((root/"research/datasets.csv").read_bytes())
    if len({x["dataset_id"] for x in datasets})!=len(datasets):errors.append("duplicate dataset ID")
    for x in datasets:
        path=safe_path(x["location"])
        if not any(p.is_file() for p in root.glob(path)):errors.append(f"DATASET_PATH_MISSING {x['dataset_id']}: {path}")
    if errors:raise ValueError("\n".join(errors))
    result={"status":"PASS","active_checkpoint":r["active_checkpoint"],"frozen_files_checked":len(inv),"registered_datasets":len(datasets),"historical_checked":historical}
    if historical:result.update(verify_historical(root,r,inv))
    return result

def run_python(root,args):
    env=dict(os.environ,OPENBLAS_NUM_THREADS="1",PYTHONHASHSEED="0")
    subprocess.run([sys.executable,*args],cwd=root,env=env,check=True)

def verify_cp37(root):
    """Recompute CP37 predictions and independent checks from frozen inputs (Node 22+)."""
    subprocess.run(["node", "data/collection_37/forecast.mjs", "--check"], cwd=root, check=True)

def verify_forward_foundation(root):
    """Offline CP45 onward checks; no network and no future-week claims."""
    for script in (
        "data/collection_45/verify_audit.py",
        "data/collection_46/verify_baseline.py",
        "data/collection_47/verify_overlay.py",
        "data/collection_48/verify_stage_audit.py",
        "data/collection_49/verify_gpu_baseline.py",
        "data/collection_50/verify_mining.py",
        "data/collection_51/verify_protocol.py",
        "data/collection_52/verify_scenarios.py",
        "data/collection_53/verify_gates.py",
        "data/collection_54/test_contract.py",
        "data/collection_54/verify_contract.py",
    ):
        run_python(root, [script])

def materialize(root, destination, registry, inventory):
    """Copy frozen inputs, then stage historical path aliases in an isolated tree."""
    for x in inventory:
        path=safe_path(x["path"]);p=destination/path
        p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(root/path,p)
    for x in registry["staged_inputs"]:
        source=destination/safe_path(x["frozen_path"])
        target=destination/safe_path(x["historical_path"])
        if target.exists():raise ValueError(f"staged dependency path collision: {target}")
        target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)

def numerical(root,cache_root=None):
    root=Path(root).resolve()
    r,inv=load_registry(root);verify(root)
    a=["data/collection_23/verify_integration.py"]
    b=["data/collection_24/verify_lag_diagnostics.py"]
    c25=["data/collection_25/verify_history.py"]
    c26=["data/collection_26/verify_cadence_integration.py"]
    c27=["data/collection_27/verify_repricing.py"]
    c28=["data/collection_28/verify_record_timing.py"]
    c29=["data/collection_29/verify_comparability.py"]
    c30=["data/collection_30/verify_market.py"]
    c31=["data/collection_31/verify_contracts.py"]
    c32=["data/collection_32/verify_revenue.py"]
    c33=["data/collection_33/verify_sources.py"]
    c34=["data/collection_34/verify_event_profiles.py"]
    c35=["data/collection_35/verify_final_comparison.py"]
    c36=["data/collection_36/verify_btc_analysis.py"]
    if cache_root is not None:
        c=Path(cache_root).resolve()
        a += ["--weekly-cache",str(c/"weekly_cache"),"--quality-zip",str(c/"quality_final_probe_20261206/price-of-intelligence-v1.0.2.zip")]
        b += ["--weekly-cache",str(c/"weekly_cache"),"--fix-cache",str(c/"catalog_fix_cache")]
        c25 += ["--cache",str(c/"upstream_first_parent_cache")]
        c26 += ["--cache-root",str(c)]
        c27 += ["--cache-root",str(c)]
        c28 += ["--cache-root",str(c)]
        c29 += ["--cache-root",str(c)]
        c30 += ["--cache-root",str(c)]
        c31 += ["--cache-root",str(c)]
        c32 += ["--cache-root",str(c)]
        c33 += ["--cache-root",str(c)]
    with tempfile.TemporaryDirectory(prefix="ace-frozen-verify-") as tmp:
        d=Path(tmp);materialize(root,d,r,inv)
        run_python(d,a);run_python(d,b);run_python(d,c25);run_python(d,c26);run_python(d,c27);run_python(d,c28);run_python(d,c29);run_python(d,c30);run_python(d,c31);run_python(d,c32);run_python(d,c33);run_python(d,c34);run_python(d,c35);run_python(d,c36);verify_cp37(d);run_python(d,["data/collection_38/verify_evidence.py"]);run_python(d,["data/collection_43/verify_v2.py"]);run_python(d,["data/collection_44/verify_bedrock.py"])
        verify_forward_foundation(d)

def reproduce(root=ROOT):
    root=Path(root).resolve()
    r,inv=load_registry(root)
    verify(root)
    steps=[
        ("data/collection_23/build_token_decomposition.py","data/collection_23/decomposition_manifest.json"),
        ("data/collection_23/build_timing_integration.py","data/collection_23/timing_manifest.json"),
        ("data/collection_24/build_lag_diagnostics.py","data/collection_24/manifest.json"),
        ("data/collection_25/compare_history.py","data/collection_25/comparison_manifest.json"),
        ("data/collection_26/integrate_cadences.py","data/collection_26/integration_manifest.json"),
        ("data/collection_27/analyze_provider_sensitivity.py","data/collection_27/provider_sensitivity_manifest.json"),
        ("data/collection_28/reconcile_archived_prices.py","data/collection_28/archive_audit.json"),
        ("data/collection_28/analyze_record_timing.py","data/collection_28/timing_analysis_manifest.json"),
        ("data/collection_29/analyze_comparability.py","data/collection_29/analysis_manifest.json"),
        ("data/collection_30/analyze_market.py","data/collection_30/market_analysis_manifest.json"),
        ("data/collection_31/analyze_contracts.py","data/collection_31/analysis_manifest.json"),
        ("data/collection_32/analyze_revenue.py","data/collection_32/analysis_manifest.json"),
        ("data/collection_33/finalize_sources.py","data/collection_33/manifest.json"),
        ("data/collection_34/analyze_event_profiles.py","data/collection_34/manifest.json"),
        ("data/collection_35/build_final_comparison.py","data/collection_35/manifest.json"),
        ("data/collection_36/build_btc_analysis.py","data/collection_36/manifest.json"),
        ("data/collection_36/render_btc.py","data/collection_36/figure_manifest.json"),
    ]
    checked=0
    with tempfile.TemporaryDirectory(prefix="ace-frozen-rebuild-") as temp:
        d=Path(temp)
        materialize(root,d,r,inv)
        for script,manifest in steps:
            run_python(d,[script])
            original=json.loads((root/manifest).read_text())
            rebuilt=json.loads((d/manifest).read_text())
            # Runtime receipts can differ across environments; exact output-byte
            # checks deliberately do not conflate them with artifact equality.
            if rebuilt["outputs"]!=original["outputs"]:raise ValueError(f"deterministic output metadata mismatch: {script}")
            for x in original["outputs"]:
                p=Path(manifest).parent/safe_path(x["file"])
                if sha((d/p).read_bytes())!=x["sha256"]:raise ValueError(f"rebuild mismatch: {p}")
                checked+=1
        verify_cp37(d)
        checked += 2
        run_python(d,["data/collection_38/verify_evidence.py"])
        run_python(d,["data/collection_43/build_v2.py","--check"])
        run_python(d,["data/collection_43/verify_v2.py"])
        checked += len(json.loads((d/"data/collection_43/manifest.json").read_text())["outputs"])
        run_python(d,["data/collection_44/build_bedrock.py","--check"])
        run_python(d,["data/collection_44/verify_bedrock.py"])
        checked += len(json.loads((d/"data/collection_44/manifest.json").read_text())["outputs"])
        for script, manifest in (
            ("data/collection_45/build_audit.py", "data/collection_45/manifest.json"),
            ("data/collection_46/build_baseline.py", "data/collection_46/baseline_manifest.json"),
            ("data/collection_47/build_overlay.py", "data/collection_47/manifest.json"),
            ("data/collection_48/build_stage_audit.py", "data/collection_48/manifest.json"),
            ("data/collection_49/build_gpu_baseline.py", "data/collection_49/manifest.json"),
            ("data/collection_50/build_mining.py", "data/collection_50/manifest.json"),
            ("data/collection_51/build_protocol.py", "data/collection_51/manifest.json"),
            ("data/collection_52/build_scenarios.py", "data/collection_52/manifest.json"),
            ("data/collection_53/build_gates.py", "data/collection_53/manifest.json"),
            ("data/collection_54/build_contract.py", "data/collection_54/manifest.json"),
        ):
            run_python(d, [script, "--check"])
            metadata = json.loads((d / manifest).read_bytes())
            checked += len(metadata["outputs"] if "outputs" in metadata else metadata["output_files"])
        verify_forward_foundation(d)
    # Never write to original collection paths.
    verify(root)
    return {"status":"PASS","rebuilt_output_files":checked,"working_tree_source_mutation":False,"scope":"CP23 composition/timing, CP24 lag calculations, CP25 history comparison, CP26 cross-cadence integration, CP27 provider sensitivity, CP28 archived-price reconciliation/timing sensitivity, CP29 comparability diagnostics, CP30 GPU market quantity/price analysis, CP31 contract-rate context, CP32 recognized revenue/capacity yield, CP33–35 final event/source/common-support comparisons, CP36 BTC hashrate extension, and CP37 retrospective prediction comparison (numerical tolerance), and CP38 curated evidence verification, and CP39–43 bounded v2.0 report/data/dashboard and CP44 Bedrock price-list audit and CP45–50 source capability/event-stage/prospective baseline/access audits and CP51–54 fixed-task cost/scenario/causal-gate/forecast-contract preparation; external source acquisition and future observations not rebuilt"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("status")
    v=sub.add_parser("verify");v.add_argument("--historical",action="store_true");v.add_argument("--numerical",action="store_true");v.add_argument("--cache-root",type=Path)
    sub.add_parser("reproduce")
    a=p.parse_args()
    if a.cmd=="status":
        r,inv=load_registry()
        print(json.dumps({"active_checkpoint":r["active_checkpoint"],"frozen_files":len(inv),"latest_report":r["latest_report"],"datasets":read_csv((ROOT/"research/datasets.csv").read_bytes()),"limitations":r["limits"]},ensure_ascii=False,indent=2))
    elif a.cmd=="verify":
        if a.cache_root and not a.numerical:p.error("--cache-root requires --numerical")
        print(json.dumps(verify(historical=a.historical),indent=2))
        if a.numerical:numerical(ROOT,a.cache_root)
    else:print(json.dumps(reproduce(),indent=2))

if __name__=="__main__":
    main()
