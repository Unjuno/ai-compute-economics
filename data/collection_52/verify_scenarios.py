"""Independent exact ordering/dual bound/manual checks. No builder import."""
from fractions import Fraction
from pathlib import Path
from decimal import Decimal, localcontext
import csv
import hashlib
import json

HERE = Path(__file__).resolve().parent
LABEL = "HYPOTHETICAL_SCENARIO_ONLY"


def verify():
    manifest = json.loads((HERE / "manifest.json").read_bytes())
    for entry in manifest["inputs"] + manifest["outputs"]:
        raw = (HERE / entry["file"]).read_bytes()
        assert len(raw) == entry["bytes"] and hashlib.sha256(raw).hexdigest() == entry["sha256"], entry["file"]
    inputs = json.loads((HERE / "scenarios.json").read_bytes())
    outputs = json.loads((HERE / "results.json").read_bytes())
    manual = json.loads((HERE / "hand_checked.json").read_bytes())
    assert inputs["evidence_class"] == outputs["evidence_class"] == manual["evidence_class"] == LABEL
    assert inputs["calibration"].startswith("NONE") and outputs["calibration"] == "NONE"
    convert = Fraction(inputs["unit_conversion_J_per_kWh"])
    assert convert == 1000 * 3600  # watts per kW times seconds per hour
    cases = {row["id"]: row for row in inputs["scenarios"]}
    observed = {row["id"]: row for row in outputs["results"]}
    hand = {row["id"]: row for row in manual["rows"]}
    assert len(cases) == len(observed) == len(hand) == 9 and cases.keys() == observed.keys() == hand.keys()
    corners_checked, dual_checks, rounded_checks = 0, 0, 0
    for key, case in cases.items():
        result = observed[key]
        assert case["evidence_class"] == result["evidence_class"] == LABEL
        power = Fraction(case["facility_power_cap_W"])
        duration = Fraction(case["duration_s"])
        electric = Fraction(case["electricity_USD_per_kWh"]) / convert
        assert power >= 0 and duration > 0 and electric >= 0
        capacities, pue, efficiency, gross_rate, margin, facility_margin = {}, {}, {}, {}, {}, {}
        for side in ("ai", "btc"):
            spec = case[side]
            n, w, a = (Fraction(spec[field]) for field in ("devices", "device_IT_power_W", "availability"))
            assert n >= 0 and n.denominator == 1 and w > 0 and 0 <= a <= 1
            pue[side] = Fraction(spec["PUE"])
            efficiency[side] = Fraction(spec["throughput_per_J"])
            assert pue[side] >= 1 and efficiency[side] > 0
            capacities[side] = n * w * a
            if side == "ai":
                assert spec["output_unit"] == "fixed_task" and spec["throughput_unit"] == "fixed_task/J"
                demand = Fraction(spec["demand_output_per_s"])
                assert demand >= 0
                capacities[side] = min(capacities[side], demand / efficiency[side])
            else:
                assert spec["output_unit"] == "hash" and spec["throughput_unit"] == "hash/J"
            gross_rate[side] = efficiency[side] * Fraction(spec["gross_contribution_USD_per_output"])
            margin[side] = gross_rate[side] - electric * pue[side]
            facility_margin[side] = margin[side] / pue[side]
        # Independent allocation: highest positive contribution per facility
        # joule first. Equal positive margins allocate BTC first, yielding the
        # same smallest-AI representative. Nonpositive allocations remain zero.
        order = sorted(("ai", "btc"), key=lambda side: (facility_margin[side], side == "btc"), reverse=True)
        remaining, allocation = power, {"ai": Fraction(0), "btc": Fraction(0)}
        for side in order:
            if facility_margin[side] <= 0:
                continue
            allocation[side] = min(capacities[side], remaining / pue[side])
            remaining -= pue[side] * allocation[side]
        objective = duration * sum((margin[side] * allocation[side] for side in ("ai", "btc")), Fraction(0))
        exact = {name: Fraction(value) for name, value in result["exact"].items()}
        for side in ("ai", "btc"):
            assert exact[side + "_IT_power_W"] == allocation[side] == Fraction(hand[key][side + "_IT_power_W"])
            assert 0 <= allocation[side] <= capacities[side]
        assert objective == exact["contribution_USD"] == Fraction(hand[key]["contribution_USD"])
        used = sum((pue[side] * allocation[side] for side in ("ai", "btc")), Fraction(0))
        assert used <= power and exact["facility_power_used_W"] == used
        assert exact["facility_power_unused_W"] == power - used
        assert exact["facility_energy_J"] == used * duration
        assert exact["facility_energy_kWh"] * convert == exact["facility_energy_J"]
        assert exact["electricity_cost_USD"] == electric * exact["facility_energy_J"]
        assert exact["gross_contribution_USD"] == duration * sum((gross_rate[side] * allocation[side] for side in ("ai", "btc")), Fraction(0))
        assert exact["gross_contribution_USD"] - exact["electricity_cost_USD"] == objective
        assert exact["ai_fixed_task_per_s"] == efficiency["ai"] * allocation["ai"]
        assert exact["btc_hash_per_s"] == efficiency["btc"] * allocation["btc"]
        assert exact["ai_net_USD_per_facility_kWh"] == facility_margin["ai"] * convert
        assert exact["btc_net_USD_per_facility_kWh"] == facility_margin["btc"] * convert
        # For any nonnegative facility multiplier, linear weak duality bounds
        # every feasible allocation. At one of these slope breakpoints that
        # bound is tight; this checks global optimality without enumeration.
        dual_values = []
        for multiplier in {Fraction(0), *(max(Fraction(0), value) for value in facility_margin.values())}:
            bound = multiplier * power + sum((max(Fraction(0), margin[side] - multiplier * pue[side]) * capacities[side] for side in ("ai", "btc")), Fraction(0))
            dual_values.append(duration * bound)
            assert duration * bound >= objective
            dual_checks += 1
        assert min(dual_values) == objective
        listed = []
        for vertex in result["feasible_vertices"]:
            x, y = Fraction(vertex["ai_IT_power_W"]), Fraction(vertex["btc_IT_power_W"])
            assert 0 <= x <= capacities["ai"] and 0 <= y <= capacities["btc"]
            assert pue["ai"] * x + pue["btc"] * y <= power
            value = duration * (margin["ai"] * x + margin["btc"] * y)
            assert value == Fraction(vertex["contribution_USD"]) <= objective
            listed.append((x, y, value))
            corners_checked += 1
        assert len(set(listed)) == len(listed)
        assert (allocation["ai"], allocation["btc"], objective) in listed
        optimal = sorted((x, y) for x, y, value in listed if value == objective)
        assert optimal == [(Fraction(x), Fraction(y)) for x, y in result["optimal_vertices"]]
        assert result["multiple_optimal_vertices"] == (len(optimal) > 1)
    # Display is intentionally rounded, exact evidence remains in JSON.
    rows = list(csv.DictReader((HERE / "results.csv").open()))
    assert len(rows) == 9
    for row in rows:
        assert row["evidence_class"] == LABEL
        result = observed[row["id"]]
        for field, value in result["exact"].items():
            if field not in row:
                continue
            rational = Fraction(value)
            with localcontext() as context:
                context.prec = 70
                error = abs(Decimal(row[field]) - Decimal(rational.numerator) / Decimal(rational.denominator))
                assert error <= Decimal("0.0000005")
            rounded_checks += 1
        assert row["binding_constraints"] == ";".join(result["binding_constraints"])
        assert row["multiple_optimal_vertices"] == str(result["multiple_optimal_vertices"])
    assert observed["both_negative_margin"]["exact"]["contribution_USD"] == "0"
    assert observed["zero_facility_power"]["exact"]["facility_power_used_W"] == "0"
    assert observed["equal_facility_margins"]["multiple_optimal_vertices"]
    return {"status": "PASS", "evidence_class": LABEL, "cases": 9, "manual_optima": 9,
            "feasible_vertices_checked": corners_checked, "independent_dual_bounds": dual_checks,
            "rounded_display_checks": rounded_checks, "calibrated_or_measured_cases": 0,
            "arithmetic": "Exact rational identities; no empirical error bars or capital feasibility claim"}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
