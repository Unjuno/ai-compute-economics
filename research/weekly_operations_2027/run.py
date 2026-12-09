"""CP58 weekly operation, with no automatic retry or forecast issuance.

Use real clock in CLI. Raw stores, archives and staging reports stay outside Git.
Local copy verification does not attest remote private-storage persistence.
"""
import argparse
import datetime as dt
import json
from pathlib import Path
import subprocess

from src import prospective as p, prospective_gpu as g
from research.private_archive_2027 import archive as a

ROOT = Path(__file__).resolve().parents[2]
SOURCES = tuple(p.load_sources()) + (g.source_config()["source"],)
WEEKS = p.planned_weeks()

def require(ok, message):
    if not ok:
        raise ValueError(message)

def index(core, gpu):
    rows = []
    for store in (core, gpu):
        for path, row in p.read_receipts(store):
            rows.append({"sha256": path.stem, "source": row["source"],
                         "week_label_utc": row["week_label_utc"],
                         "started_utc": row["started_utc"], "finished_utc": row["finished_utc"],
                         "status": row["status"], "timeliness": row["timeliness"],
                         "coverage": (row.get("metadata") or {}).get("coverage")})
    require(len({r["sha256"] for r in rows}) == len(rows), "duplicate receipt identity")
    return sorted(rows, key=lambda r: r["sha256"])

def verified_index(core, gpu):
    p.verify(core)
    g.verify(gpu)
    return index(core, gpu)

def latest_week(now):
    closed = [w for w in WEEKS if now >= p.week_window(w)[0] + dt.timedelta(seconds=1)]
    require(bool(closed), "no fully closed planned week")
    return closed[-1]

def slot_rows(core, gpu, now):
    cs, gs = p.status(core, now), g.status(gpu, now)
    rows = []
    for s in cs["slots"] + gs["slots"]:
        state = s["state"]
        rows.append({"source": s.get("source", SOURCES[-1]), "week_label_utc": s["week_label_utc"],
                     "state": "complete" if state == "complete_for_reported_strata" else state,
                     "attempts": s["attempts"], "selected_receipt_sha256": s["selected_receipt_sha256"],
                     "missing_receipt_recorded": s["missing_receipt_recorded"]})
    require(len(rows) == len({(r["source"], r["week_label_utc"]) for r in rows}) == 208,
            "slot membership mismatch")
    return rows

def close_expired(core, gpu, now, clock):
    # Only close actually expired, incomplete, previously unclosed slots.
    rows = slot_rows(core, gpu, now)
    for week in WEEKS:
        if now <= p.week_window(week)[1]:
            break
        missed = [s for s in rows if s["week_label_utc"] == week and
                  s["state"] == "missed" and not s["missing_receipt_recorded"]]
        if any(s["source"] != SOURCES[-1] for s in missed):
            p.close_missing(core, week, clock=clock)
        if any(s["source"] == SOURCES[-1] for s in missed):
            g.close_missing(gpu, week, clock=clock)

def operate(core, gpu, week, *, clock=p.now_utc, core_capture=p.capture, gpu_capture=g.capture):
    # Injection exists only for offline unit tests, not CLI or collection config.
    before = verified_index(core, gpu)
    now = clock()
    require(week == latest_week(now), "not latest fully closed planned week")
    require(all(p.parse_time(r["finished_utc"]) <= now for r in before), "future receipt")
    close_expired(core, gpu, now, clock)
    rows = slot_rows(core, gpu, clock())
    choices = {r["source"]: r for r in rows if r["week_label_utc"] == week}
    actions = []
    for source in SOURCES:
        state = choices[source]
        if state["attempts"]:
            actions.append({"source": source, "action": "SKIP_EXISTING_ATTEMPT"})
        elif clock() > p.week_window(week)[1]:
            actions.append({"source": source, "action": "SKIP_EXPIRED"})
        else:
            if source == SOURCES[-1]:
                gpu_capture(gpu, week, clock=clock)
            else:
                core_capture(core, source, week, clock=clock)
            actions.append({"source": source, "action": "CAPTURE_ONCE"})
    now = clock()
    close_expired(core, gpu, now, clock)
    after = verified_index(core, gpu)
    require({r["sha256"] for r in before} <= {r["sha256"] for r in after}, "prior receipt lost")
    final = clock()
    require(all(p.parse_time(r["finished_utc"]) <= final for r in after), "future final receipt")
    return {"week_label_utc": week, "as_of_utc": p.utc_text(final), "actions": actions,
            "receipt_index": after, "slots": slot_rows(core, gpu, final)}

