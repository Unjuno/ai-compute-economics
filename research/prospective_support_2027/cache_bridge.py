"""Read-only bridge from CP46/49 verified private caches to CP54g.
Requires the actual repository root on Python import path. No network or new capture.
The returned paths are PRIVATE process-to-process values, never the public report.
"""
import json
import sys
from pathlib import Path
from src import prospective as p
from src import prospective_gpu as gpu

def main():
    if len(sys.argv) != 3:
        raise ValueError("CORE_STORE GPU_STORE required")
    core, other = [p.safe_store(Path(x)) for x in sys.argv[1:]]
    if core == other or core in other.parents or other in core.parents:
        raise ValueError("independent private stores required")
    if not all(x.is_dir() for x in (core, other)):
        raise ValueError("existing store directories required")
    now = p.now_utc()
    cs, gs = p.status(core, as_of=now), gpu.status(other, as_of=now)
    if cs["as_of_utc"] != gs["as_of_utc"]:
        raise ValueError("as-of mismatch")
    result = []
    for store, status, default_source in ((core, cs, None), (other, gs, "gpu_market_h100_a100")):
        for s in status["slots"]:
            source = default_source or s["source"]
            sha = s["selected_receipt_sha256"]
            item = dict(source=source, week_label=s["week_label_utc"],
                        state="complete" if sha else s["state"], attempts=s["attempts"],
                        receipt_sha256=sha, finished_utc=None, receipt_file=None,
                        raw_blob_files=[], missing_receipt_recorded=s["missing_receipt_recorded"])
            if sha:
                path = store / "receipts" / (sha + ".json")
                raw = path.read_bytes()
                if p.digest(raw) != sha:
                    raise ValueError("selected receipt hash mismatch")
                receipt = json.loads(raw)
                if receipt["source"] != source or receipt["week_label_utc"] != s["week_label_utc"]:
                    raise ValueError("selected receipt identity mismatch")
                if receipt["kind"] != "weekly" or receipt["status"] != "captured" or receipt["timeliness"] != "on_time":
                    raise ValueError("selected receipt status mismatch")
                if p.parse_time(receipt["finished_utc"]) > now:
                    raise ValueError("selected future receipt")
                item.update(finished_utc=receipt["finished_utc"], receipt_file=str(path),
                            raw_blob_files=[str(store / "blobs" / (q["body_sha256"] + ".json"))
                                            for q in receipt["requests"]])
            result.append(item)
    print(json.dumps(dict(as_of_utc=cs["as_of_utc"], slots=result), ensure_ascii=False, allow_nan=False))

if __name__ == "__main__":
    main()
