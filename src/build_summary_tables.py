#!/usr/bin/env python3
"""Rebuild the summary tables (decision latency, savings against baselines, noise sweep, energy-model validation)
from the stored experiment results.

No experiment is run here: every value is read from results/experiments/*.json (written by
experiments/*.py) or computed by arithmetic from config/backends.json and the
gate counts in config/params.json.

Outputs (results/tables/):
    decision_latency.{csv,json}                  <- exp10_latency.json
    savings_vs_baselines_hardware_only.csv       <- exp07_tradeoffs.json
    savings_vs_baselines_hardware_plus_sim.csv   <- exp05_precision.json
    noise_sweep_hardware_only.csv                <- exp02_partA.json
    noise_sweep_hardware_plus_sim.csv            <- exp02_partA.json (0 flips in 99,000 draws)
    energy_model_validation.json                 <- arithmetic on config/backends.json and config/params.json

Usage:  python3 src/build_summary_tables.py
"""
import csv
import json
import statistics
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
R2 = REPO / "results" / "experiments"
OUT = REPO / "results" / "tables"
OUT.mkdir(parents=True, exist_ok=True)


def jload(p):
    with open(p) as f:
        return json.load(f)


# ------------------------------------------------------------------ decision latency
def latency_table():
    lat = jload(R2 / "exp10_latency.json")
    rows = []
    for n, v in lat["benchmark_method"].items():
        rows.append({"backends": int(n), "pairs_scored": v["n_pairs"],
                     "median_decision_ms": round(v["ms_median"], 4),
                     "min_ms": round(v["ms_min"], 4), "max_ms": round(v["ms_max"], 4)})
    rows.sort(key=lambda r: r["backends"])
    with open(OUT / "decision_latency.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    out = {"description": "EQOS decision latency, median over 7 runs of 200 repetitions "
                          "(single thread, in memory, telemetry and network excluded).",
           "environment": lat["env"],
           "median_decision_ms": {str(r["backends"]): r["median_decision_ms"] for r in rows},
           "pairs_scored": {str(r["backends"]): r["pairs_scored"] for r in rows},
           "ratio_500_over_100": round(lat["benchmark_method"]["500"]["ms_median"] / lat["benchmark_method"]["100"]["ms_median"], 2),
           "source": "results/experiments/exp10_latency.json (key benchmark_method)"}
    with open(OUT / "decision_latency.json", "w") as f:
        json.dump(out, f, indent=2)
    return rows, out


# ------------------------------------------------------------------ savings against the baselines
# reported values (mean per-job %, pooled %, two or three decimals); the script asserts the stored results agree.
# EDP: the stored per-job saving is 0.8349 %, reported as 0.84.
REPORTED_SAVINGS = {"Fidelity-first": (78.94, 44.3), "Cost-first": (4.54, 8.3), "Time-first": (1.02, 0.007),
                 "Balanced": (4.54, 8.3), "MinQueueWait": (1.02, 0.007), "RoundRobin-Feasible": (33.40, 19.5),
                 "EDP": (0.84, 0.005)}


