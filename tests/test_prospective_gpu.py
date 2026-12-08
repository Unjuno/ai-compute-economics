"""GPU quantity/offer provenance, missingness and source-overlap boundaries."""
import copy
import datetime as dt
from decimal import Decimal
import json
from pathlib import Path
import tempfile
import unittest
import urllib.error

from src import prospective as p
from src import prospective_gpu as g


class Clock:
    def __init__(self, first="2026-12-08T12:00:00Z"):
        self.value = p.parse_time(first)

    def __call__(self):
        value = self.value
        self.value += dt.timedelta(seconds=2)
        return value


def fixture():
    result = {kind: {"status": "success", "data": {"resultType": "matrix", "result": []}} for kind in ("count", "p50")}
    for model in ("A100 SXM4", "H100 SXM"):
        for state in ("yes", "no"):
            for bundle, weight, price in (("1-3", "10", "2"), ("4-7", "30", "4")):
                metric = {"gpu_name": model, "rented": state, "verified": "yes", "datacenter": "yes",
                          "gpu_count_range": bundle, "instance": "vastai-exporter:8622", "job": "vastai"}
                stamps = [int(p.parse_time(f"2026-12-{day:02d}T00:00:00Z").timestamp()) for day in range(2, 9)]
                for kind, value in (("count", weight), ("p50", price)):
                    result[kind]["data"]["result"].append({"metric": dict(metric), "values": [[stamp, value] for stamp in stamps]})
    return result


def fake_fetch(payloads):
    def fetch(url, spec):
        kind = "count" if "vastai_v2_gpu_count" in url else "p50"
        return json.dumps(payloads[kind]).encode(), {"http_status": 200, "response_url": url}
    return fetch


