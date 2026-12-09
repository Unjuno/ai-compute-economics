"""Consequential contract tests; every fixture is SYNTHETIC_TEST_ONLY."""
import copy
import datetime as dt
from decimal import Decimal
from pathlib import Path
import tempfile
import unittest
import forecast_contract as fc
from synthetic_fixture import fixture


class ContractChecks(unittest.TestCase):
    def setUp(self):
        self.fixture = fixture()

    def candidate(self):
        return copy.deepcopy(next(r for r in self.fixture["records"] if r["body"]["model_id"] == "hashrate_augmented"))

    def reseal_unchecked(self, record):
        record["prediction_id"] = fc.slot_identity(record["body"])
        record["body_sha256"] = fc.hash_object(record["body"])
        return record

    def score(self, baseline="own_history", data=None):
        data = self.fixture if data is None else data
        return fc.paired_score(data["records"], data["targets"], "h100_sxm_rented_offer", baseline, data["as_of_utc"])

    def test_valid_same_origin_paired_scoring_and_zero_observation(self):
        scored = self.score()
        self.assertEqual(scored["paired_targets"], 3)
        self.assertEqual(len(scored["excluded"]), 1)
        self.assertEqual(Decimal(scored["relative_mae_improvement_percent"]), Decimal(50))
        self.assertFalse(scored["power_established"])
        self.assertIsNone(scored["holm_adjusted_p"])

    def test_hashed_value_tamper_rejected(self):
        r = self.candidate(); r["body"]["value"] = "999"
        with self.assertRaisesRegex(fc.ContractError, "hash_mismatch"): fc.validate_prediction(r)

    def test_rehashed_future_input_still_rejected(self):
        r = self.candidate(); r["body"]["input_evidence"][0]["available_utc"] = r["body"]["target_start_utc"]
        with self.assertRaisesRegex(fc.ContractError, "future_input_leakage"): fc.validate_prediction(self.reseal_unchecked(r))

    def test_rehashed_future_training_interval_rejected(self):
        r = self.candidate(); r["body"]["input_evidence"][0]["observation_end_utc"] = r["body"]["target_end_utc"]
        with self.assertRaisesRegex(fc.ContractError, "future_input_leakage"): fc.validate_prediction(self.reseal_unchecked(r))

    def test_issue_at_target_start_or_save_after_start_rejected(self):
        for field in ("issued_utc", "saved_utc"):
            r = self.candidate(); r["body"][field] = r["body"]["target_start_utc"]
            with self.assertRaisesRegex(fc.ContractError, "retrospective_or_late"): fc.validate_prediction(self.reseal_unchecked(r))

    def test_price_unit_or_recipe_changes_rejected_after_rehash(self):
        for field, value in [("unit", "USD"), ("price_definition_sha256", "a" * 64), ("model_recipe_sha256", "b" * 64)]:
            r = self.candidate(); r["body"][field] = value
            with self.assertRaises(fc.ContractError): fc.validate_prediction(self.reseal_unchecked(r))

    def test_same_slot_cannot_be_revised(self):
        first = self.candidate(); revised = copy.deepcopy(first); revised["body"]["value"] = "4"; self.reseal_unchecked(revised)
        self.assertEqual(first["prediction_id"], revised["prediction_id"])
        with tempfile.TemporaryDirectory() as directory:
            path = fc.write_synthetic_record(directory, first)
            before = path.read_bytes()
            self.assertEqual(fc.write_synthetic_record(directory, first), path)
            with self.assertRaisesRegex(fc.ContractError, "already_written"): fc.write_synthetic_record(directory, revised)
            self.assertEqual(path.read_bytes(), before)

    def test_missing_prediction_retains_explicit_exclusion(self):
        data = copy.deepcopy(self.fixture)
        data["records"] = [r for r in data["records"] if not (r["body"]["model_id"] == "hashrate_augmented" and r["body"]["target_id"] == data["targets"][0]["target_id"])]
        scored = self.score(data=data)
        self.assertEqual(scored["paired_targets"], 2)
        self.assertIn("missing_candidate_prediction", [r["reason"] for r in scored["excluded"]])

    def test_zero_baseline_mae_is_undefined_relative_gain(self):
        data = copy.deepcopy(self.fixture)
        for target in data["targets"]: target["value"] = "0"; target["missing_reason"] = None
        scored = self.score("zero_return", data)
        self.assertEqual(scored["baseline_mae"], "0")
        self.assertIsNone(scored["relative_mae_improvement_percent"])
        self.assertEqual(scored["relative_gain_status"], "UNDEFINED_ZERO_BASELINE_MAE")

    def test_duplicate_target_and_prediction_slot_rejected(self):
        for field in ("targets", "records"):
            data = copy.deepcopy(self.fixture); data[field].append(copy.deepcopy(data[field][0]))
            with self.assertRaisesRegex(fc.ContractError, "duplicate"): self.score(data=data)

    def test_same_target_different_origin_rejected(self):
        data = copy.deepcopy(self.fixture)
        r = next(r for r in data["records"] if r["body"]["model_id"] == "hashrate_augmented")
        r["body"]["issued_utc"] = r["body"]["issued_utc"].replace("00:00:00", "00:00:01")
        self.reseal_unchecked(r)
        with self.assertRaisesRegex(fc.ContractError, "unpaired_forecast_origin"): self.score(data=data)

    def test_unavailable_targets_excluded_without_zero_imputation(self):
        data = copy.deepcopy(self.fixture); data["as_of_utc"] = "2027-01-01T00:00:00Z"
        scored = self.score(data=data)
        self.assertEqual(scored["paired_targets"], 0)
        self.assertIsNone(scored["baseline_mae"])
        self.assertEqual(scored["relative_gain_status"], "NO_PAIRED_TARGETS")

    def test_forty_pairs_not_power_or_scientific_pass(self):
        data = fixture(54)  # 41 observed synthetic targets after missing exclusions.
        scored = self.score(data=data)
        self.assertTrue(scored["operational_40_target_support"])
        self.assertFalse(scored["power_established"])
        self.assertTrue(scored["scientific_gate"].startswith("NOT_EVALUATED"))

    def test_production_issue_and_record_blocked(self):
        with self.assertRaisesRegex(fc.ContractError, "pilot_pending"): fc.issue_production_prediction({})
        r = self.candidate(); r["body"]["mode"] = "PRODUCTION"; self.reseal_unchecked(r)
        with self.assertRaisesRegex(fc.ContractError, "pilot_pending"): fc.validate_prediction(r)

    def test_timestamp_alias_does_not_create_duplicate_week_identity(self):
        c = fc.design()
        a = fc.target_identity("h100_sxm_rented_offer", "2027-01-11T00:00:00Z", "2027-01-18T00:00:00Z", c)
        b = fc.target_identity("h100_sxm_rented_offer", "2027-01-11T00:00:00+00:00", "2027-01-18T00:00:00+00:00", c)
        self.assertEqual(a, b)


if __name__ == "__main__": unittest.main()
