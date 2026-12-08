"""Independent CP45 checks, without importing the audit builder or collector."""
import argparse
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    args = parser.parse_args()
    manifest = json.loads((ROOT / "manifest.json").read_bytes())
    for entry in manifest["inputs"] + manifest["outputs"]:
        path = ROOT / entry["path"]
        assert path.parent == ROOT
        body = path.read_bytes()
        assert len(body) == entry["bytes"]
        assert hashlib.sha256(body).hexdigest() == entry["sha256"]
    capture = json.loads((ROOT / "source_receipts.json").read_bytes())
    evidence = json.loads((ROOT / "source_evidence.json").read_bytes())
    summary = json.loads((ROOT / "summary.json").read_bytes())
    records = capture["requests"]
    index = {row["request_id"]: row for row in records}
    assert len(index) == len(records) == capture["request_count"] == summary["formal_http_receipts"]
    assert len(records) <= capture["maximum_request_count"] == 16
    permitted = {"pricing.us-east-1.amazonaws.com", "prices.azure.com", "cloudbilling.googleapis.com", "docs.aws.amazon.com", "learn.microsoft.com", "docs.cloud.google.com", "cloud.google.com", "ai.google.dev"}
    for row in records:
        assert urlparse(row["url"]).scheme == "https"
        assert urlparse(row["url"]).hostname in permitted
        start, finish = [datetime.fromisoformat(row[key]) for key in ["started_utc", "finished_utc"]]
        assert start.tzinfo is not None and finish >= start
        assert row["bytes"] is None or 0 <= row["bytes"] <= capture["maximum_bytes_per_response"]
        if row["bytes"] is not None:
            assert len(row["sha256"]) == 64
        if row["status"] == "captured":
            assert row["http_status"] == 200
    for provider in evidence["providers"]:
        assert provider["fixed_revision_gate"] == "unmet"
        assert provider["historical_vintage"] == "not_certified"
        assert provider["invoice_price_gate"] == "unmet"
        for claim in provider["claims"]:
            assert claim["support_request_ids"]
            assert set(claim["support_request_ids"]) <= index.keys()
            assert claim["classification"] in {"observed", "documented", "inference", "uncertain"}
    assert summary["providers_audited"] == len(evidence["providers"]) == 3
    assert summary["anonymous_current_catalogue_provider_families"] == 2
    assert summary["fixed_revision_ready_provider_families"] == 0
    assert summary["certified_historical_vintage_provider_families"] == 0
    assert summary["google_catalogue_rows_acquired"] == 0
    assert index["google_catalog_unauthenticated_probe"]["http_status"] == summary["google_unauthenticated_api_status"] == 403
    assert index["google_catalog_unauthenticated_probe"]["observed"]["api_error_status"] == "PERMISSION_DENIED"
    empty = index["azure_wrong_service_filter"]
    assert empty["http_status"] == 200 and empty["observed"]["item_count"] == summary["azure_wrong_service_filter_rows"] == 0
    azure = [index[key]["observed"] for key in ["azure_openai_eastus", "azure_openai_gpt5_eastus"]]
    assert all(x["item_count"] > 0 and x["complete_for_exact_filter"] for x in azure)
    assert sum(x["item_count"] for x in azure) == summary["azure_total_rows_in_two_exact_filters"]
    for row in azure:
        assert sum(row["unit_counts"].values()) == row["item_count"]
        assert row["currency_codes"] == ["USD"] and row["regions"] == ["eastus"]
    assert summary["aws"] == index["aws_current_us_east_1"]["observed"]
    assert sum(summary["aws"]["unit_counts"].values()) == summary["aws"]["on_demand_rate_count"]
    assert summary["http_status_counts"] == dict(Counter(str(x["http_status"]) for x in records))
    assert summary["raw_response_bytes"] == sum(x["bytes"] or 0 for x in records)
    raw_count = 0
    if args.cache:
        for row in records:
            if row["cache_filename"] is None:
                continue
            body = (args.cache / row["cache_filename"]).read_bytes()
            assert len(body) == row["bytes"] and hashlib.sha256(body).hexdigest() == row["sha256"]
            raw_count += 1
            if row["request_id"].startswith("azure_") and row["kind"] == "data":
                doc = json.loads(body)
                items = doc["Items"]
                measured = row["observed"]
                assert len(items) == measured["item_count"]
                assert bool(doc["NextPageLink"]) == measured["next_page_present"]
                assert dict(Counter(x["unitOfMeasure"] for x in items)) == measured["unit_counts"]
                assert len({x["meterId"] for x in items}) == measured["meter_ids"]
                assert len({x["skuId"] for x in items}) == measured["sku_ids"]
                assert sum(x["retailPrice"] == 0 for x in items) == measured["zero_retail_price_rows"]
            if row["request_id"] == "aws_current_us_east_1":
                doc = json.loads(body)
                measured = row["observed"]
                assert len(doc["products"]) == measured["product_count"]
                units = Counter()
                for sku_terms in doc["terms"]["OnDemand"].values():
                    for term in sku_terms.values():
                        for rate in term["priceDimensions"].values():
                            units[rate["unit"]] += 1
                assert dict(units) == measured["unit_counts"]
                assert sum(units.values()) == measured["on_demand_rate_count"]
                assert sorted({key for p in doc["products"].values() for key in p["attributes"]}) == measured["attribute_names"]
                assert sum("modelId" in p["attributes"] for p in doc["products"].values()) == measured["products_with_modelId_attribute"] == 0
            if row["request_id"] == "google_catalog_unauthenticated_probe":
                assert json.loads(body)["error"]["status"] == "PERMISSION_DENIED"
    print(json.dumps({"status": "PASS", "manifest_entries": len(manifest["inputs"]) + len(manifest["outputs"]), "receipt_records": len(records), "provider_decisions": len(evidence["providers"]), "raw_bodies_checked": raw_count, "scope": "hashes, structural consistency and optional raw extraction; not source truth or causal identification"}))


if __name__ == "__main__":
    main()
