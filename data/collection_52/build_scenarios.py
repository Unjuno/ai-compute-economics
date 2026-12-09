"""Exact hypothetical two-use allocation; no empirical inputs or network calls."""
from pathlib import Path
from fractions import Fraction as Q
from decimal import Decimal, localcontext
import argparse
import csv
import hashlib
import io
import json

HERE = Path(__file__).resolve().parent
LABEL = "HYPOTHETICAL_SCENARIO_ONLY"


def encoded(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()


def sha(value):
    return hashlib.sha256(value).hexdigest()


def parameters(case, conversion):
    assert case["evidence_class"] == LABEL
    a, b = case["ai"], case["btc"]
    assert a["output_unit"] == "fixed_task" and b["output_unit"] == "hash"
    assert a["throughput_unit"] == "fixed_task/J" and b["throughput_unit"] == "hash/J"
    for item in (a, b):
        devices = Q(item["devices"])
        assert devices.denominator == 1 and devices >= 0
        assert Q(item["device_IT_power_W"]) > 0 and 0 <= Q(item["availability"]) <= 1
        assert Q(item["PUE"]) >= 1 and Q(item["throughput_per_J"]) > 0
        assert Q(item["gross_contribution_USD_per_output"]) >= 0
    duration, cap = Q(case["duration_s"]), Q(case["facility_power_cap_W"])
    rate = Q(case["electricity_USD_per_kWh"]) / conversion
    assert duration > 0 and cap >= 0 and rate >= 0 and Q(a["demand_output_per_s"]) >= 0
    upper_a_hardware = Q(a["devices"]) * Q(a["device_IT_power_W"]) * Q(a["availability"])
    upper_b = Q(b["devices"]) * Q(b["device_IT_power_W"]) * Q(b["availability"])
    upper_a_demand = Q(a["demand_output_per_s"]) / Q(a["throughput_per_J"])
    pue_a, pue_b = Q(a["PUE"]), Q(b["PUE"])
    gross_a = Q(a["throughput_per_J"]) * Q(a["gross_contribution_USD_per_output"])
    gross_b = Q(b["throughput_per_J"]) * Q(b["gross_contribution_USD_per_output"])
    return {"T": duration, "F": cap, "pA": pue_a, "pB": pue_b,
            "UA": min(upper_a_hardware, upper_a_demand), "UB": upper_b,
            "UA_hardware": upper_a_hardware, "UA_demand": upper_a_demand,
            "gA": gross_a, "gB": gross_b, "c": rate,
            "mA": gross_a - rate * pue_a, "mB": gross_b - rate * pue_b}


def feasible_vertices(z):
    # Rectangle corners and intersections of the facility line with each edge.
    a, b, f, p, q = z["UA"], z["UB"], z["F"], z["pA"], z["pB"]
    proposed = {(Q(0), Q(0)), (a, Q(0)), (Q(0), b), (a, b),
                (Q(0), f / q), (a, (f - p * a) / q),
                (f / p, Q(0)), ((f - q * b) / p, b)}
    return sorted((x, y) for x, y in proposed if 0 <= x <= a and 0 <= y <= b and p * x + q * y <= f)


def solve(case, conversion):
    z = parameters(case, conversion)
    vertices = feasible_vertices(z)
    values = {point: z["T"] * (z["mA"] * point[0] + z["mB"] * point[1]) for point in vertices}
    best_value = max(values.values())
    optimal = sorted(point for point, value in values.items() if value == best_value)
    x, y = optimal[0]  # deterministic representative, not an economic preference
    used = z["pA"] * x + z["pB"] * y
    energy = z["T"] * used
    gross = z["T"] * (z["gA"] * x + z["gB"] * y)
    electric = z["c"] * energy
    assert gross - electric == best_value
    constraints = []
    for name, equality in (("facility_power", used == z["F"]),
                           ("ai_hardware", x == z["UA_hardware"]),
                           ("ai_demand", x == z["UA_demand"]),
                           ("btc_hardware_availability", y == z["UB"]),
                           ("ai_zero", x == 0), ("btc_zero", y == 0)):
        if equality:
            constraints.append(name)
    exact = {"ai_IT_power_W": x, "btc_IT_power_W": y, "ai_upper_W": z["UA"], "btc_upper_W": z["UB"],
             "facility_power_used_W": used, "facility_power_unused_W": z["F"] - used,
             "facility_energy_J": energy, "facility_energy_kWh": energy / conversion,
             "ai_fixed_task_per_s": Q(case["ai"]["throughput_per_J"]) * x,
             "btc_hash_per_s": Q(case["btc"]["throughput_per_J"]) * y,
             "gross_contribution_USD": gross, "electricity_cost_USD": electric,
             "contribution_USD": best_value, "ai_net_USD_per_IT_J": z["mA"], "btc_net_USD_per_IT_J": z["mB"],
             "ai_net_USD_per_facility_kWh": z["mA"] / z["pA"] * conversion,
             "btc_net_USD_per_facility_kWh": z["mB"] / z["pB"] * conversion}
    return {"id": case["id"], "evidence_class": LABEL, "purpose": case["purpose"],
            "exact": {key: str(value) for key, value in exact.items()},
            "binding_constraints": constraints, "multiple_optimal_vertices": len(optimal) > 1,
            "optimal_vertices": [[str(x), str(y)] for x, y in optimal],
            "feasible_vertices": [{"ai_IT_power_W": str(x), "btc_IT_power_W": str(y), "contribution_USD": str(values[(x, y)])} for x, y in vertices],
            "limits": "Exact conditional contribution under assumptions, not measured operating profit, an investment recommendation, a forecast, or ASIC/GPU compute substitution."}


def display(value):
    value = Q(value)
    with localcontext() as context:
        context.prec = 70
        return format(Decimal(value.numerator) / Decimal(value.denominator), ".6f")


def build():
    design = json.loads((HERE / "design.json").read_bytes())
    inputs = json.loads((HERE / "scenarios.json").read_bytes())
    assert design["evidence_class"] == inputs["evidence_class"] == LABEL
    assert not design["calibration_data"] and not design["estimated_parameters"] and not design["observed_benchmarks"]
    conversion = Q(inputs["unit_conversion_J_per_kWh"])
    assert conversion == 3_600_000
    assert len(inputs["scenarios"]) == design["scenario_count"] == 9
    assert len({case["id"] for case in inputs["scenarios"]}) == 9
    results = [solve(case, conversion) for case in inputs["scenarios"]]
    body = {"schema_version": 1, "evidence_class": LABEL, "checkpoint": 52,
            "arithmetic": "Exact Fraction rational values; CSV presentation rounds to six decimals",
            "scenario_count": len(results), "calibration": "NONE", "results": results}
    output = {"results.json": encoded(body)}
    columns = ["ai_IT_power_W", "btc_IT_power_W", "facility_power_used_W", "facility_power_unused_W",
               "gross_contribution_USD", "electricity_cost_USD", "contribution_USD",
               "ai_net_USD_per_facility_kWh", "btc_net_USD_per_facility_kWh"]
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=["id", "evidence_class", *columns, "binding_constraints", "multiple_optimal_vertices"], lineterminator="\n")
    writer.writeheader()
    for row in results:
        writer.writerow({"id": row["id"], "evidence_class": LABEL, **{key: display(row["exact"][key]) for key in columns},
                         "binding_constraints": ";".join(row["binding_constraints"]), "multiple_optimal_vertices": row["multiple_optimal_vertices"]})
    output["results.csv"] = stream.getvalue().encode()
    manifest = {"schema_version": 1, "evidence_class": LABEL,
                "inputs": [{"file": path.name, "bytes": len(path.read_bytes()), "sha256": sha(path.read_bytes())} for path in
                           [HERE / "design.json", HERE / "scenarios.json", HERE / "hand_checked.json", HERE / "build_scenarios.py", HERE / "verify_scenarios.py"]],
                "outputs": [{"file": name, "bytes": len(raw), "sha256": sha(raw)} for name, raw in output.items()],
                "limits": "All scenario inputs hypothetical; reproducibility and exact arithmetic are not empirical calibration or investment feasibility."}
    output["manifest.json"] = encoded(manifest)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, raw in build().items():
        target = HERE / name
        if args.check:
            assert target.read_bytes() == raw, name
        else:
            target.write_bytes(raw)
    print(json.dumps({"status": "PASS", "mode": "check" if args.check else "build", "hypothetical_cases": 9, "outputs": 3}))
