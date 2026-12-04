"""Reproduce the independent publication audit offline using pinned raw bytes."""
import gzip
import hashlib
import json
import shutil
import tempfile
from pathlib import Path
from verification.audit_sources import gpu_audit, token_audit, reconcile_pilot

ROOT = Path(__file__).resolve().parents[1]


def main():
    frozen = json.loads((ROOT / "verification/frozen_sources.json").read_text())
    manifest = json.loads((ROOT / "verification/source_manifest.json").read_text())
    receipt_hashes = {}
    for metadata in manifest["files"]:
        name = metadata["filename"]
        if not name.startswith("receipts/"):
            continue
        relative = Path(name)
        if len(relative.parts) != 2 or relative.suffix != ".csv" or ".." in relative.parts:
            raise ValueError(f"Invalid receipt manifest path: {name}")
        if relative.name in receipt_hashes:
            raise ValueError(f"Duplicate receipt manifest entry: {name}")
        receipt_hashes[relative.name] = metadata["sha256"]
    present_receipts = {path.name for path in (ROOT / "verification/receipts").glob("*.csv")}
    if not receipt_hashes or present_receipts != set(receipt_hashes):
        raise ValueError("Receipt inventory differs from frozen source manifest")
    for name, expected_sha in receipt_hashes.items():
        raw = (ROOT / "verification/receipts" / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected_sha:
            raise ValueError(f"Frozen receipt changed: {name}")
    with tempfile.TemporaryDirectory(prefix="ace-source-audit-") as temporary:
        directory = Path(temporary)
        for name, metadata in frozen.items():
            raw = gzip.decompress((ROOT / metadata["raw_file"]).read_bytes())
            if hashlib.sha256(raw).hexdigest() != metadata["sha256"]:
                raise ValueError(f"Frozen source changed: {name}")
            (directory / name).write_bytes(raw)
        shutil.copytree(ROOT / "verification/receipts", directory / "receipts")
        gpu = gpu_audit(directory)
        token = token_audit(directory)
        pilot = reconcile_pilot(directory, ROOT / "data/pilot")
        checks = {
            "receipt_source_hashes_match": True,
            "gpu_receipts_pass": gpu["all_receipt_checks_pass"],
            "token_changes_equal": token["recomputed_changes_match_all_upstream_entries"],
            "token_csv_json_equal": not token["csv_json_differences"],
            "pilot_gpu_rows_match": all(
                not pilot[name]["differences"]
                and pilot[name]["pilot_rows"] == pilot[name]["source_rows"]
                and pilot[name]["pilot_rows"] > 0
                for name in ("h100_reconstructed.csv", "h100_observed.csv")
            ),
            "pilot_token_rows_match": (
                not pilot["token_change_examples.csv"]["unmatched"]
                and pilot["token_change_examples.csv"]["matched"]
                == pilot["token_change_examples.csv"]["pilot_rows"]
                and pilot["token_change_examples.csv"]["pilot_rows"] > 0
            ),
        }
        print(json.dumps(checks, indent=2))
        if not all(checks.values()):
            raise SystemExit("Independent frozen-source audit failed")
        return pilot


if __name__ == "__main__":
    main()
