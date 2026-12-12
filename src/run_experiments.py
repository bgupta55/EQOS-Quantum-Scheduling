"""
run_experiments.py (REVISED per AUDIT.md)
===========================================
Three experiment layers:

  LAYER 1 - circuit-grounded candidate table (real transpiled gate counts,
  no jitter): a deterministic worked-example table for every benchmark x
  backend x shot combination.

  LAYER 2 - Monte Carlo workload study (jittered gate counts, seeded): now
  computes DETERMINISTIC magnitude savings (EQOS vs. Fidelity-Greedy,
  Cost-Greedy, Time-Greedy, Weighted-MultiObj, Round-Robin) -- no p-values,
  since these comparisons are decided by construction (AUDIT.md Sec.1).

  LAYER 3 (NEW) - Predictive-EQOS noise sweep: the genuinely stochastic
  comparison. For several realistic prediction-noise levels (5%, 10%, 20%,
  35%), repeatedly re-draw the noisy predictor's choice against the SAME
  jittered circuit instances used in Layer 2, and record the realized
  energy gap to true EQOS. This is what supports a real paired
  significance test in the revised paper.

All three layers now run over: 9 benchmarks x 2 backend scenarios
(hardware-only: SC-A/SC-B/TI-C; hardware+simulator: + SIM-fallback).
"""
from __future__ import annotations
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))

from energy_model import EnergyModel, BACKEND_PROFILES, CircuitProfile
from scheduler import run_all_policies, eqos_schedule, predictive_eqos_schedule, POLICIES
import benchmarks

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results")
os.makedirs(RESULTS_DIR, exist_ok=True)

FIDELITY_THRESHOLDS = [0.5, 0.7, 0.85]
N_MC_PER_CONFIG = 100
JITTER_STD_FRAC = 0.15
NOISE_LEVELS = [0.05, 0.10, 0.20, 0.35]   # realistic prediction-error levels for Layer 3
N_NOISE_TRIALS_PER_CONFIG = 30            # noise re-draws per (benchmark, tau, MC-instance) -- keeps runtime bounded

SCENARIOS = {
    "hardware_only": ["SC-A-fast", "SC-B-lowpower", "TI-C-precise"],
    "hardware_plus_sim": ["SC-A-fast", "SC-B-lowpower", "TI-C-precise", "SIM-fallback"],
}


def jittered_profile(base: CircuitProfile, rng: np.random.Generator) -> CircuitProfile:
    def j(x):
        return max(0, int(round(x * (1 + rng.normal(0, JITTER_STD_FRAC)))))
    return CircuitProfile(
        name=base.name, n_qubits=base.n_qubits, depth=j(base.depth),
        n_1q_gates=j(base.n_1q_gates), n_2q_gates=j(base.n_2q_gates),
        n_measure=base.n_measure,
    )


def main():
    model = EnergyModel()
    base_profiles = {}
    for name, fn in benchmarks.ALL_BENCHMARKS.items():
        prof, _ = fn()
        base_profiles[name] = prof
    print(f"{len(base_profiles)} benchmarks loaded: {list(base_profiles.keys())}")

    for scen_name, backend_names in SCENARIOS.items():
        print(f"\n=== Scenario: {scen_name}  (backends={backend_names}) ===")

        # ---------------- Layer 1 ----------------
        layer1_rows = []
        for bname, prof in base_profiles.items():
            for tau in FIDELITY_THRESHOLDS:
                for r in run_all_policies(model, prof, backend_names, tau, rr_counter=0,
                                           predictive_noise_frac=0.10, rng=np.random.default_rng(0)):
                    layer1_rows.append(dict(layer="circuit_grounded", scenario=scen_name,
                                             benchmark=bname, tau=tau, **r.__dict__))
        with open(os.path.join(RESULTS_DIR, f"layer1_circuit_grounded_{scen_name}.json"), "w") as f:
            json.dump(layer1_rows, f, indent=2)
        print(f"Layer 1 rows: {len(layer1_rows)}")

        # ---------------- Layer 2 (deterministic-magnitude Monte Carlo) ----------------
        rng_master = np.random.default_rng(20260711)
        layer2_rows = []
        mc_id = 0
        mc_instances = []  # keep the jittered profiles for reuse in Layer 3
        for bname, base_prof in base_profiles.items():
            for tau in FIDELITY_THRESHOLDS:
                for trial in range(N_MC_PER_CONFIG):
                    rng = np.random.default_rng(rng_master.integers(0, 2**31 - 1))
                    prof = jittered_profile(base_prof, rng)
                    results = run_all_policies(model, prof, backend_names, tau, rr_counter=trial,
                                                predictive_noise_frac=0.10, rng=np.random.default_rng(0))
                    for r in results:
                        layer2_rows.append(dict(layer="monte_carlo", scenario=scen_name, mc_id=mc_id,
                                                 benchmark=bname, tau=tau, trial=trial, **r.__dict__))
                    mc_instances.append((mc_id, bname, tau, prof))
                    mc_id += 1
        with open(os.path.join(RESULTS_DIR, f"layer2_monte_carlo_{scen_name}.json"), "w") as f:
            json.dump(layer2_rows, f, indent=2)
        print(f"Layer 2 rows: {len(layer2_rows)}  ({mc_id} Monte Carlo instances x {len(POLICIES)} policies)")
        infeasible = sum(1 for r in layer2_rows if not r["feasible"])
        print(f"Infeasible (policy, instance) pairs: {infeasible} / {len(layer2_rows)}")

        # ---------------- Layer 3 (NEW: Predictive-EQOS noise sweep) ----------------
        layer3_rows = []
        noise_rng = np.random.default_rng(777)
        for mc_id2, bname, tau, prof in mc_instances:
            r_true = eqos_schedule(model, prof, backend_names, tau)
            if not r_true.feasible:
                continue
            for noise in NOISE_LEVELS:
                for k in range(N_NOISE_TRIALS_PER_CONFIG):
                    r_pred = predictive_eqos_schedule(model, prof, backend_names, tau, noise, noise_rng)
                    if r_pred.feasible:
                        layer3_rows.append(dict(
                            scenario=scen_name, mc_id=mc_id2, benchmark=bname, tau=tau,
                            noise_frac=noise, trial=k,
                            true_energy_j=r_true.energy_j, predictive_energy_j=r_pred.energy_j,
                            gap_j=r_pred.energy_j - r_true.energy_j,
                            true_backend=r_true.chosen_backend, predictive_backend=r_pred.chosen_backend,
                        ))
        with open(os.path.join(RESULTS_DIR, f"layer3_noise_sweep_{scen_name}.csv.gz"), "wb") as f:
            import gzip, io, csv
            buf = io.StringIO()
            if layer3_rows:
                writer = csv.DictWriter(buf, fieldnames=list(layer3_rows[0].keys()))
                writer.writeheader()
                writer.writerows(layer3_rows)
            f.write(gzip.compress(buf.getvalue().encode("utf-8")))
        print(f"Layer 3 (noise sweep) rows: {len(layer3_rows)}  (written as compressed CSV)")


if __name__ == "__main__":
    main()
