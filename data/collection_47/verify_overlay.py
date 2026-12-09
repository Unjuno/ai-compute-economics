"""Independent CP47 semantic/preservation verification; no builder import.

Checks stored source claims and conservative gates, not live primary documents.
No network. Python 3.11+ standard library.
"""
from collections import Counter
import csv
from datetime import date
import gzip
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def load(path):
    handle = gzip.open(path, "rt", encoding="utf-8", newline="") if path.suffix == ".gz" else path.open(encoding="utf-8", newline="")
    with handle:
        return list(csv.DictReader(handle))


def main():
    manifest = json.loads((HERE / "manifest.json").read_bytes())
    for entry in manifest["inputs"]:
        raw = (ROOT / entry["path"]).read_bytes()
        assert len(raw) == entry["bytes"] and sha256(raw).hexdigest() == entry["sha256"], entry["path"]
    for entry in manifest["outputs"]:
        raw = (HERE / entry["file"]).read_bytes()
        assert len(raw) == entry["bytes"] and sha256(raw).hexdigest() == entry["sha256"], entry["file"]
    design = json.loads((HERE / "design.json").read_bytes())
    rules = json.loads((HERE / "stage_taxonomy.json").read_bytes())["stage_rules"]
    events = load(ROOT / design["inputs"]["events"])
    impacts = {r["event_id"]: r for r in load(ROOT / design["inputs"]["impact_context"])}
    candidates = load(ROOT / design["inputs"]["candidates"])
    overlay = load(HERE / "event_claim_overlay.csv.gz")
    priority = load(HERE / "candidate_priority.csv.gz")
    sample = load(HERE / "priority_sample.csv")
    targets = json.loads((HERE / "cp48_targets.json").read_bytes())
    summary = json.loads((HERE / "summary.json").read_bytes())
    assert len(events) == len(overlay) == len(impacts) == 292
    assert len(candidates) == len(priority) == 890
    assert len({r["event_id"] for r in overlay}) == 292
    assert len({r["source_row"] for r in priority}) == 890
    assert {r["event_stage"] for r in events} == set(rules) and len(rules) == 36
    event_map = {r["event_id"]: r for r in events}
    blank_fields = ["exact_revision_id", "source_actual_capture_utc", "source_publication_utc", "source_raw_body_sha256", "verified_access_start_utc", "service_region", "service_tier", "tariff_effective_utc"]
    original_field_checks = 0
    for source, stored in zip(events, overlay):
        for key, value in source.items():
            assert stored[key] == value, (source["event_id"], key)
            original_field_checks += 1
            if key in impacts[source["event_id"]]:
                assert impacts[source["event_id"]][key] == value
        for key, source_key in [("normalized_channel", "channel"), ("normalized_access_stage", "access_stage"), ("timing_semantics", "timing_semantics"), ("access_population_claim", "access_population_claim")]:
            assert stored[key] == rules[source["event_stage"]][source_key]
        assert all(stored[name] == "" for name in blank_fields)
        assert stored["new_source_verification_by_cp47"] == "False"
        assert stored["causal_readiness_gate"] == "NOT_ESTABLISHED"
        assert all(stored[k] == "UNASSESSED_BY_CP47" for k in ["exact_revision_gate", "source_clock_gate", "price_effective_gate"])
        assert stored["unknown_field_interpretation"] == "not_mapped_by_CP47_not_evidence_of_absence"
        assert stored["date_precision"] == "day_recorded_time_and_timezone_unmapped"
        assert stored["legacy_attribution_gate"] == impacts[source["event_id"]]["attribution_gate"]
        assert stored["legacy_causal_effect"] == impacts[source["event_id"]]["causal_effect"] == "not_identified"
        if "by_date" in source["event_stage"]:
            assert stored["timing_semantics"] == "upper_bound_day"
        if source["event_stage"] in {"legacy_open_announcement", "announcement_only"}:
            assert stored["normalized_channel"] == "announcement" and stored["timing_semantics"] == "no_access_start_inference"
        if source["event_stage"] == "announcement_or_rollout":
            assert stored["timing_semantics"] == "ambiguous"
        if source["event_stage"] in {"model_release_index_date", "model_card_reported_release", "developer_model_release", "service_release"}:
            assert stored["normalized_channel"] == "unspecified"
        if source["date_basis"] == "visible_date_metadata_conflict":
            assert stored["source_date_basis_class"] == "date_conflict_retained"
        linked = [r["source_row"] for r in candidates if source["event_id"] in r["registry_context_event_ids"].split(";")]
        mismatched = [r["source_row"] for r in candidates if r["disposition"] == "HOLD_DATE_MISMATCH" and source["event_id"] in r["same_org_model_other_event_ids"].split(";")]
        assert stored["linked_candidate_rows"] == ";".join(linked)
        assert stored["date_mismatch_candidate_rows"] == ";".join(mismatched)

    # Independent ordering: ascending ID tie break, then stable date sort, then
    # concatenate disposition strata in the frozen priority sequence.
    sorted_ids = sorted(candidates, key=lambda r: int(r["source_row"]))
    sorted_dates = sorted(sorted_ids, key=lambda r: date.fromisoformat(r["epoch_date"]), reverse=True)
    expected = []
    for disposition in design["priority"]["eligible_dispositions_in_priority_order"]:
        expected += [r for r in sorted_dates if r["disposition"] == disposition]
    rank_map = {r["source_row"]: str(i) for i, r in enumerate(expected, 1)}
    selected = expected[:design["priority"]["maximum_candidates"]]
    selected_ids = [r["source_row"] for r in selected]
    assert selected_ids == [r["source_row"] for r in sample]
    assert selected_ids == [str(r["source_row"]) for r in targets["targets"]]
    assert len(selected) == 12 and all(r["disposition"] == "HOLD_DATE_MISMATCH" for r in selected)
    assert selected_ids == ["13", "125", "244", "301", "308", "392", "394", "423", "626", "662", "721", "778"]
    assert len(expected) == 805
    for original, stored in zip(candidates, priority):
        assert all(stored[k] == v for k, v in original.items())
        assert stored["priority_rank"] == rank_map.get(original["source_row"], "")
        assert stored["selected_cp48"] == str(original["source_row"] in selected_ids)
        assert stored["source_audit_status"] == "NOT_STARTED_BY_CP47"
    for rank, (candidate, row, target) in enumerate(zip(selected, sample, targets["targets"]), 1):
        assert int(row["rank"]) == target["rank"] == rank
        assert row["candidate_date"] == candidate["epoch_date"] == target["candidate_date"]
        assert row["candidate_accessibility"] == candidate["epoch_accessibility"]
        assert row["original_candidate_urls_json"] == candidate["source_urls_json"]
        assert row["audit_status"] == "NOT_STARTED_BY_CP47"
        claims = json.loads(row["registered_claims_json"])
        assert [r["event_id"] for r in claims] == candidate["same_org_model_other_event_ids"].split(";")
        for claim in claims:
            assert all(event_map[claim["event_id"]][k] == v for k, v in claim.items())
        urls = []
        for url in json.loads(candidate["source_urls_json"]) + [event_map[c["event_id"]]["source_url"] for c in claims]:
            allowed = design["priority"]["allowed_source_prefixes"].get(candidate["organization"], [])
            if any(url.startswith(prefix) for prefix in allowed) and url not in urls and len(urls) < 2:
                urls.append(url)
        assert json.loads(row["prelisted_primary_candidate_urls_json"]) == urls == target["urls"]
        assert len(urls) <= 2
    assert targets["candidate_url_assignments"] == sum(len(t["urls"]) for t in targets["targets"]) == 21
    assert targets["distinct_url_count"] == len({url for t in targets["targets"] for url in t["urls"]}) == 18
    assert targets["selection_uses_price_outcomes"] is False
    assert summary["channels"] == dict(Counter(r["normalized_channel"] for r in overlay))
    assert summary["timing_semantics"] == dict(Counter(r["timing_semantics"] for r in overlay))
    assert summary["source_date_basis_classes"] == dict(Counter(r["source_date_basis_class"] for r in overlay))
    assert summary["events_preserved"] == 292 and summary["candidates_preserved"] == 890
    assert summary["eligible_priority_candidates"] == 805
    for key in ["new_official_sources_retrieved", "new_exact_revisions_verified", "new_access_dates_verified", "new_causal_ready_events"]:
        assert summary[key] == 0
    assert summary["data_migration_gate"] == "PASS" and summary["primary_source_audit_gate"] == "NOT_STARTED_BY_CP47"
    assert design["execution"]["cp48_not_started"] is True
    assert manifest["external_source_retrieval"] is False
    print(json.dumps({"status": "PASS", "event_rows": len(overlay), "original_event_field_checks": original_field_checks, "candidate_rows": len(priority), "stage_rules": len(rules), "selected_candidates": len(sample), "prelisted_unique_urls": 18, "new_primary_sources_verified": 0, "scope": "Preservation, taxonomy, conservative gates and queue; not primary-source/causal certification."}, indent=2))


if __name__ == "__main__":
    main()