def prior_gate(sha, previous):
    if previous is None:
        require(sha == a.LEGACY_SHA, "noninitial archive requires preceding stage report")
    else:
        require(previous.get("schema_version") == 1 and previous.get("kind") == "CP58_STAGE" and
                previous.get("archive", {}).get("archive_sha256") == sha and
                isinstance(previous.get("receipt_index"), list), "predecessor archive/report mismatch")

def compare_predecessor(actual, previous):
    if previous is None:
        require(all(r["week_label_utc"] is None for r in actual), "initial archive contains scheduled receipts")
    else:
        require(actual == previous["receipt_index"], "predecessor receipt index mismatch")

def support_summary(core, gpu):
    # This diagnostic must not block preserving already acquired bytes.
    try:
        cp = subprocess.run(["node", "research/prospective_support_2027/audit.mjs",
                             "--stores", str(core), str(gpu)], cwd=ROOT, text=True,
                            capture_output=True, timeout=180, check=False)
        if cp.returncode:
            return {"status": "WITHHELD", "reason": "CP54G_AUDIT_NONZERO"}
        report = json.loads(cp.stdout)
        require(report["production_enabled"] is False and report["production_predictions"] == 0,
                "production unexpectedly enabled")
        return {"status": "DIAGNOSTIC_ONLY", "as_of_utc": report["as_of_utc"],
                "source_counts": report["source_counts"], "links": report["links"],
                "calendar_support": report["calendar_support"],
                "operational_pilot_slots_complete": report["operational_pilot_slots_complete"]}
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
        return {"status": "WITHHELD", "reason": "CP54G_AUDIT_UNAVAILABLE"}

def stage(prior, sha, workdir, week, previous=None):
    prior_gate(sha, previous)
    now = p.now_utc()
    require(week == latest_week(now), "not latest fully closed planned week")
    work = a.external(workdir)
    require(not work.exists() and work.parent.is_dir(), "new private workdir required")
    work.mkdir(mode=0o700)
    # Keep workdir on failure: never delete possibly irreplaceable actual captures.
    a.read_archive(prior, sha, work/"restored")
    core, gpu = (work/"restored"/k for k in a.PREFIXES)
    before = verified_index(core, gpu)
    compare_predecessor(before, previous)
    operation = operate(core, gpu, week)
    # Archive before running optional support diagnostic.
    packed = a.pack(core, gpu, work/"cumulative.zip")
    record = {"schema_version": 1, "kind": "CP58_STAGE", "prior_archive_sha256": sha,
              "archive": packed, **operation, "support": support_summary(core, gpu),
              "production_enabled": False, "production_predictions": 0,
              "remote_persistence_verified": False}
    p.immutable_write(work/"stage.json", p.encode(record))
    return record

def verify_copy(saved_archive, report, destination, *, clock=p.now_utc):
    require(report.get("kind") == "CP58_STAGE" and report.get("schema_version") == 1 and
            report.get("production_enabled") is False and report.get("production_predictions") == 0,
            "invalid stage record")
    now = clock()
    asof = p.parse_time(report["as_of_utc"])
    require(asof <= now, "future stage time")
    info = a.read_archive(saved_archive, report["archive"]["archive_sha256"], destination)
    require(info == report["archive"], "archive inventory summary mismatch")
    dest = a.external(destination)
    core, gpu = (dest/k for k in a.PREFIXES)
    require(verified_index(core, gpu) == report["receipt_index"], "saved receipt index mismatch")
    require(slot_rows(core, gpu, asof) == report["slots"], "saved as-of slot status mismatch")
    return {"status": "PASS", "archive_sha256": info["archive_sha256"],
            "archive_bytes": info["archive_bytes"], "receipts": len(report["receipt_index"]),
            "source_week_slots": len(report["slots"]), "as_of_utc": report["as_of_utc"],
            "remote_persistence_attested_by_code": False, "production_enabled": False}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    s = sub.add_parser("stage")
    for key in ("prior", "workdir"):
        s.add_argument("--"+key, type=Path, required=True)
    s.add_argument("--sha256", required=True)
    s.add_argument("--week", required=True)
    s.add_argument("--previous", type=Path)
    v = sub.add_parser("verify-copy")
    for key in ("archive", "report", "destination"):
        v.add_argument("--"+key, type=Path, required=True)
    opt = parser.parse_args()
    if opt.command == "stage":
        previous = a.strict_json(a.external(opt.previous).read_bytes()) if opt.previous else None
        result = stage(opt.prior, opt.sha256, opt.workdir, opt.week, previous)
    else:
        result = verify_copy(opt.archive, a.strict_json(a.external(opt.report).read_bytes()), opt.destination)
    print(p.encode(result).decode(), end="")

if __name__ == "__main__":
    main()