class GPUCaptureBoundaries(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="prospective-gpu-test-")
        self.store = Path(self.directory.name)

    def tearDown(self):
        self.directory.cleanup()

    def capture(self, payloads=None, **kwargs):
        kwargs.setdefault("fetch", fake_fetch(payloads or fixture()))
        kwargs.setdefault("clock", Clock())
        kwargs.setdefault("wait", lambda seconds: None)
        return g.capture(self.store, **kwargs)

    def test_weighted_stratum_proxy_and_missing_strata_are_explicit(self):
        receipt = self.capture()
        self.assertEqual(receipt["status"], "captured")
        self.assertEqual(receipt["metadata"]["coverage"], "complete_for_reported_strata")
        self.assertFalse(receipt["metadata"]["all_possible_count_strata_present"])
        for period in receipt["metadata"]["periods"]:
            self.assertEqual(Decimal(period["mean_observed_count"]), Decimal(40))
            self.assertEqual(Decimal(period["mean_daily_offer_proxy_usd_per_gpu_hour"]), Decimal("3.5"))
            self.assertEqual(period["missing_possible_stratum_day_count"], 28)
        self.assertEqual(g.verify(self.store)["distinct_payload_blobs"], 2)

    def test_missing_price_for_positive_count_withholds_proxy(self):
        data = fixture()
        data["p50"]["data"]["result"][0]["values"].pop(0)
        receipt = self.capture(data)
        self.assertEqual(receipt["metadata"]["coverage"], "partial")
        row = receipt["metadata"]["daily"][0]
        self.assertEqual(row["observed_count_sum"], "40")
        self.assertIsNone(row["offer_proxy_usd_per_gpu_hour"])
        self.assertEqual(len(row["positive_count_strata_without_valid_price"]), 1)

    def test_explicit_zero_weight_does_not_require_price(self):
        data = fixture()
        data["count"]["data"]["result"][0]["values"][0][1] = "0"
        data["p50"]["data"]["result"][0]["values"].pop(0)
        receipt = self.capture(data)
        row = receipt["metadata"]["daily"][0]
        self.assertEqual(row["zero_count_strata"], 1)
        self.assertEqual(row["observed_count_sum"], "30")
        self.assertEqual(Decimal(row["offer_proxy_usd_per_gpu_hour"]), Decimal(4))

    def test_sentinel_or_nonfinite_price_not_real_rate(self):
        for value in ("128", "NaN", "0", "-1"):
            data = fixture()
            data["p50"]["data"]["result"][0]["values"][0][1] = value
            receipt = self.capture(data)
            self.assertIsNone(receipt["metadata"]["daily"][0]["offer_proxy_usd_per_gpu_hour"])

    def test_missing_count_not_zero_and_orphan_price_withholds(self):
        data = fixture()
        data["count"]["data"]["result"][0]["values"].pop(0)
        receipt = self.capture(data)
        row = receipt["metadata"]["daily"][0]
        self.assertEqual(len(row["missing_count_strata"]), 5)
        self.assertEqual(row["zero_count_strata"], 0)
        self.assertEqual(len(row["orphan_price_strata"]), 1)
        self.assertIsNone(row["offer_proxy_usd_per_gpu_hour"])

    def test_overlapping_instances_not_double_counted(self):
        data = fixture()
        duplicate = copy.deepcopy(data["count"]["data"]["result"][0])
        duplicate["metric"]["instance"] = "other-instance"
        data["count"]["data"]["result"].append(duplicate)
        receipt = self.capture(data)
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(receipt["error_code"], "gpu_overlapping_source_stratum_day")
        self.assertEqual(g.verify(self.store)["receipts"], 1)

    def test_count_price_source_identity_mismatch_withholds(self):
        data = fixture()
        for series in data["p50"]["data"]["result"]:
            series["metric"]["job"] = "different-job"
        receipt = self.capture(data)
        self.assertEqual(receipt["metadata"]["coverage"], "partial")
        self.assertFalse(receipt["metadata"]["daily"][0]["source_identity_complete"])
        self.assertIsNone(receipt["metadata"]["periods"][0]["mean_daily_offer_proxy_usd_per_gpu_hour"])

    def test_day_labels_shift_back_from_evaluation_midnight(self):
        receipt = self.capture()
        self.assertEqual(receipt["metadata"]["observation_begin_utc"], "2026-12-01T00:00:00Z")
        self.assertEqual(receipt["metadata"]["observation_end_utc_exclusive"], "2026-12-08T00:00:00Z")
        data = fixture()
        data["count"]["data"]["result"][0]["values"][0][0] += 1
        self.assertEqual(self.capture(data)["error_code"], "gpu_midnight_identity")

    def test_two_requests_spacing_called_and_verified(self):
        waits = []
        receipt = self.capture(wait=waits.append)
        self.assertEqual(waits, [1.5])
        self.assertEqual(len(receipt["requests"]), 2)
        path = Path(receipt["receipt_file"])
        body = json.loads(path.read_bytes()); path.unlink()
        body["requests"][1]["started_utc"] = body["requests"][0]["finished_utc"]
        g.save(self.store, body)
        with self.assertRaisesRegex(p.CaptureError, "gpu_request_spacing"):
            g.verify(self.store)

    def test_failed_second_request_preserves_first_payload(self):
        fetch = fake_fetch(fixture())
        def fails_second(url, spec):
            if "vastai_v2_ondemand" in url:
                raise urllib.error.URLError("do-not-record-secret")
            return fetch(url, spec)
        receipt = self.capture(fetch=fails_second)
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(receipt["error_code"], "URLError")
        self.assertNotIn("secret", Path(receipt["receipt_file"]).read_text())
        self.assertEqual(g.verify(self.store)["distinct_payload_blobs"], 1)

    def test_future_week_does_not_call_network(self):
        def forbidden(url, spec):
            self.fail("Network called for future week")
        with self.assertRaisesRegex(p.CaptureError, "scheduled_week_not_closed"):
            self.capture(week="2026-12-13", fetch=forbidden)

    def test_raw_blob_and_metadata_tampering_detected(self):
        receipt = self.capture()
        path = self.store / "blobs" / (receipt["requests"][0]["body_sha256"] + ".json")
        path.write_bytes(path.read_bytes().replace(b'"10"', b'"90"'))
        with self.assertRaisesRegex(p.CaptureError, "gpu_body_hash_size"):
            g.verify(self.store)

    def test_gpu_extension_does_not_change_cp46_source_configuration(self):
        before = p.CONFIG.read_bytes()
        self.capture()
        self.assertEqual(p.CONFIG.read_bytes(), before)
        self.assertEqual(set(p.load_sources()), {"aws_bedrock_us_east_1", "coinmetrics_btc", "litellm_catalog"})

    def test_ad_hoc_baseline_not_scheduled_success(self):
        self.capture()
        report = g.status(self.store, p.parse_time("2026-12-08T13:00:00Z"))
        self.assertEqual(report["ad_hoc_attempts"], 1)
        self.assertEqual(report["successful_slots_for_reported_strata"], 0)
        self.assertFalse(report["pilot_complete"])

    def test_missing_closure_preserves_ad_hoc_and_cannot_backdate(self):
        self.capture()
        with self.assertRaisesRegex(p.CaptureError, "capture_window_not_finished"):
            g.close_missing(self.store, "2026-12-13", clock=Clock("2026-12-14T12:00:00Z"))
        closed = g.close_missing(self.store, "2026-12-13", clock=Clock("2026-12-16T12:00:00Z"))
        self.assertEqual(len(closed), 1)
        self.assertEqual(closed[0]["status"], "missing")
        self.assertEqual(g.close_missing(self.store, "2026-12-13", clock=Clock("2026-12-16T13:00:00Z")), [])
        self.assertEqual(g.verify(self.store)["receipts"], 2)

    def test_source_warning_not_silently_full_coverage(self):
        data = fixture()
        data["count"]["warnings"] = ["Partial response"]
        receipt = self.capture(data)
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(receipt["error_code"], "gpu_source_warnings_require_review")


if __name__ == "__main__":
    unittest.main()
