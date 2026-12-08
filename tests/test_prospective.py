"""Consequential provenance/time/coverage boundaries, with synthetic offline data."""
import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest
import urllib.error
from unittest import mock

from src import prospective as p


class TickingClock:
    def __init__(self, first="2026-12-14T06:00:00Z", step_seconds=1):
        self.value = p.parse_time(first)
        self.step = dt.timedelta(seconds=step_seconds)

    def __call__(self):
        result = self.value
        self.value += self.step
        return result


def btc_body(first="2026-12-07", missing=None, null_metric=None):
    start = dt.date.fromisoformat(first)
    rows = []
    for i in range(7):
        if i == missing:
            continue
        rows.append({"asset": "btc", "time": str(start + dt.timedelta(days=i)) + "T00:00:00.000000000Z",
                     "HashRate": None if i == null_metric else "1000000000", "PriceUSD": "60000"})
    return {"data": rows}


def fake_fetch(body):
    def fetch(url, spec):
        return json.dumps(body).encode(), {"http_status": 200, "response_url": url}
    return fetch


class ProspectiveBoundaries(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="prospective-test-")
        self.store = Path(self.directory.name)

    def tearDown(self):
        self.directory.cleanup()

    def capture_btc(self, **kwargs):
        kwargs.setdefault("fetch", fake_fetch(btc_body()))
        kwargs.setdefault("clock", TickingClock())
        return p.capture(self.store, "coinmetrics_btc", kwargs.pop("week", "2026-12-13"), **kwargs)

    def test_plan_boundaries_and_pilot(self):
        weeks = p.planned_weeks()
        self.assertEqual(len(weeks), 52)
        self.assertEqual(weeks[3], "2027-01-03")
        self.assertEqual(weeks[-1], "2027-12-05")
        self.assertTrue(all(dt.date.fromisoformat(x).weekday() == 6 for x in weeks))

    def test_future_scheduled_capture_rejected_before_any_fetch(self):
        fetch = mock.Mock()
        with self.assertRaisesRegex(p.CaptureError, "scheduled_week_not_closed"):
            self.capture_btc(clock=TickingClock("2026-12-08T12:00:00Z"), fetch=fetch)
        fetch.assert_not_called()
        self.assertFalse(list((self.store / "receipts").glob("*.json")))

    def test_invalid_calendar_label_rejected(self):
        for week in ("2026-12-12", "2026-12-06", "2027-12-12"):
            with self.assertRaisesRegex(p.CaptureError, "week_outside_plan"):
                self.capture_btc(week=week)

    def test_ad_hoc_does_not_count_as_weekly(self):
        self.capture_btc(week=None)
        state = p.status(self.store, p.parse_time("2026-12-14T07:00:00Z"))
        self.assertEqual(state["ad_hoc_attempts"], 1)
        self.assertEqual(state["successful_slots"], 0)
        self.assertFalse(state["pilot_complete"])

    def test_duplicate_payload_has_distinct_receipts_and_one_slot(self):
        first = self.capture_btc()
        second = self.capture_btc(clock=TickingClock("2026-12-14T07:00:00Z"))
        self.assertNotEqual(first["receipt_sha256"], second["receipt_sha256"])
        self.assertEqual(len(list((self.store / "blobs").glob("*.json"))), 1)
        check = p.verify(self.store)
        self.assertEqual(check["receipts"], 2)
        state = p.status(self.store, p.parse_time("2026-12-14T08:00:00Z"))
        selected = [x for x in state["slots"] if x["state"] == "complete"]
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0]["attempts"], 2)
        self.assertEqual(selected[0]["selected_receipt_sha256"], first["receipt_sha256"])

    def test_network_error_receipt_and_successful_retry_both_retained(self):
        def fails(url, spec):
            raise urllib.error.URLError("do-not-store-secret-exception-text")
        failure = self.capture_btc(fetch=fails)
        self.assertEqual(failure["status"], "failed")
        self.assertEqual(failure["error_code"], "URLError")
        self.assertNotIn("secret", Path(failure["receipt_file"]).read_text())
        self.assertIsNone(failure["available_to_analysis_utc"])
        self.capture_btc(clock=TickingClock("2026-12-14T07:00:00Z"))
        self.assertEqual(p.verify(self.store)["receipts"], 2)
        self.assertEqual(p.status(self.store, p.parse_time("2026-12-14T08:00:00Z"))["successful_slots"], 1)

    def test_missing_or_null_values_do_not_become_zero_or_success(self):
        receipt = self.capture_btc(fetch=fake_fetch(btc_body(missing=2, null_metric=4)))
        self.assertEqual(receipt["status"], "captured")
        self.assertEqual(receipt["metadata"]["coverage"], "partial")
        self.assertEqual(receipt["metadata"]["missing_dates"], ["2026-12-09"])
        self.assertEqual(receipt["metadata"]["missing_metrics"], [{"date": "2026-12-11", "metric": "HashRate"}])
        self.assertEqual(p.status(self.store, p.parse_time("2026-12-14T08:00:00Z"))["successful_slots"], 0)

    def test_daily_close_not_available_at_start_of_day(self):
        receipt = self.capture_btc(clock=TickingClock("2026-12-13T23:59:59.500000Z", 0))
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(receipt["error_code"], "btc_unclosed_day")

    def test_late_receipt_keeps_real_timestamp_and_not_weekly_success(self):
        receipt = self.capture_btc(clock=TickingClock("2026-12-16T00:01:00Z"))
        self.assertEqual(receipt["timeliness"], "late")
        self.assertTrue(receipt["available_to_analysis_utc"].startswith("2026-12-16"))
        state = p.status(self.store, p.parse_time("2026-12-16T01:00:00Z"))
        self.assertEqual(state["successful_slots"], 0)

    def test_request_started_on_time_but_finished_late_is_late(self):
        receipt = self.capture_btc(clock=TickingClock("2026-12-15T23:59:57Z"))
        self.assertEqual(receipt["timeliness"], "late")

    def test_as_of_filters_future_availability(self):
        receipt = self.capture_btc()
        state = p.status(self.store, p.parse_time(receipt["started_utc"]))
        self.assertEqual(state["successful_slots"], 0)

    def test_missing_closure_after_deadline_only_and_no_duplicate(self):
        with self.assertRaisesRegex(p.CaptureError, "capture_window_not_finished"):
            p.close_missing(self.store, "2026-12-13", clock=TickingClock())
        receipts = p.close_missing(self.store, "2026-12-13", clock=TickingClock("2026-12-16T01:00:00Z"))
        self.assertEqual(len(receipts), 3)
        self.assertTrue(all(r["status"] == "missing" for r in receipts))
        self.assertEqual(p.close_missing(self.store, "2026-12-13", clock=TickingClock("2026-12-16T02:00:00Z")), [])
        self.assertEqual(p.verify(self.store)["receipts"], 3)

    def test_successful_slot_never_gets_missing_closure(self):
        self.capture_btc()
        closures = p.close_missing(self.store, "2026-12-13", clock=TickingClock("2026-12-16T01:00:00Z"))
        self.assertEqual(len(closures), 2)
        self.assertNotIn("coinmetrics_btc", [r["source"] for r in closures])

    def test_payload_tamper_detected(self):
        receipt = self.capture_btc()
        blob = self.store / "blobs" / (receipt["requests"][0]["body_sha256"] + ".json")
        blob.write_bytes(blob.read_bytes().replace(b"60000", b"90000"))
        with self.assertRaisesRegex(p.CaptureError, "blob_hash_size_mismatch"):
            p.verify(self.store)

    def test_receipt_tamper_detected(self):
        receipt = self.capture_btc()
        path = Path(receipt["receipt_file"])
        body = json.loads(path.read_bytes())
        body["available_to_analysis_utc"] = body["started_utc"]
        path.write_bytes(p.encode(body))
        with self.assertRaisesRegex(p.CaptureError, "receipt_hash_mismatch"):
            p.verify(self.store)

    def test_rehashed_forged_metadata_detected_by_replay(self):
        receipt = self.capture_btc()
        path = Path(receipt["receipt_file"])
        body = json.loads(path.read_bytes())
        body["metadata"]["daily_rows"] = 999
        path.unlink()
        p.save_receipt(self.store, body)
        with self.assertRaisesRegex(p.CaptureError, "receipt_payload_metadata_mismatch"):
            p.verify(self.store)

    def test_immutable_write_refuses_overwrite(self):
        path = self.store / "keep.json"
        p.immutable_write(path, b"original")
        with self.assertRaisesRegex(p.CaptureError, "immutable_file_conflict"):
            p.immutable_write(path, b"changed")
        self.assertEqual(path.read_bytes(), b"original")

    def test_frozen_repository_cannot_be_raw_store(self):
        with self.assertRaisesRegex(p.CaptureError, "outside_repository"):
            p.safe_store(p.ROOT / "data/collection_44/new")
        (self.store / "blobs").symlink_to(p.ROOT / "data/collection_44", target_is_directory=True)
        with self.assertRaisesRegex(p.CaptureError, "store_subdirectory_symlink"):
            p.safe_store(self.store)

    def test_byte_bound_and_invalid_json_fail_with_receipts(self):
        spec = p.load_sources()["coinmetrics_btc"]
        def huge(url, source):
            return b"x" * (spec["max_response_bytes"] + 1), {"http_status": 200, "response_url": url}
        receipt = self.capture_btc(fetch=huge)
        self.assertEqual(receipt["error_code"], "response_too_large")
        def invalid(url, source):
            return b"not json", {"http_status": 200, "response_url": url}
        receipt2 = self.capture_btc(fetch=invalid, clock=TickingClock("2026-12-14T07:00:00Z"))
        self.assertEqual(receipt2["status"], "failed")
        self.assertEqual(receipt2["error_code"], "JSONDecodeError")
        self.assertEqual(p.verify(self.store)["receipts"], 2)

    def test_cross_host_or_changed_response_url_rejected(self):
        spec = p.load_sources()["coinmetrics_btc"]
        for url in ("http://community-api.coinmetrics.io/path", "https://evil.example/path", "https://x:y@community-api.coinmetrics.io/path"):
            with self.assertRaises(p.CaptureError):
                p.validate_url(url, spec)
        def redirect(url, spec):
            return b"{}", {"http_status": 200, "response_url": "https://community-api.coinmetrics.io/other"}
        receipt = self.capture_btc(fetch=redirect)
        self.assertEqual(receipt["error_code"], "response_url_changed")

    def test_btc_wrong_asset_duplicate_date_and_pagination_rejected(self):
        variants = []
        wrong = btc_body(); wrong["data"][0]["asset"] = "eth"; variants.append((wrong, "btc_asset_identity"))
        duplicate = btc_body(); duplicate["data"].append(duplicate["data"][0]); variants.append((duplicate, "btc_day_identity"))
        paged = btc_body(); paged["next_page_token"] = "next"; variants.append((paged, "btc_unexpected_pagination"))
        for body, error in variants:
            receipt = self.capture_btc(fetch=fake_fetch(body))
            self.assertEqual(receipt["error_code"], error)

    def test_aws_exact_version_and_source_dates_are_separate(self):
        version = "20261204184017"
        index = {"offerCode": "AmazonBedrock", "currentVersion": version, "versions": {version: {
            "offerVersionUrl": f"/offers/v1.0/aws/AmazonBedrock/{version}/index.json",
            "versionEffectiveBeginDate": "2026-12-01T00:00:00Z", "versionEffectiveEndDate": ""}}}
        body = {"offerCode": "AmazonBedrock", "version": version, "publicationDate": "2026-12-04T18:40:17Z",
                "products": {"s": {"sku": "s", "attributes": {"regionCode": "us-east-1"}}},
                "terms": {"OnDemand": {"s": {"o": {"effectiveDate": "2026-12-01T00:00:00Z",
                          "priceDimensions": {"p": {"pricePerUnit": {"USD": "0.01"}, "unit": "1K tokens"}}}}}}}
        urls = []
        def fetch(url, spec):
            urls.append(url)
            return json.dumps(index if len(urls) == 1 else body).encode(), {"http_status": 200, "response_url": url}
        receipt = p.capture(self.store, "aws_bedrock_us_east_1", "2026-12-13", fetch=fetch, clock=TickingClock())
        self.assertEqual(receipt["status"], "captured")
        self.assertIn(f"/{version}/us-east-1/", urls[1])
        self.assertNotEqual(receipt["available_to_analysis_utc"], receipt["metadata"]["source_publication_utc"])
        self.assertEqual(p.verify(self.store)["distinct_payload_blobs"], 2)
        body["version"] = "20261204184018"
        self.assertRaisesRegex(p.CaptureError, "version_mismatch", p.describe_payload, "aws", [index, body], "2026-12-13", p.parse_time(receipt["started_utc"]))

    def test_litellm_pin_and_commit_time_not_effective_price_time(self):
        sha = "a" * 40
        commit = [{"sha": sha, "commit": {"committer": {"date": "2026-12-14T05:00:00Z"}}}]
        count = 0
        def fetch(url, spec):
            nonlocal count
            count += 1
            return json.dumps(commit if count == 1 else {"test": {"input_cost_per_token": 0.0001}}).encode(), {"http_status": 200, "response_url": url}
        receipt = p.capture(self.store, "litellm_catalog", "2026-12-13", fetch=fetch, clock=TickingClock())
        self.assertEqual(receipt["metadata"]["source_version"], sha)
        self.assertEqual(receipt["metadata"]["source_effective_labels"], [])
        self.assertIsNone(receipt["metadata"]["source_publication_utc"])
        self.assertEqual(p.verify(self.store)["receipts"], 1)

    def test_malformed_shapes_preserve_failure_receipts_and_next_source(self):
        version = "20261204184017"
        index = {"offerCode": "AmazonBedrock", "currentVersion": version, "versions": {version: {
            "offerVersionUrl": f"/offers/v1.0/aws/AmazonBedrock/{version}/index.json"}}}
        count = 0
        def malformed_aws(url, spec):
            nonlocal count
            count += 1
            return json.dumps(index if count == 1 else []).encode(), {"http_status": 200, "response_url": url}
        aws = p.capture(self.store, "aws_bedrock_us_east_1", "2026-12-13", fetch=malformed_aws, clock=TickingClock())
        self.assertEqual(aws["error_code"], "aws_payload_shape")
        lite = p.capture(self.store, "litellm_catalog", "2026-12-13", fetch=fake_fetch([None]), clock=TickingClock())
        self.assertEqual(lite["error_code"], "catalog_commit_count")
        btc_bad = self.capture_btc(fetch=fake_fetch({"data": [None]}))
        self.assertEqual(btc_bad["error_code"], "btc_row_shape")
        btc_ok = self.capture_btc()
        self.assertEqual(btc_ok["status"], "captured")
        self.assertEqual(p.verify(self.store)["receipts"], 4)

    def test_pinned_runtime_and_config_bytes_are_verified(self):
        receipt = self.capture_btc()
        archive = self.store / "software" / (receipt["collector_sha256"] + ".py")
        self.assertEqual(p.digest(archive.read_bytes()), receipt["collector_sha256"])
        archive.write_bytes(b"changed code")
        with self.assertRaisesRegex(p.CaptureError, "runtime_archive_hash_mismatch"):
            p.verify(self.store)

    def test_configuration_change_requires_original_pinned_verifier(self):
        self.capture_btc()
        other = self.store / "changed_config.json"
        other.write_bytes(p.CONFIG.read_bytes() + b"\n")
        with mock.patch.object(p, "CONFIG", other):
            with self.assertRaisesRegex(p.CaptureError, "configuration_revision_requires_pinned_verifier"):
                p.verify(self.store)


if __name__ == "__main__":
    unittest.main()
