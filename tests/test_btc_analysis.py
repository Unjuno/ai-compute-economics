"""Consequential CP36 calendar, missingness and covariance boundaries.

These tests use synthetic counterexamples rather than duplicating the builder's
loops. The frozen-data verifier separately checks all published calculations.
"""
import csv
import datetime as dt
import importlib.util
import json
import math
from pathlib import Path
import unittest

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
CP36 = ROOT / "data" / "collection_36"
SPEC = importlib.util.spec_from_file_location("btc_analysis", CP36 / "build_btc_analysis.py")
btc = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(btc)


class BtcCalendarTests(unittest.TestCase):
    def test_complete_week_uses_only_seven_ending_dates(self):
        end = dt.date(2024, 6, 2)
        daily = {end - i * btc.DAY: {"rate": float(i + 1)} for i in range(7)}
        daily[end + btc.DAY] = {"rate": 1e12}
        daily[end - 7 * btc.DAY] = {"rate": 1e12}
        self.assertEqual(btc.complete_week(daily, end, "rate"), 4.)
        del daily[end - 3 * btc.DAY]
        # Adjacent observations may not fill a missing calendar day.
        self.assertIsNone(btc.complete_week(daily, end, "rate"))

    def test_invalid_daily_values_are_not_missing_or_zero_estimates(self):
        end = dt.date(2024, 6, 2)
        for invalid in (0., -1., float("nan"), float("inf")):
            with self.subTest(invalid=invalid):
                daily = {end - i * btc.DAY: {"rate": 1.} for i in range(7)}
                daily[end]["rate"] = invalid
                with self.assertRaises(ValueError):
                    btc.complete_week(daily, end, "rate")

    def test_changes_do_not_bridge_gaps_or_source_regimes(self):
        start = dt.date(2024, 6, 2)
        dates = {i: start + i * btc.WEEK for i in (0, 1, 3, 4, 5, 6)}
        values = {dates[i]: v for i, v in ((0, 10.), (1, 10.), (3, 20.), (4, 40.), (5, 80.), (6, 160.))}
        regimes = {dates[i]: ("old" if i < 5 else "new") for i in dates}
        result = btc.calendar_changes(values, regimes)
        self.assertEqual(set(result), {dates[1], dates[4], dates[6]})
        self.assertEqual(result[dates[1]], 0.)  # An observed zero return is retained.
        self.assertAlmostEqual(result[dates[4]], 100 * math.log(2))
        self.assertAlmostEqual(result[dates[6]], 100 * math.log(2))

    def test_share_changes_are_percentage_points(self):
        first = dt.date(2024, 6, 2)
        last = first + btc.WEEK
        result = btc.calendar_changes({first: .4, last: .5}, {first: "x", last: "x"}, share=True)
        self.assertAlmostEqual(result[last], 10.)


class BtcCovarianceTests(unittest.TestCase):
    def test_hac_matches_calendar_kernel_and_is_order_invariant(self):
        offsets = np.array([0, 1, 4, 5, 9, 10])
        dates = [dt.date(2024, 6, 2) + int(i) * btc.WEEK for i in offsets]
        x = np.column_stack((np.ones(6), [-2., 0., 1., 3., -1., 2.]))
        y = np.array([1., 2., -1., 5., 3., 0.])
        bandwidth = 2
        beta, se, _, _ = btc.fit_hac(dates, x, y, bandwidth)

        # Independent all-pairs Bartlett-kernel formulation. Missing weeks have
        # their actual distance; they are not adjacent rows in this covariance.
        inverse = np.linalg.inv(x.T @ x)
        expected_beta = inverse @ x.T @ y
        score = x * (y - x @ expected_beta)[:, None]
        kernel = np.maximum(0., 1. - np.abs(offsets[:, None] - offsets[None, :]) / (bandwidth + 1))
        covariance = (6 / 4) * inverse @ score.T @ kernel @ score @ inverse
        np.testing.assert_allclose(beta, expected_beta, rtol=1e-12, atol=1e-12)
        np.testing.assert_allclose(se, np.sqrt(np.diag(covariance)), rtol=1e-12, atol=1e-12)

        compressed = np.arange(6)
        wrong_kernel = np.maximum(0., 1. - np.abs(compressed[:, None] - compressed[None, :]) / (bandwidth + 1))
        wrong_covariance = (6 / 4) * inverse @ score.T @ wrong_kernel @ score @ inverse
        self.assertGreater(np.max(np.abs(covariance - wrong_covariance)), 0.01)

        order = np.array([3, 0, 5, 1, 4, 2])
        shuffled = btc.fit_hac([dates[i] for i in order], x[order], y[order], bandwidth)
        np.testing.assert_allclose(shuffled[0], beta, rtol=1e-12, atol=1e-12)
        np.testing.assert_allclose(shuffled[1], se, rtol=1e-12, atol=1e-12)

    def test_singular_or_no_residual_degrees_of_freedom_is_rejected(self):
        dates = [dt.date(2024, 6, 2) + i * btc.WEEK for i in range(4)]
        with self.assertRaises(ValueError):
            btc.fit_hac(dates, np.ones((4, 2)), [1., 2., 3., 4.], 4)
        with self.assertRaises(ValueError):
            btc.fit_hac(dates[:2], [[1., 0.], [1., 1.]], [1., 2.], 4)

    def test_constant_or_too_small_correlation_is_undefined(self):
        self.assertEqual(btc.corr([0., 0., 0.], [1., 2., 3.]), "")
        self.assertEqual(btc.corr([1., 2., 3.], [0., 0., 0.]), "")
        self.assertEqual(btc.corr([1., 2.], [2., 3.]), "")

    def test_holm_preserves_original_order_and_stepdown_monotonicity(self):
        np.testing.assert_allclose(btc.holm([.04, .01, .03]), [.06, .03, .06])
        self.assertEqual(btc.holm([.9, .8]), [1., 1.])


class BtcReportingBoundaryTests(unittest.TestCase):
    def test_small_eras_withhold_estimates_and_primary_rows_share_support(self):
        design = json.loads((CP36 / "design.json").read_text())
        with (CP36 / "regressions.csv").open(newline="") as f:
            rows = list(csv.DictReader(f))
        with (CP36 / "regression_sample.csv").open(newline="") as f:
            sample = list(csv.DictReader(f))
        below = [r for r in rows if int(r["n"]) < design["minimum_regression_n"]]
        self.assertTrue(below, "Fixture must exercise the actual small-era reporting boundary")
        for r in below:
            self.assertTrue(r["status"].startswith("UNCERTAIN"))
            for col in ("hash_beta", "hash_hac_se", "ci95_lower", "ci95_upper", "normal_p", "holm_primary_p"):
                self.assertEqual(r[col], "", (r["outcome"], r["sample"], col))
        primary = [r for r in rows if r["primary"] == "True"]
        self.assertEqual({r["outcome"] for r in primary}, set(design["primary_outcomes"]))
        for r in primary:
            self.assertEqual(r["status"], "PASS")
            self.assertEqual(int(r["n"]), len(sample))
            self.assertEqual(r["first_week"], sample[0]["week_ending"])
            self.assertEqual(r["last_week"], sample[-1]["week_ending"])


if __name__ == "__main__":
    unittest.main()
