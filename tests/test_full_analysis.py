"""Tests for consequential boundaries and weighting in the full analysis.

Small fixtures have explicit known outcomes. The retained-source case uses the
actual latest event and source coverage rather than simulating a complete window.
"""
from __future__ import annotations

import unittest

from analysis import full


def observation(provider, series, date, price, *, clock="120000", promo=False):
    timestamp = date.replace("-", "") + clock
    return {
        "id": f"{provider}-{series}-{timestamp}",
        "provider": provider, "series": series, "model": series,
        "date": date, "timestamp": timestamp,
        "input": price, "output": price, "currency": "USD",
        "promo": promo, "anomaly": False,
        "archiveUrl": f"https://example.test/archive/{provider}/{series}/{timestamp}",
    }


def event(date="2025-01-01"):
    return {"event_id": "fixture-release", "announcement_date": date,
            "organization": "Independent", "model": "Fixture release"}


class FullAnalysisTests(unittest.TestCase):
    def test_actual_october_release_windows_are_right_censored(self):
        """Captures through Nov 2 cannot complete any Oct 17 +28/+42/+56 window."""
        payload, _ = full.source_payload(full.ROOT)
        rows = [r for r in payload["tokens"]["rows"] if r["date"] <= "2026-11-02"]
        # Freeze the audited historical cutoff even when live collection grows.
        self.assertEqual(max(r["date"] for r in rows), "2026-11-02")
        release = next(
            e for e in full.read_csv(full.ROOT / "data/events/model_releases.csv")
            if e["event_id"] == "deepseek-v4.1-flash-1017-20261017"
        )
        pairs, summaries = full.token_event_pairs(rows, [release])
        self.assertTrue(pairs, "The boundary check must include actual matched pairs")
        self.assertTrue(any(s["matched_series"] > 0 for s in summaries))
        self.assertTrue(all(not s["source_window_complete"] for s in summaries))
        self.assertTrue(all(not p["source_window_complete"] for p in pairs))
        self.assertTrue(all(s["source_last_capture_date"] == "2026-11-02" for s in summaries))

    def test_source_boundary_can_be_complete_while_a_provider_is_not(self):
        """An observation exactly on day 42 completes the source, not every provider."""
        rows = [
            observation("alpha", "a", "2024-12-31", 2),
            observation("alpha", "a", "2025-02-12", 1),
            observation("beta", "b", "2024-12-31", 2),
            observation("beta", "b", "2025-02-11", 1),
        ]
        pairs, summaries = full.token_event_pairs(rows, [event()], windows=(42,))
        by_provider = {p["provider"]: p for p in pairs}
        self.assertTrue(by_provider["alpha"]["source_window_complete"])
        self.assertTrue(by_provider["alpha"]["provider_window_complete"])
        self.assertTrue(by_provider["beta"]["source_window_complete"])
        self.assertFalse(by_provider["beta"]["provider_window_complete"])
        summary = next(s for s in summaries if s["day_shift"] == 0
                       and s["cohort"] == "all_providers" and s["input_share"] == 0.75)
        self.assertEqual(summary["provider_full_window_count"], 1)

    def test_same_day_different_timestamps_remain_separate_observations(self):
        """A morning rise followed by an evening cut must not become no change."""
        morning = observation("alpha", "a", "2025-01-15", 1, clock="090000")
        noon = observation("alpha", "a", "2025-01-15", 2, clock="120000")
        evening = observation("alpha", "a", "2025-01-15", 1, clock="180000")
        transitions = full.token_transitions([evening, morning, noon])
        self.assertEqual(len(transitions), 2)
        self.assertEqual([r["kind"] for r in transitions], ["rise", "cut"])
        self.assertEqual([r["gap_days"] for r in transitions], [0, 0])
        self.assertEqual(transitions[0]["after_id"], noon["id"])
        self.assertEqual(transitions[1]["after_id"], evening["id"])
        self.assertAlmostEqual(transitions[0]["blended_change_pct"], 100)
        self.assertAlmostEqual(transitions[1]["blended_change_pct"], -50)

    def test_latest_promotional_capture_does_not_fall_back_to_older_tariff(self):
        rows = [
            observation("alpha", "a", "2025-01-30", 10),
            observation("alpha", "a", "2025-02-01", 8),
            observation("alpha", "a", "2025-02-25", 1, promo=True),
        ]
        links, pairs = full.monthly_links(rows)
        self.assertEqual(pairs, [])
        self.assertTrue(links)
        self.assertTrue(all(r["matched_series"] == 0 for r in links))
        self.assertTrue(all(r["equal_provider_change_pct"] is None for r in links))

    def test_monthly_index_restarts_after_missing_calendar_month(self):
        rows = []
        # 21 pairs and 3 providers satisfy the publication gate in each segment.
        for provider in ("alpha", "beta", "gamma"):
            for i in range(7):
                for date, price in (("2025-01-28", 2), ("2025-02-28", 1),
                                    ("2025-04-28", 8), ("2025-05-28", 4)):
                    rows.append(observation(provider, f"model-{i}", date, price))
        links, pairs = full.monthly_links(rows)
        selected = [r for r in links if r["input_share"] == 0.75]
        self.assertEqual([r["month"] for r in selected], ["2025-02", "2025-05"])
        self.assertEqual([r["segment"] for r in selected], [1, 2])
        self.assertTrue(all(r["eligible_for_chain"] for r in selected))
        self.assertAlmostEqual(selected[0]["provider_balanced_index"], 50)
        self.assertAlmostEqual(selected[1]["provider_balanced_index"], 50)
        self.assertTrue(all(p["before_date"].startswith("2025-04")
                            for p in pairs if p["month"] == "2025-05"))

    def test_provider_equal_geometric_average_has_known_neutral_result(self):
        # Alpha has two tariffs halving; beta has one tariff doubling.
        # Provider-equal product is 0.5 * 2 = 1, so its geometric mean is 1.
        # Series-equal product is 0.5 * 0.5 * 2 = 0.5, hence a 20.629947% cut.
        rows = []
        for provider, series, after in (("alpha", "a", 0.5),
                                        ("alpha", "b", 0.5), ("beta", "c", 2)):
            rows += [observation(provider, series, "2025-01-30", 1),
                     observation(provider, series, "2025-02-28", after)]
        links, _ = full.monthly_links(rows)
        result = next(r for r in links if r["input_share"] == 0.75)
        self.assertAlmostEqual(result["equal_provider_change_pct"], 0, places=10)
        self.assertAlmostEqual(result["equal_series_change_pct"], -20.62994740159002)
        self.assertFalse(result["eligible_for_chain"], "A correct small-sample estimate is not publishable as an index")

    def test_capture_on_window_end_retains_intraday_overlap_uncertainty(self):
        # For a Jan 1 announcement the 42-day endpoint is Feb 12. A Feb 12
        # old-price capture does not establish when that day the price changed.
        rows = [
            observation("alpha", "overlap", "2025-02-12", 2),
            observation("alpha", "overlap", "2025-02-13", 1),
            observation("alpha", "outside", "2025-02-13", 2),
            observation("alpha", "outside", "2025-02-14", 1),
        ]
        detail, totals = full.interval_matches(full.token_transitions(rows), [event()])
        self.assertEqual(len(detail), 1)
        self.assertEqual(detail[0]["series"], "overlap")
        self.assertEqual(detail[0]["classification"], "possible_overlap_only")
        self.assertEqual(totals[0]["possible_cuts"], 1)
        self.assertEqual(totals[0]["inside_cuts"], 0)

    def test_gpu_open_week_uses_snapshot_timestamp_in_utc(self):
        history = {
            "data_updated_at": "2030-01-21T00:30:00+09:00",
            "models": [{"gpu_id": "fixture", "series": [{
                "source": "gpueconomy",
                "weeks": [
                    {"week_start": "2030-01-07", "median_usd_per_gpu_hour": 5, "providers": 3},
                    {"week_start": "2030-01-14", "median_usd_per_gpu_hour": 3, "providers": 3},
                    {"week_start": "2030-01-21", "median_usd_per_gpu_hour": 2, "providers": 3},
                ],
            }]}],
        }
        # The first snapshot is still Sunday Jan 20 in UTC: Jan 14 is open.
        first = full.gpu_model_summary(history)[0]
        self.assertEqual(first["last_week"], "2030-01-07")
        self.assertEqual(first["completed_rows"], 1)
        # At Monday UTC the previous week becomes complete, irrespective of today.
        history["data_updated_at"] = "2030-01-21T00:30:00Z"
        second = full.gpu_model_summary(history)[0]
        self.assertEqual(second["last_week"], "2030-01-14")
        self.assertEqual(second["completed_rows"], 2)
        self.assertAlmostEqual(second["median_change_pct"], -40)


if __name__ == "__main__":
    unittest.main()
