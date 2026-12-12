"""
experiment_e1_marginal_vs_attributed.py
=========================================
Resolves R1-1: Marginal vs. Attributed Energy Sensitivity Analysis.

Adds:
  energy_marginal(C, b, s) = s * (g1*e1 + g2*e2 + m*er)   [active term only]
  energy_attributed(C, b, s) = energy_marginal + P * Tactive  [= current Eq. 2]

Then re-evaluates EQOS and all baselines under energy_marginal, holding
everything else (circuits, backends, τ, Monte Carlo seeds) fixed.

Also computes the idle-fraction diagnostic:
  idle_fraction = P*Tactive / energy_attributed    per (backend × circuit)
"""
import os, sys, json
import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, os.path.dirname(__file__))
RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results")

from energy_model import EnergyModel, BACKEND_PROFILES, CircuitProfile, ExecutionEstimate
from scheduler import (eqos_schedule, baseline_fidelity_greedy, baseline_cost_greedy,
                        baseline_time_greedy, baseline_weighted_multiobjective,
                        baseline_round_robin, SHOT_OPTIONS)
import benchmarks


# ──────────────────────────────────────────────────────────────────────────────
# Marginal-energy helper: same model, but idle term excluded
# ──────────────────────────────────────────────────────────────────────────────

def energy_marginal(model: EnergyModel, circ: CircuitProfile, backend_name: str, shots: int) -> float:
    """Active (marginal) energy only — omits the idle-power × active-time term."""
    p = model.profiles[backend_name]
    active_energy_j = (
        circ.n_1q_gates * p.single_qubit_gate_energy_uj
        + circ.n_2q_gates * p.two_qubit_gate_energy_uj
        + circ.n_measure * p.readout_energy_uj
    ) * shots * 1e-6
    return active_energy_j


def energy_attributed(model: EnergyModel, circ: CircuitProfile, backend_name: str, shots: int) -> float:
    """Full attributed energy (current Eq. 2): active + idle × active-time."""
    p = model.profiles[backend_name]
    gate_time_s = (
        circ.n_1q_gates * p.single_qubit_gate_time_ns
        + circ.n_2q_gates * p.two_qubit_gate_time_ns
        + circ.n_measure * p.readout_time_ns
    ) * 1e-9
    active_j = energy_marginal(model, circ, backend_name, shots)
    idle_j = p.idle_power_w * gate_time_s * shots
    return active_j + idle_j


def idle_fraction(model: EnergyModel, circ: CircuitProfile, backend_name: str, shots: int) -> float:
    p = model.profiles[backend_name]
    gate_time_s = (
        circ.n_1q_gates * p.single_qubit_gate_time_ns
        + circ.n_2q_gates * p.two_qubit_gate_time_ns
        + circ.n_measure * p.readout_time_ns
    ) * 1e-9
    idle_j = p.idle_power_w * gate_time_s * shots
    total_j = energy_attributed(model, circ, backend_name, shots)
    return idle_j / total_j if total_j > 0 else 0.0


# ──────────────────────────────────────────────────────────────────────────────
# EQOS and baselines under marginal-energy mode
# ──────────────────────────────────────────────────────────────────────────────

def _candidates_marginal(model, circ, backend_names):
    """Return ExecutionEstimates but with energy_j replaced by marginal energy."""
    from copy import copy
    out = []
    for b in backend_names:
        for s in SHOT_OPTIONS:
            est = model.estimate(circ, b, s)
            # Override energy fields for marginal-only evaluation
            marg = energy_marginal(model, circ, b, s)
            est2 = ExecutionEstimate(
                backend=b, circuit=circ.name, shots=s,
                energy_j=marg,
                energy_active_j=marg,
                energy_idle_j=0.0,
                wall_time_s=est.wall_time_s,
                est_fidelity=est.est_fidelity,
                cost_usd=est.cost_usd,
            )
            out.append(est2)
    return out


def eqos_marginal(model, circ, backend_names, tau):
    cands = _candidates_marginal(model, circ, backend_names)
    feasible = [c for c in cands if c.est_fidelity >= tau]
    if not feasible:
        return None
    return min(feasible, key=lambda c: c.energy_j)


def baseline_fidelity_marginal(model, circ, backend_names, tau):
    cands = _candidates_marginal(model, circ, backend_names)
    feasible = [c for c in cands if c.est_fidelity >= tau]
    if not feasible:
        return None
    return max(feasible, key=lambda c: c.est_fidelity)


def baseline_cost_marginal(model, circ, backend_names, tau):
    cands = _candidates_marginal(model, circ, backend_names)
    feasible = [c for c in cands if c.est_fidelity >= tau]
    if not feasible:
        return None
    return min(feasible, key=lambda c: c.cost_usd)


