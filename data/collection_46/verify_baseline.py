"""Independent CP46 receipt/clock/calendar/raw-cache checks; no builder import."""
from pathlib import Path
import argparse
import datetime as dt
from decimal import Decimal
import hashlib
import json
import urllib.parse

HERE = Path(__file__).resolve().parent
UTC = dt.timezone.utc

def hash_bytes(b):
    return hashlib.sha256(b).hexdigest()

def stamp(s):
    x = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    assert x.utcoffset() == dt.timedelta(0)
    return x

def verify(cache=None):
    manifest = json.loads((HERE / "baseline_manifest.json").read_bytes())
    for entry in manifest["inputs"] + manifest["outputs"]:
        b = (HERE / entry["file"]).read_bytes()
        assert len(b) == entry["bytes"] and hash_bytes(b) == entry["sha256"], entry["file"]
    summary = json.loads((HERE / "baseline_summary.json").read_bytes())
    envelope = json.loads((HERE / "source_receipts.json").read_bytes())
    entries = envelope["receipts"]
    expected_sources = {"aws_bedrock_us_east_1", "coinmetrics_btc", "litellm_catalog"}
    assert {e["receipt"]["source"] for e in entries} == expected_sources and len(entries) == 3
    first = dt.date.fromisoformat(summary["first_week_ending_utc"])
    last = dt.date.fromisoformat(summary["last_week_ending_utc"])
    assert first.weekday() == last.weekday() == 6 and (last - first).days == 51 * 7
    assert summary["planned_weeks"] == 52
    assert summary["scheduled_weekly_receipts"] == summary["pilot_completed_weeks"] == summary["prospective_predictions"] == 0
    seen, blobs, total, raw_checked = set(), {}, 0, 0
    for entry in entries:
        r = entry["receipt"]
        b = (json.dumps(r, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
        assert hash_bytes(b) == entry["receipt_sha256"]
        assert r["attempt_id"] not in seen
        seen.add(r["attempt_id"])
        assert r["kind"] == "ad_hoc" and r["week_label_utc"] is None and r["timeliness"] == "ad_hoc"
        assert r["status"] == "captured" and r["metadata"]["coverage"] == "complete"
        start, finish = stamp(r["started_utc"]), stamp(r["finished_utc"])
        assert start <= finish and finish.date() < first
        assert r["available_to_analysis_utc"] == r["finished_utc"]
        for folder, field, suffix in [("captured_software", "collector_sha256", ".py"), ("captured_configs", "source_config_sha256", ".json")]:
            assert hash_bytes((HERE / folder / (r[field] + suffix)).read_bytes()) == r[field]
        previous = start
        payloads = []
        for number, request in enumerate(r["requests"]):
            assert previous <= stamp(request["started_utc"]) <= stamp(request["finished_utc"]) <= finish
            previous = stamp(request["finished_utc"])
            assert request["status"] == "captured" and request["http_status"] == 200
            assert request["response_url"] == request["url"]
            url = urllib.parse.urlsplit(request["url"])
            assert url.scheme == "https" and not url.fragment and not url.username and not url.password
            if r["source"] == "aws_bedrock_us_east_1":
                version = r["metadata"]["source_version"]
                expected_path = "/offers/v1.0/aws/AmazonBedrock/index.json" if number == 0 else f"/offers/v1.0/aws/AmazonBedrock/{version}/us-east-1/index.json"
                assert url.netloc == "pricing.us-east-1.amazonaws.com" and url.path == expected_path and not url.query
            elif r["source"] == "coinmetrics_btc":
                assert url.netloc == "community-api.coinmetrics.io" and url.path == "/v4/timeseries/asset-metrics"
                assert urllib.parse.parse_qs(url.query) == {"assets": ["btc"], "metrics": ["HashRate,PriceUSD"], "frequency": ["1d"], "start_time": ["2026-12-01"], "end_time": ["2026-12-07"], "page_size": ["100"]}
            elif number == 0:
                assert url.netloc == "api.github.com" and url.path == "/repos/BerriAI/litellm/commits"
                assert urllib.parse.parse_qs(url.query) == {"path": ["model_prices_and_context_window.json"], "per_page": ["1"]}
            else:
                assert url.netloc == "raw.githubusercontent.com" and url.path == f"/BerriAI/litellm/{r['metadata']['source_version']}/model_prices_and_context_window.json" and not url.query
            blobs[request["body_sha256"]] = request["bytes"]
            if cache:
                raw = (Path(cache) / "blobs" / (request["body_sha256"] + ".json")).read_bytes()
                assert hash_bytes(raw) == request["body_sha256"] and len(raw) == request["bytes"]
                payloads.append(json.loads(raw))
                raw_checked += 1
        source = r["source"]
        if source == "coinmetrics_btc":
            raw = (HERE / "coinmetrics_btc_baseline.json").read_bytes()
            request = r["requests"][0]
            assert hash_bytes(raw) == request["body_sha256"] and len(raw) == request["bytes"]
            rows = json.loads(raw)["data"]
            assert len(rows) == r["metadata"]["daily_rows"] == 7
            days = []
            for row in rows:
                assert row["asset"] == "btc"
                day = stamp(row["time"])
                assert day.time() == dt.time(0) and day + dt.timedelta(days=1) <= start
                days.append(day.date())
                for metric in ("HashRate", "PriceUSD"):
                    value = Decimal(row[metric]); assert value.is_finite() and value > 0
            assert sorted(days) == [dt.date(2026, 12, 1) + dt.timedelta(days=i) for i in range(7)]
            assert sorted(row["time"] for row in rows) == r["metadata"]["source_observation_labels"]
            assert stamp(r["metadata"]["observation_begin_utc"]) == dt.datetime(2026, 12, 1, tzinfo=UTC)
            assert stamp(r["metadata"]["observation_end_utc_exclusive"]) == dt.datetime(2026, 12, 8, tzinfo=UTC)
        elif payloads and source == "aws_bedrock_us_east_1":
            index, body = payloads
            assert index["currentVersion"] == body["version"] == r["metadata"]["source_version"]
            assert body["publicationDate"] == r["metadata"]["source_publication_utc"]
            count = sum(len(term["priceDimensions"]) for terms in body["terms"]["OnDemand"].values() for term in terms.values())
            assert count == r["metadata"]["rate_rows"]
            assert len(body["products"]) == r["metadata"]["product_rows"]
        elif payloads and source == "litellm_catalog":
            commit, body = payloads
            assert commit[0]["sha"] == r["metadata"]["source_version"]
            assert len(body) == r["metadata"]["catalog_keys"]
            assert sum(isinstance(v, dict) and ("input_cost_per_token" in v or "output_cost_per_token" in v) for v in body.values()) == r["metadata"]["token_price_key_rows"]
        expected = next(x for x in summary["sources"] if x["source"] == source)
        assert expected["receipt_sha256"] == entry["receipt_sha256"] and expected["metadata"] == r["metadata"]
        total += 1
    assert summary["ad_hoc_receipts"] == summary["captured_complete_sources"] == total == 3
    assert len(blobs) == summary["raw_distinct_payloads"] == 5
    assert sum(blobs.values()) == summary["raw_payload_bytes"]
    return {"status": "PASS", "receipt_bodies": total, "recorded_payloads": len(blobs), "optional_cache_payloads_verified": raw_checked,
            "btc_daily_rows": 7, "scheduled_weeks_observed": 0,
            "limits": "Integrity, arithmetic, schema and local clock ordering; no trusted timestamp or real-time predictive performance certification"}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.cache), indent=2))