def savings_table():
    t = jload(R2 / "exp07_tradeoffs.json")["07a_07c_07d"]
    hw = t["hw_only_3QPU"]
    tab = hw["table"]
    e_eqos = tab["EQOS"]["energy_J"]["pooled_mean"]       # pooled (energy-weighted) energy of EQOS
    order = [("Fidelity-first", True), ("Cost-first", True), ("Time-first", True), ("Balanced", True),
             ("MinQueueWait", True), ("RoundRobin-Feasible", True), ("EDP", False)]
    rows = []
    for p, has_ci in order:
        s = tab[p]["EQOS_savings_vs_policy_pct"]
        # NOTE: in exp07_tradeoffs.json the key "pooled_mean" of the savings is the mean of the per-job savings;
        # the energy-weighted (pooled) saving is 1 - E_EQOS / E_policy computed from the pooled energies.
        per_job = s["pooled_mean"]
        pooled = 100.0 * (1.0 - e_eqos / tab[p]["energy_J"]["pooled_mean"])
        lo, hi = s["CI95_family_bootstrap"]
        printed = REPORTED_SAVINGS[p]
        assert abs(per_job - printed[0]) < 0.006, (p, per_job, printed)      # guards against drift of the stored results
        assert abs(pooled - printed[1]) < 0.06 * max(printed[1], 1e-3) + 0.0006, (p, pooled, printed)
        rows.append({"baseline": p, "n": hw["N"],
                     "mean_per_job_saving_pct_reported": printed[0],
                     "mean_per_job_saving_pct_full_precision": round(per_job, 4),
                     "ci95_family_bootstrap_lo": round(lo, 2) if has_ci else "",
                     "ci95_family_bootstrap_hi": round(hi, 2) if has_ci else "",
                     "pooled_saving_pct_reported": printed[1],
                     "pooled_saving_pct_full_precision": float(f"{pooled:.4g}")})
    with open(OUT / "savings_vs_baselines_hardware_only.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    # hardware + simulator (every energy-aware policy picks SIM-fallback)
    pr = jload(R2 / "exp05_precision.json")["05e_headline_recompute"]["frozen_pipeline_HWSIM_S3_frozen_cert"]
    hs = [{"baseline": b, "n": pr["N"], "mean_per_job_saving_pct": round(pr[f"savings_vs_{b}_mean_pct"], 2)}
          for b in ["Fidelity-first", "Cost-first", "Time-first", "MinQueueWait", "Balanced", "RoundRobin-Feasible"]]
    with open(OUT / "savings_vs_baselines_hardware_plus_sim.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(hs[0]))
        w.writeheader()
        w.writerows(hs)
    return rows, hs


# ------------------------------------------------------------------ noise sweep
def noise_table():
    A = jload(R2 / "exp02_partA.json")
    rows = []
    for key in ["sigma5", "sigma10", "sigma20", "sigma35"]:
        v = A["hw_only"][key]
        lo, hi = v["cluster_boot_CI_seed13"]
        rows.append({"sigma_pct": v["sigma_pct"], "n_instances": v["n_instances"], "draws_per_instance": v["K"],
                     "pooled_gap_pct": round(v["pooled_mean_gap_pct"], 4),
                     "ci95_lo_pct": round(lo, 4), "ci95_hi_pct": round(hi, 4),
                     "flip_rate_pct": round(v["flip_rate_pct"], 4),
                     "family_median_pct": round(v["family_median"], 4),
                     "family_max_pct": round(v["family_max"], 4),
                     "n_eff": v["n_eff"],
                     "exact_p": round(v["wilcoxon_exact_greater_p"], 5),
                     "note": "exact p = 2^-n_eff; shows only that affected families move in one direction; not used for inference"})
    with open(OUT / "noise_sweep_hardware_only.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    hs = []
    for key in ["sigma5", "sigma10", "sigma20", "sigma35"]:
        v = A["hw_plus_sim"][key]
        hs.append({"sigma_pct": v["sigma_pct"], "n_instances": v["n_instances"], "draws": v["flip_n"],
                   "flips": v["flip_k"], "pooled_gap_pct": v["pooled_mean_gap_pct"],
                   "flip_rate_cp95_upper_pct": float(f"{v['flip_CP95_pct'][1]:.3g}")})
    with open(OUT / "noise_sweep_hardware_plus_sim.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(hs[0]))
        w.writeheader()
        w.writerows(hs)
    return rows, hs


# ------------------------------------------------------------------ energy-model validation
def energy_validation():
    b = jload(REPO / "config" / "backends.json")["backends"]["SC-A-fast"]
    e1, e2, er = b["e1_uJ"], b["e2_uJ"], b["er_uJ"]
    t1, t2, tr = b["t1_us"], b["t2_us"], b["tr_us"]
    circuits = jload(REPO / "config" / "params.json")["circuits"]
    per = []
    for name, c in circuits.items():
        p = (c["g1"] * e1 + c["g2"] * e2 + c["m"] * er) / (c["g1"] * t1 + c["g2"] * t2 + c["m"] * tr)   # uJ/us = W
        per.append({"benchmark": name, "implied_active_power_w": round(p, 1)})
    mean_w = statistics.mean(x["implied_active_power_w"] for x in per)
    exact_mean = statistics.mean(
        (c["g1"] * e1 + c["g2"] * e2 + c["m"] * er) / (c["g1"] * t1 + c["g2"] * t2 + c["m"] * tr)
        for c in circuits.values())
    out = {
        "description": "Implied active power of SC-A-fast per benchmark: P = (g1*e1 + g2*e2 + m*er)/(g1*t1 + g2*t2 + m*tr), "
                       "parameters of config/backends.json and gate counts of config/params.json. A calibration target, not an independent validation.",
        "idle_power_model_kw": b["P_idle_w"] / 1000.0,
        "idle_power_sources": [
            {"source": "Arute et al. 2019 (Nature, Sycamore)", "low_kw": 26, "high_kw": 26},
            {"source": "Mansfield et al. 2025 (arXiv:2509.12949)", "low_kw": 30, "high_kw": 30},
            {"source": "Davenport, Jones & Thomason 2023 (arXiv:2306.12346)", "low_kw": 20, "high_kw": 30}],
        "mean_implied_active_power_kw": round(exact_mean / 1000.0, 4),
        "mean_implied_active_power_w": round(exact_mean, 1),
        "per_circuit_range_kw": [round(min(x["implied_active_power_w"] for x in per) / 1000.0, 2),
                                 round(max(x["implied_active_power_w"] for x in per) / 1000.0, 2)],
        "per_primitive_implied_power_w": {"one_qubit_gate": round(e1 / t1, 1), "two_qubit_gate": round(e2 / t2, 1),
                                          "readout": round(er / tr, 1)},
        "active_power_reference_range_kw": [1, 2],
        "active_power_source": "Davenport, Jones & Thomason 2023 (arXiv:2306.12346)",
        "per_benchmark_active_power": per,
        "source": "src/build_summary_tables.py (arithmetic on config/backends.json and config/params.json)"}
    with open(OUT / "energy_model_validation.json", "w") as f:
        json.dump(out, f, indent=2)
    return out


if __name__ == "__main__":
    r4, o4 = latency_table()
    print("Decision latency:", {r["backends"]: r["median_decision_ms"] for r in r4})
    r11, h11 = savings_table()
    print("Savings:", [(r["baseline"], r["mean_per_job_saving_pct_reported"], r["mean_per_job_saving_pct_full_precision"], r["pooled_saving_pct_reported"], r["pooled_saving_pct_full_precision"]) for r in r11])
    r15, h15 = noise_table()
    print("Noise sweep:", [(r["sigma_pct"], r["pooled_gap_pct"], r["flip_rate_pct"], r["n_eff"]) for r in r15])
    ev = energy_validation()
    print("Energy model:", ev["mean_implied_active_power_w"], "W; range kW", ev["per_circuit_range_kw"],
          "; per primitive W", ev["per_primitive_implied_power_w"])
