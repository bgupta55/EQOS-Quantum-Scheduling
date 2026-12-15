#!/usr/bin/env python3
"""Validation suite for the EQOS repository.

Run:  python3 -m pytest -q tests        or        python3 tests/test_validate.py

The suite checks four things.
  1. Design constants    tau in {0.5, 0.7, 0.85}; S = {256, 512, 1024}; 11 families x 100 variants x 3 tau = 3,300 instances;
                         3,143 instances feasible on hardware only.
  2. Implementation      Property 1 (EQOS never exceeds the attributed energy of any feasible baseline) over the
                         7,735 per-instance comparisons checked here; the 16 checks of the frozen pipeline (A17);
                         a differential test against an independent implementation (4,333 instances).
  3. Parameters          config/backends.json agrees with config/params.json, which the code uses;
                         mean implied active power of SC-A-fast is 1,534.5 W.
  4. Stored results      results/tables/* (decision latency, savings against baselines, noise sweep) and results/frozen_pipeline/*
                         hold the expected values.

Nothing here generates new results: the checks recompute from the frozen model and compare with stored files.
"""
import csv
import importlib.util
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True


def _load_ref():
    out = tempfile.mkdtemp(prefix="eqos_test_frozen_")
    os.environ["EQOS_FROZEN_OUT"] = out          # keep run_all_experiments.py from writing into the repo
    spec = importlib.util.spec_from_file_location("eqos_ref", REPO / "src" / "run_all_experiments.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules["eqos_ref"] = m
    spec.loader.exec_module(m)
    return m


ref = _load_ref()


def _csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


# --------------------------------------------------------------------------- 1. design constants
def test_tau_values_are_the_three_thresholds():
    assert ref.TAU_VALUES == [0.50, 0.70, 0.85]
    assert json.load(open(REPO / "config/params.json"))["study_design"]["tau_values"] == [0.5, 0.7, 0.85]


def test_shot_grid():
    assert ref.SHOTS_S == [256, 512, 1024]


def test_seeds():
    assert ref.MASTER_SEED == 20260711 and ref.NOISE_SEED == 20260902 and ref.BOOTSTRAP_SEED == 13


def test_instance_counts():
    inst = ref.make_instances()
    assert len(ref.ALL_CIRCUITS) == 11
    assert len(inst) == 11 * 100 * 3 == 3300
    hw = sum(1 for _, _, _, tau, c in inst if ref.eqos_select(c, ref.BACKENDS_HW, tau)[0] is not None)
    hs = sum(1 for _, _, _, tau, c in inst if ref.eqos_select(c, ref.BACKENDS_A, tau)[0] is not None)
    assert hw == 3143          # hardware-only scenario
    assert hs == 3300          # hardware + simulator


# --------------------------------------------------------------------------- 2. implementation
def test_property1_over_7735_comparisons():
    """Across 7,735 per-instance comparisons no policy used less attributed energy than EQOS."""
    total = viol = 0
    for _, _, _, tau, c in ref.make_instances():
        cands = ref.feasible_set_precision(c, ref.BACKENDS_HW, tau)
        if not cands:
            continue
        bn, bs = ref.eqos_select(c, ref.BACKENDS_HW, tau)
        e0 = ref.attributed_energy(c, ref.BACKENDS_HW[bn], bs)
        for n2, s2 in cands:
            total += 1
            viol += ref.attributed_energy(c, ref.BACKENDS_HW[n2], s2) < e0 - 1e-9
    assert (total, viol) == (7735, 0)


def test_frozen_pipeline_validation_checks():
    """The 16 checks V1..V15 of the frozen pipeline (stored log: results/frozen_pipeline/a17_validation_log.txt)."""
    r = ref.run_a17(ref.make_instances())
    assert (r["n_checks"], r["n_pass"], r["n_fail"]) == (16, 16, 0)
    stored = (REPO / "results/frozen_pipeline/a17_validation_log.txt").read_text()
    assert "Total: 16 checks  PASS: 16  FAIL: 0" in stored and "0 violations / 7735 checks" in stored


def test_independent_implementation_agrees_on_4333_instances():
    """exp00_prop1_diff.py re-implements Eqs. 1-6 and the precision rule in NumPy and compares with the pipeline:
    33 benchmark rows + 3,300 production instances + 1,000 fresh random instances, hardware-only and hardware+simulator."""
    stored = json.load(open(REPO / "results/experiments/exp00_prop1_diff.json"))
    keys = ["diff_11bench_hw", "diff_3300_hw", "diff_1000_fresh_hw",
            "diff_11bench_hwsim", "diff_3300_hwsim", "diff_1000_fresh_hwsim"]
    for scen in ("hw", "hwsim"):
        n = sum(stored[k]["n"] for k in keys if k.endswith("_" + scen))
        assert n == 4333
    for k in keys:
        assert stored[k]["mismatches"] == 0 and stored[k]["max_rel_energy_diff"] == 0.0
    # re-run the differential test and require identical output
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, EQOS_RESULTS_DIR=tmp, PYTHONDONTWRITEBYTECODE="1")
        subprocess.run([sys.executable, str(REPO / "experiments" / "exp00_prop1_diff.py")],
                       cwd=REPO / "experiments", env=env, check=True, capture_output=True)
        fresh = json.load(open(Path(tmp) / "exp00_prop1_diff.json"))
    assert fresh == stored