def baseline_time_marginal(model, circ, backend_names, tau):
    cands = _candidates_marginal(model, circ, backend_names)
    feasible = [c for c in cands if c.est_fidelity >= tau]
    if not feasible:
        return None
    return min(feasible, key=lambda c: c.wall_time_s)


# ──────────────────────────────────────────────────────────────────────────────
# Idle-fraction diagnostic table
# ──────────────────────────────────────────────────────────────────────────────

def compute_idle_fractions():
    model = EnergyModel()
    rows = []
    shots_ref = SHOT_OPTIONS[1]  # middle shot count as reference
    for bname, fn in benchmarks.ALL_BENCHMARKS.items():
        circ, _ = fn()
        for bk in BACKEND_PROFILES.keys():
            for s in SHOT_OPTIONS:
                idf = idle_fraction(model, circ, bk, s)
                attr = energy_attributed(model, circ, bk, s)
                marg = energy_marginal(model, circ, bk, s)
                rows.append(dict(
                    circuit=bname, backend=bk, shots=s,
                    energy_attributed_j=round(attr, 6),
                    energy_marginal_j=round(marg, 6),
                    idle_fraction=round(idf, 4),
                    idle_power_w=BACKEND_PROFILES[bk].idle_power_w,
                ))
    df = pd.DataFrame(rows)
    out = os.path.join(RESULTS_DIR, "e1_idle_fraction_diagnostic.csv")
    df.to_csv(out, index=False)
    print(f"[E1] Idle-fraction diagnostic saved: {out}")

    # Summary per backend (averaged over circuits and shots)
    summary = df.groupby("backend")["idle_fraction"].agg(["mean", "min", "max"]).round(4)
    print("\n[E1] Idle fraction per backend (mean over circuits & shots):")
    print(summary.to_string())
    return df


# ──────────────────────────────────────────────────────────────────────────────
# Re-evaluate deterministic-magnitude tables under marginal energy
# ──────────────────────────────────────────────────────────────────────────────

SCENARIOS = {
    "hardware_only": ["SC-A-fast", "SC-B-lowpower", "TI-C-precise"],
    "hardware_plus_sim": ["SC-A-fast", "SC-B-lowpower", "TI-C-precise", "SIM-fallback"],
}

JITTER_STD_FRAC = 0.15
N_MC_PER_CONFIG = 100
FIDELITY_THRESHOLDS = [0.5, 0.7, 0.85]


def jittered_profile(base, rng):
    def j(x):
        return max(0, int(round(x * (1 + rng.normal(0, JITTER_STD_FRAC)))))
    return CircuitProfile(
        name=base.name, n_qubits=base.n_qubits, depth=j(base.depth),
        n_1q_gates=j(base.n_1q_gates), n_2q_gates=j(base.n_2q_gates),
        n_measure=base.n_measure,
    )


