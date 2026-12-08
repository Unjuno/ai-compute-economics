"""CP47 deterministic event-claim overlay and predeclared CP48 priority queue.

No network and no new primary-source verification. Existing event fields and
all 890 candidates are preserved. --check compares bytes without writing.
Python 3.11+ standard library.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
UNKNOWN = (
    "exact_revision_id", "source_actual_capture_utc", "source_publication_utc",
    "source_raw_body_sha256", "verified_access_start_utc", "service_region",
    "service_tier", "tariff_effective_utc",
)
EXTRA = (
    "normalized_channel", "normalized_access_stage", "timing_semantics",
    "access_population_claim", "date_precision", "source_date_basis_class",
    "legacy_attribution_gate", "legacy_causal_effect", "linked_candidate_rows",
    "date_mismatch_candidate_rows", *UNKNOWN, "unknown_field_interpretation",
    "exact_revision_gate", "source_clock_gate", "price_effective_gate",
    "causal_readiness_gate", "new_source_verification_by_cp47",
)


def jbytes(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode()


def csvbytes(rows, fields, compress=False):
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    raw = out.getvalue().encode()
    if not compress:
        return raw
    # GzipFile rather than platform-dependent gzip.compress header OS byte.
    buffer = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buffer, mtime=0) as handle:
        handle.write(raw)
    return buffer.getvalue()


def read_csv(path):
    with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        return reader.fieldnames, list(reader)


def ids(value):
    return [v for v in value.split(";") if v]


def basis_class(value):
    if value in {
        "official_blog_published_date", "page_date", "visible_page_date",
        "visible_article_date", "article_metadata_date",
    }:
        return "publication_or_page_label_not_access_proof"
    if value == "visible_date_metadata_conflict":
        return "date_conflict_retained"
    if value == "frozen_official_changelog_or_lifecycle":
        return "inherited_changelog_or_lifecycle_claim"
    return "other_inherited_source_basis"


def build():
    design = json.loads((HERE / "design.json").read_bytes())
    taxonomy = json.loads((HERE / "stage_taxonomy.json").read_bytes())["stage_rules"]
    fields, events = read_csv(ROOT / design["inputs"]["events"])
    _, context = read_csv(ROOT / design["inputs"]["impact_context"])
    candidate_fields, candidates = read_csv(ROOT / design["inputs"]["candidates"])
    by_event = {r["event_id"]: r for r in events}
    by_context = {r["event_id"]: r for r in context}
    if len(by_event) != len(events) or set(by_event) != set(by_context):
        raise ValueError("The legacy event identities are not one-to-one")
    if set(taxonomy) != {r["event_stage"] for r in events}:
        raise ValueError("Stage mapping must explicitly cover exactly the observed labels")
    if len({r["source_row"] for r in candidates}) != len(candidates):
        raise ValueError("Duplicate candidate row ID")

    overlay = []
    for event in events:
        event_id = event["event_id"]
        old_context = by_context[event_id]
        for name in fields:
            if name in old_context and old_context[name] != event[name]:
                raise ValueError(f"CP33/39 disagreement: {event_id} {name}")
        rule = taxonomy[event["event_stage"]]
        row = dict(event)
        row.update({
            "normalized_channel": rule["channel"],
            "normalized_access_stage": rule["access_stage"],
            "timing_semantics": rule["timing_semantics"],
            "access_population_claim": rule["access_population_claim"],
            "date_precision": "day_recorded_time_and_timezone_unmapped",
            "source_date_basis_class": basis_class(event["date_basis"]),
            "legacy_attribution_gate": old_context["attribution_gate"],
            "legacy_causal_effect": old_context["causal_effect"],
            "linked_candidate_rows": ";".join(r["source_row"] for r in candidates if event_id in ids(r["registry_context_event_ids"])),
            "date_mismatch_candidate_rows": ";".join(r["source_row"] for r in candidates if r["disposition"] == "HOLD_DATE_MISMATCH" and event_id in ids(r["same_org_model_other_event_ids"])),
            **dict.fromkeys(UNKNOWN, ""),
            "unknown_field_interpretation": "not_mapped_by_CP47_not_evidence_of_absence",
            "exact_revision_gate": "UNASSESSED_BY_CP47",
            "source_clock_gate": "UNASSESSED_BY_CP47",
            "price_effective_gate": "UNASSESSED_BY_CP47",
            "causal_readiness_gate": "NOT_ESTABLISHED",
            "new_source_verification_by_cp47": "False",
        })
        overlay.append(row)

    order = {name: i for i, name in enumerate(design["priority"]["eligible_dispositions_in_priority_order"])}
    ranked = sorted(
        [r for r in candidates if r["disposition"] in order],
        key=lambda r: (order[r["disposition"]], -date.fromisoformat(r["epoch_date"]).toordinal(), int(r["source_row"])),
    )
    ranks = {r["source_row"]: i for i, r in enumerate(ranked, 1)}
    selected = ranked[:design["priority"]["maximum_candidates"]]
    selected_ids = {r["source_row"] for r in selected}
    priorities = []
    for candidate in candidates:
        row = dict(candidate)
        row.update({
            "priority_rank": ranks.get(row["source_row"], ""),
            "selected_cp48": str(row["source_row"] in selected_ids),
            "selection_reason": (
                "fixed_top12_date_mismatch_priority" if row["source_row"] in selected_ids else
                "eligible_below_fixed_budget" if row["source_row"] in ranks else
                "excluded_already_context_linked_not_exactly_verified" if row["disposition"] == "REGISTRY_CONTEXT_LINKED" else
                "excluded_outside_frozen_price_period"
            ),
            "source_audit_status": "NOT_STARTED_BY_CP47",
        })
        priorities.append(row)

    sample, targets = [], []
    prefixes = design["priority"]["allowed_source_prefixes"]
    for rank, row in enumerate(selected, 1):
        related = [by_event[k] for k in ids(row["same_org_model_other_event_ids"])]
        raw_urls = json.loads(row["source_urls_json"]) + [r["source_url"] for r in related]
        urls = list(dict.fromkeys(u for u in raw_urls if any(u.startswith(p) for p in prefixes.get(row["organization"], []))))[:2]
        old_claims = [{"event_id": r["event_id"], "event_date": r["event_date"], "event_stage": r["event_stage"], "source_url": r["source_url"], "classification_note": r["classification_note"]} for r in related]
        sample.append({
            "rank": rank, "source_row": row["source_row"], "organization": row["organization"],
            "model": row["model"], "candidate_date": row["epoch_date"],
            "candidate_accessibility": row["epoch_accessibility"], "prior_disposition": row["disposition"],
            "original_candidate_urls_json": row["source_urls_json"],
            "registered_claims_json": json.dumps(old_claims, ensure_ascii=False, separators=(",", ":")),
            "prelisted_primary_candidate_urls_json": json.dumps(urls, ensure_ascii=False),
            "audit_question": "Does the date difference reflect announcement, weights, hosted, API access, revision, or an unresolved source error?",
            "audit_status": "NOT_STARTED_BY_CP47",
        })
        targets.append({"rank": rank, "source_row": int(row["source_row"]), "organization": row["organization"], "model": row["model"], "candidate_date": row["epoch_date"], "urls": urls})

    target_doc = {
        "schema_version": 1, "status": "predeclared_not_retrieved", "design": "design.json",
        "selection_uses_price_outcomes": False, "candidate_count": len(targets),
        "candidate_url_assignments": sum(len(t["urls"]) for t in targets),
        "distinct_url_count": len({u for t in targets for u in t["urls"]}), "targets": targets,
    }
    summary = {
        "checkpoint": 47, "delivery_scope": "event-claim migration and bounded audit preparation",
        "events_preserved": len(events), "original_fields_preserved_per_event": len(fields),
        "stage_labels_mapped": len(taxonomy),
        "channels": dict(sorted(Counter(r["normalized_channel"] for r in overlay).items())),
        "timing_semantics": dict(sorted(Counter(r["timing_semantics"] for r in overlay).items())),
        "source_date_basis_classes": dict(sorted(Counter(r["source_date_basis_class"] for r in overlay).items())),
        "candidates_preserved": len(candidates), "eligible_priority_candidates": len(ranked),
        "selected_candidates": len(sample), "selected_source_rows": [int(r["source_row"]) for r in selected],
        "selected_dispositions": dict(Counter(r["disposition"] for r in selected)),
        "candidate_url_assignments": target_doc["candidate_url_assignments"],
        "distinct_prelisted_urls": target_doc["distinct_url_count"],
        "new_official_sources_retrieved": 0, "new_exact_revisions_verified": 0,
        "new_access_dates_verified": 0, "new_causal_ready_events": 0,
        "data_migration_gate": "PASS", "primary_source_audit_gate": "NOT_STARTED_BY_CP47",
        "historical_point_in_time_gate": "UNASSESSED_BY_CP47",
        "limits": "Inherited evidence classifications are preserved; blank fields mean unmapped here, not absent evidence. No new causal or price-effect conclusion; CP48 requires a prior committed design.",
    }
    output = {
        "event_claim_overlay.csv.gz": csvbytes(overlay, [*fields, *EXTRA], True),
        "candidate_priority.csv.gz": csvbytes(priorities, [*candidate_fields, "priority_rank", "selected_cp48", "selection_reason", "source_audit_status"], True),
        "priority_sample.csv": csvbytes(sample, list(sample[0])),
        "cp48_targets.json": jbytes(target_doc),
        "summary.json": jbytes(summary),
    }
    paths = [*design["inputs"].values(), "data/collection_47/design.json", "data/collection_47/stage_taxonomy.json"]
    manifest = {
        "checkpoint": 47, "baseline_commit": design["baseline_commit"],
        "external_source_retrieval": False,
        "inputs": [{"path": name, "bytes": len((ROOT / name).read_bytes()), "sha256": sha256((ROOT / name).read_bytes()).hexdigest()} for name in paths],
        "outputs": [{"file": name, "bytes": len(raw), "sha256": sha256(raw).hexdigest()} for name, raw in output.items()],
        "verification_scope": "Record preservation, explicit stage taxonomy, unknown gates and deterministic source-priority selection; no primary-source recertification.",
    }
    output["manifest.json"] = jbytes(manifest)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    outputs = build()
    for name, raw in outputs.items():
        target = HERE / name
        if args.check or name == "cp48_targets.json":
            if not target.exists() or target.read_bytes() != raw:
                raise SystemExit(f"Deterministic mismatch: {name}")
        else:
            target.write_bytes(raw)
    print(json.dumps({"status": "PASS", "mode": "check" if args.check else "build", "outputs": len(outputs), "events": 292, "new_source_retrieval": False}))


if __name__ == "__main__":
    main()