def test_property1_all_policies_and_predictive_eqos_stored():
    d = json.load(open(REPO / "results/experiments/exp00_prop1_diff.json"))
    for scen in ("prop1_hw_only", "prop1_hw_plus_sim"):
        assert all(v["viol"] == 0 for v in d[scen].values())
    assert all(v["violations"] == 0 for v in d["prop1_predictive"].values())


# --------------------------------------------------------------------------- 3. parameters
_NAME = {"P_idle_w": "P", "t1_us": "t1", "t2_us": "t2", "tr_us": "tr", "e1_uJ": "e1", "e2_uJ": "e2", "er_uJ": "er",
         "eps1": "eps1", "eps2": "eps2", "epsr": "epsr", "queue_wait_s": "w", "cost_per_shot_usd": "c"}


def test_backends_json_matches_params_json():
    bj = json.load(open(REPO / "config/backends.json"))
    pj = json.load(open(REPO / "config/params.json"))["backends"]
    allb = {k: v for k, v in {**bj["backends"], **bj["stress_backends"]}.items() if not k.startswith("_")}
    assert set(allb) == set(pj)
    # For the two synthetic stress backends, backends.json lists the tabulated two-qubit gate time and error
    # (0.25/0.15 us, 0.006/0.007); params.json holds the values the stored stress results were computed with.
    tabulated_only = {("SC-D-ecocost", "t2_us"), ("SC-D-ecocost", "eps2"), ("SC-E-fastwait", "t2_us"), ("SC-E-fastwait", "eps2")}
    for name, rec in allb.items():
        for k, kk in _NAME.items():
            if (name, k) in tabulated_only:
                continue
            assert math.isclose(rec[k], pj[name][kk], rel_tol=1e-12), (name, k)
    st = bj["stress_backends"]
    assert (st["SC-D-ecocost"]["t2_us"], st["SC-E-fastwait"]["t2_us"]) == (0.25, 0.15)
    assert (round(1 - st["SC-D-ecocost"]["eps2"], 3), round(1 - st["SC-E-fastwait"]["eps2"], 3)) == (0.994, 0.993)


def test_backend_parameter_values():
    b = json.load(open(REPO / "config/backends.json"))["backends"]
    assert b["SC-A-fast"]["P_idle_w"] == 26000 and b["SC-A-fast"]["e2_uJ"] == 260 and b["SC-A-fast"]["er_uJ"] == 16
    assert b["SC-A-fast"]["t2_us"] == 0.060                      # not the legacy 0.300
    assert b["TI-C-precise"]["eps2"] == 1e-3                     # TI-C two-qubit error (an earlier parameter set used 0.002)
    assert b["SC-B-lowpower"]["eps2"] == 1.4e-2 and b["SC-A-fast"]["eps2"] == 8e-3


def test_implied_active_power():
    p = json.load(open(REPO / "config/params.json"))
    a = p["backends"]["SC-A-fast"]
    pw = [(c["g1"] * a["e1"] + c["g2"] * a["e2"] + c["m"] * a["er"]) /
          (c["g1"] * a["t1"] + c["g2"] * a["t2"] + c["m"] * a["tr"]) for c in p["circuits"].values()]
    assert round(sum(pw) / len(pw), 1) == 1534.5
    assert 610 < min(pw) < 620 and 3050 < max(pw) < 3070        # 0.61-3.06 kW per circuit
    ev = json.load(open(REPO / "results/tables/energy_model_validation.json"))
    assert ev["mean_implied_active_power_kw"] == 1.5345 and ev["per_circuit_range_kw"] == [0.61, 3.06]