def recompute_marginal_tables():
    model = EnergyModel()
    base_profiles = {name: fn()[0] for name, fn in benchmarks.ALL_BENCHMARKS.items()}

    for scen_name, backend_names in SCENARIOS.items():
        print(f"\n[E1] Re-computing marginal mode for scenario: {scen_name}")
        rng_master = np.random.default_rng(20260711)  # same seed as original
        savings_rows = []

        for bname, base_prof in base_profiles.items():
            for tau in FIDELITY_THRESHOLDS:
                eqos_energies, fid_energies, cost_energies, time_energies, rr_energies = [], [], [], [], []
                for trial in range(N_MC_PER_CONFIG):
                    rng = np.random.default_rng(rng_master.integers(0, 2**31 - 1))
                    prof = jittered_profile(base_prof, rng)

                    eqos_c = eqos_marginal(model, prof, backend_names, tau)
                    fid_c = baseline_fidelity_marginal(model, prof, backend_names, tau)
                    cost_c = baseline_cost_marginal(model, prof, backend_names, tau)
                    time_c = baseline_time_marginal(model, prof, backend_names, tau)

                    if eqos_c is None:
                        continue
                    eqos_energies.append(eqos_c.energy_j)
                    if fid_c: fid_energies.append(fid_c.energy_j)
                    if cost_c: cost_energies.append(cost_c.energy_j)
                    if time_c: time_energies.append(time_c.energy_j)

                if not eqos_energies:
                    continue

                eqos_arr = np.array(eqos_energies)
                for bline, bline_arr in [
                    ("Fidelity-Greedy", np.array(fid_energies) if fid_energies else eqos_arr),
                    ("Cost-Greedy", np.array(cost_energies) if cost_energies else eqos_arr),
                    ("Time-Greedy", np.array(time_energies) if time_energies else eqos_arr),
                ]:
                    n_pairs = min(len(eqos_arr), len(bline_arr))
                    if n_pairs < 5:
                        continue
                    diffs = bline_arr[:n_pairs] - eqos_arr[:n_pairs]
                    pct = 100.0 * diffs.mean() / bline_arr[:n_pairs].mean()
                    savings_rows.append(dict(
                        scenario=scen_name, benchmark=bname, tau=tau,
                        baseline=bline, n_pairs=n_pairs,
                        mean_savings_pct_marginal=round(pct, 3),
                    ))

        out = os.path.join(RESULTS_DIR, f"e1_marginal_savings_{scen_name}.csv")
        pd.DataFrame(savings_rows).to_csv(out, index=False)
        print(f"[E1] Saved: {out}")

    # Now compare attributed vs marginal savings per scenario
    for scen_name in SCENARIOS:
        marg_df = pd.read_csv(os.path.join(RESULTS_DIR, f"e1_marginal_savings_{scen_name}.csv"))
        orig_df = pd.read_csv(os.path.join(RESULTS_DIR, f"table_deterministic_magnitude_{scen_name}.csv"))

        print(f"\n[E1] Attributed vs. Marginal savings comparison ({scen_name}):")
        for bline in ["Fidelity-Greedy", "Cost-Greedy", "Time-Greedy"]:
            m_sub = marg_df[marg_df.baseline == bline]
            if m_sub.empty:
                continue
            mean_marg = m_sub["mean_savings_pct_marginal"].mean()
            # Original attributed: find in orig_df
            label = f"EQOS vs {bline}"
            o_sub = orig_df[orig_df["comparison"] == label]
            mean_attr = o_sub["mean_energy_savings_pct"].values[0] if len(o_sub) > 0 else float("nan")
            print(f"  vs {bline}: attributed={mean_attr:.2f}%  marginal={mean_marg:.2f}%")


# ──────────────────────────────────────────────────────────────────────────────
# Backend-choice comparison: attributed vs marginal
# ──────────────────────────────────────────────────────────────────────────────

def backend_choice_comparison():
    model = EnergyModel()
    base_profiles = {name: fn()[0] for name, fn in benchmarks.ALL_BENCHMARKS.items()}

    rows = []
    rng_master = np.random.default_rng(20260711)
    for scen_name, backend_names in SCENARIOS.items():
        for bname, base_prof in base_profiles.items():
            for tau in FIDELITY_THRESHOLDS:
                for trial in range(N_MC_PER_CONFIG):
                    rng = np.random.default_rng(rng_master.integers(0, 2**31 - 1))
                    prof = jittered_profile(base_prof, rng)

                    # Attributed mode (standard EQOS)
                    from scheduler import eqos_schedule
                    r_attr = eqos_schedule(model, prof, backend_names, tau)
                    # Marginal mode
                    r_marg = eqos_marginal(model, prof, backend_names, tau)

                    if r_attr.feasible and r_marg is not None:
                        same = r_attr.chosen_backend == r_marg.backend
                        rows.append(dict(
                            scenario=scen_name, benchmark=bname, tau=tau, trial=trial,
                            attributed_backend=r_attr.chosen_backend,
                            marginal_backend=r_marg.backend,
                            same_choice=same,
                        ))

    df = pd.DataFrame(rows)
    out = os.path.join(RESULTS_DIR, "e1_backend_choice_comparison.csv")
    df.to_csv(out, index=False)
    pct_agree = 100 * df["same_choice"].mean()
    print(f"\n[E1] Backend-choice agreement (attributed vs marginal): {pct_agree:.2f}%")
    per_scen = df.groupby("scenario")["same_choice"].mean().apply(lambda x: round(100*x, 2))
    print(f"  Per scenario: {per_scen.to_dict()}")
    per_bench = df.groupby("benchmark")["same_choice"].mean().apply(lambda x: round(100*x, 2))
    print(f"  Per benchmark: {per_bench.to_dict()}")
    return df


def main():
    print("=" * 70)
    print("EXPERIMENT E1: Marginal vs. Attributed Energy Sensitivity")
    print("=" * 70)
    print("\n--- Step 1: Idle-fraction diagnostic ---")
    compute_idle_fractions()
    print("\n--- Step 2: Deterministic-magnitude tables under marginal energy ---")
    recompute_marginal_tables()
    print("\n--- Step 3: Backend-choice comparison (attributed vs marginal) ---")
    backend_choice_comparison()
    print("\n[E1] Complete.")


if __name__ == "__main__":
    main()