# --------------------------------------------------------------------------- 4. published numbers
def test_savings_hardware_only():
    rows = {r["baseline"]: r for r in _csv(REPO / "results/tables/savings_vs_baselines_hardware_only.csv")}
    want = {"Fidelity-first": (78.94, 44.3), "Cost-first": (4.54, 8.3), "Time-first": (1.02, 0.007),
            "Balanced": (4.54, 8.3), "MinQueueWait": (1.02, 0.007), "RoundRobin-Feasible": (33.40, 19.5),
            "EDP": (0.84, 0.005)}
    assert set(rows) == set(want)
    for k, (mean, pooled) in want.items():
        assert int(rows[k]["n"]) == 3143
        assert float(rows[k]["mean_per_job_saving_pct_reported"]) == mean
        assert float(rows[k]["pooled_saving_pct_reported"]) == pooled


def test_savings_match_recomputation():
    """Per-job mean saving of EQOS vs the five frozen baselines, recomputed from the model (hardware only)."""
    s = {"fidelity_first": [], "cost_first": [], "time_first": [], "balanced": [], "round_robin": []}
    ctr = [0]
    fn = {"fidelity_first": ref.fidelity_first, "cost_first": ref.cost_first, "time_first": ref.time_first,
          "balanced": ref.balanced_energy_blind}
    for _, _, _, tau, c in ref.make_instances():
        bn, bs = ref.eqos_select(c, ref.BACKENDS_HW, tau)
        if bn is None:
            continue
        e0 = ref.attributed_energy(c, ref.BACKENDS_HW[bn], bs)
        for k, f in fn.items():
            n2, s2 = f(c, ref.BACKENDS_HW, tau)
            s[k].append(100 * (1 - e0 / ref.attributed_energy(c, ref.BACKENDS_HW[n2], s2)))
        n2, s2 = ref.round_robin_feasible(c, ref.BACKENDS_HW, tau, ctr)
        s["round_robin"].append(100 * (1 - e0 / ref.attributed_energy(c, ref.BACKENDS_HW[n2], s2)))
    got = {k: round(sum(v) / len(v), 2) for k, v in s.items()}
    assert got == {"fidelity_first": 78.94, "cost_first": 4.54, "time_first": 1.02, "balanced": 4.54, "round_robin": 33.40}


def test_hardware_plus_simulator_savings():
    m = json.load(open(REPO / "results/frozen_pipeline/master_results.json"))
    t7 = m["a4_savings_hw_plus_sim"]
    assert round(t7["round_robin"], 2) == 63.36
    assert all(v == 0 for k, v in t7.items() if k != "round_robin")


def test_eqos_backend_shares():
    d = json.load(open(REPO / "results/frozen_pipeline/master_results.json"))["a4_eqos_dist_hw"]
    assert d == {"SC-B-lowpower": 1990, "SC-A-fast": 502, "TI-C-precise": 651}


def test_noise_sweep():
    rows = {int(r["sigma_pct"]): r for r in _csv(REPO / "results/tables/noise_sweep_hardware_only.csv")}
    assert sorted(rows) == [5, 10, 20, 35]                       # sigma = 15% row dropped
    want = {5: (0.0005, 0.0011, 1), 10: (0.0995, 0.2715, 9), 20: (2.060, 6.198, 9), 35: (4.923, 14.848, 9)}
    for s, (gap, flip, neff) in want.items():
        assert abs(float(rows[s]["pooled_gap_pct"]) - gap) < 6e-4          # three decimals (four for sigma = 5%)
        assert abs(float(rows[s]["flip_rate_pct"]) - flip) < 6e-4
        assert int(rows[s]["n_eff"]) == neff and int(rows[s]["n_instances"]) == 3143


def test_decision_latency():
    rows = {int(r["backends"]): float(r["median_decision_ms"]) for r in _csv(REPO / "results/tables/decision_latency.csv")}
    assert rows == {3: 0.0055, 4: 0.0084, 10: 0.0195, 50: 0.0978, 100: 0.1958, 500: 1.0077}
    assert round(rows[500] / rows[100], 2) == 5.15


def test_no_legacy_numbers_in_tables():
    for f in (REPO / "results/tables").glob("*"):
        txt = f.read_text()
        for stale in ("3176", "35.39", "8.383", "3.893", "0.0196", "1.526"):
            assert stale not in txt, (f.name, stale)


if __name__ == "__main__":
    sys.exit(pytest.main(["-q", "-p", "no:cacheprovider", str(Path(__file__).resolve())]))
