"""
experiment_e3_close_energy.py
================================
Resolves R1-6: Close-Energy Backend Robustness Experiment.

Constructs synthetic backend pairs at controlled idle-power separations
(5%, 10%, 20%) and re-runs the full Predictive-EQOS noise sweep to
characterise how robustness degrades as backends become energetically
similar.

The paper's original result showed strong robustness (§8.2) with backends
separated by 1.83× – 74×. This experiment directly tests Reviewer 1's
hypothesis that this is an artifact of the wide separation.
"""
import os, sys, json, gzip, io, csv
import numpy as np
import pandas as pd
from scipy import stats
import dataclasses

sys.path.insert(0, os.path.dirname(__file__))
RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results")

from energy_model import EnergyModel, BackendProfile, BACKEND_PROFILES, CircuitProfile
from scheduler import eqos_schedule, predictive_eqos_schedule, SHOT_OPTIONS
import benchmarks

CLOSE_SEED = 20260902
FIDELITY_THRESHOLDS = [0.5, 0.7, 0.85]
N_MC_PER_CONFIG = 100
JITTER_STD_FRAC = 0.15
NOISE_LEVELS = [0.05, 0.10, 0.20, 0.35]
N_NOISE_TRIALS_PER_CONFIG = 30
N_BOOT = 10_000
BOOT_SEED = 13
ALPHA = 0.05
N_COMPARISONS = 8
ALPHA_CORRECTED = ALPHA / N_COMPARISONS

FAMILIES = [
    "QFT", "Grover", "VQE", "QAOA-wide", "QAOA-deep",
    "BernsteinVazirani", "DeutschJozsa", "GHZ", "RepetitionCode",
    "QFT-16q-large", "GHZ-20q-large",
]


# ──────────────────────────────────────────────────────────────────────────────
# Synthetic close-energy backend-pair construction
# ──────────────────────────────────────────────────────────────────────────────
# Reference: SC-B-lowpower (11,000 W idle) as the base for the close-energy pair.
# Interpolate active-energy constants between SC-A and SC-B.
# Separations: 5%, 10%, 20% above the SC-B baseline value.

REF = BACKEND_PROFILES["SC-B-lowpower"]

def make_close_pair(sep_frac: float, label_suffix: str):
    """
    Create two backends:
      - D: reference (same as SC-B parameters at 12 kW idle — slightly re-anchored
           to give a round reference number)
      - E: sep_frac * 100 % higher idle power than D

    Active-energy constants are interpolated between SC-A and SC-B validated
    values and held equal between D and E (to isolate the idle-power effect
    on robustness — per §9.2 of the blueprint).

    All profiles labeled SYNTHETIC.
    """
    P_base = 12000.0  # reference idle power (round number, within superconducting QPU range)
    P_close = P_base * (1.0 + sep_frac)  # E is sep_frac above D

    # Interpolated per-gate energy (midpoint between SC-A and SC-B values)
    sc_a = BACKEND_PROFILES["SC-A-fast"]
    sc_b = BACKEND_PROFILES["SC-B-lowpower"]
    e1 = (sc_a.single_qubit_gate_energy_uj + sc_b.single_qubit_gate_energy_uj) / 2
    e2 = (sc_a.two_qubit_gate_energy_uj + sc_b.two_qubit_gate_energy_uj) / 2
    er = (sc_a.readout_energy_uj + sc_b.readout_energy_uj) / 2
    e1q_t = (sc_a.single_qubit_gate_time_ns + sc_b.single_qubit_gate_time_ns) / 2
    e2q_t = (sc_a.two_qubit_gate_time_ns + sc_b.two_qubit_gate_time_ns) / 2
    ro_t = (sc_a.readout_time_ns + sc_b.readout_time_ns) / 2
    err1 = (sc_a.single_qubit_error + sc_b.single_qubit_error) / 2
    err2 = (sc_a.two_qubit_error + sc_b.two_qubit_error) / 2
    errr = (sc_a.readout_error + sc_b.readout_error) / 2
    cps = (sc_a.cost_per_shot_usd + sc_b.cost_per_shot_usd) / 2
    qw = (sc_a.queue_wait_s_mean + sc_b.queue_wait_s_mean) / 2
    nq = 20  # mid-range qubit count

    d = BackendProfile(
        name=f"SC-D-{label_suffix}", family="superconducting", n_qubits=nq,
        single_qubit_gate_time_ns=e1q_t, two_qubit_gate_time_ns=e2q_t, readout_time_ns=ro_t,
        idle_power_w=P_base,
        single_qubit_gate_energy_uj=e1, two_qubit_gate_energy_uj=e2, readout_energy_uj=er,
        single_qubit_error=err1, two_qubit_error=err2, readout_error=errr,
        queue_wait_s_mean=qw, cost_per_shot_usd=cps,
    )
    e = dataclasses.replace(
        d,
        name=f"SC-E-{label_suffix}",
        idle_power_w=P_close,
    )
    return d, e


CLOSE_PAIRS = {
    "sep05": make_close_pair(0.05, "close5pct"),     # 5%  separation
    "sep10": make_close_pair(0.10, "close10pct"),    # 10% separation
    "sep20": make_close_pair(0.20, "close20pct"),    # 20% separation
}

# Add existing wide-separation pair for continuity
WIDE_PAIR = (BACKEND_PROFILES["SC-B-lowpower"], BACKEND_PROFILES["TI-C-precise"])  # ~1.83× sep


# ──────────────────────────────────────────────────────────────────────────────
# Jitter helper
# ──────────────────────────────────────────────────────────────────────────────

def jittered_profile(base, rng):
    def j(x):
        return max(0, int(round(x * (1 + rng.normal(0, JITTER_STD_FRAC)))))
    return CircuitProfile(
        name=base.name, n_qubits=base.n_qubits, depth=j(base.depth),
        n_1q_gates=j(base.n_1q_gates), n_2q_gates=j(base.n_2q_gates),
        n_measure=base.n_measure,
    )


# ──────────────────────────────────────────────────────────────────────────────
# Cluster-bootstrap (reuse E2 methodology from the start)
# ──────────────────────────────────────────────────────────────────────────────

def cluster_bootstrap_ci_and_p(family_means, n_boot=N_BOOT, seed=BOOT_SEED):
    rng = np.random.default_rng(seed)
    x = np.asarray(family_means, dtype=float)
    n = len(x)
    obs_mean = x.mean()
    boots = np.array([rng.choice(x, size=n, replace=True).mean() for _ in range(n_boot)])
    ci_lo = np.percentile(boots, 2.5)
    ci_hi = np.percentile(boots, 97.5)
    boot_p = 2 * min((boots >= obs_mean).mean(), (boots <= obs_mean).mean())
    return ci_lo, ci_hi, float(boot_p)


def rank_biserial_matched(diffs):
    diffs = np.asarray(diffs)
    diffs = diffs[diffs != 0]
    n = len(diffs)
    if n == 0:
        return 0.0
    r = stats.rankdata(np.abs(diffs))
    rp = r[diffs > 0].sum()
    rm = r[diffs < 0].sum()
    return (rp - rm) / (n * (n + 1) / 2)


# ──────────────────────────────────────────────────────────────────────────────
# Main noise-sweep for a given backend pair
# ──────────────────────────────────────────────────────────────────────────────

def run_noise_sweep_for_pair(pair_label, backend_d, backend_e):
    """Run the full Predictive-EQOS noise sweep for the two backends in this pair."""
    custom_profiles = {
        backend_d.name: backend_d,
        backend_e.name: backend_e,
    }
    model = EnergyModel(custom_profiles)
    backend_names = [backend_d.name, backend_e.name]

    base_profiles = {name: fn()[0] for name, fn in benchmarks.ALL_BENCHMARKS.items()}
    rng_master = np.random.default_rng(20260711)  # same circuit-jitter seed as original

    print(f"\n  Pair {pair_label}: {backend_d.name} (idle={backend_d.idle_power_w:.0f} W) "
          f"vs {backend_e.name} (idle={backend_e.idle_power_w:.0f} W) "
          f"  sep={100*abs(backend_e.idle_power_w/backend_d.idle_power_w - 1):.1f}%")

    noise_rng = np.random.default_rng(CLOSE_SEED)
    mc_instances = []
    rng_master2 = np.random.default_rng(20260711)  # re-seed to get same jittered instances
    for bname, base_prof in base_profiles.items():
        for tau in FIDELITY_THRESHOLDS:
            for trial in range(N_MC_PER_CONFIG):
                rng = np.random.default_rng(rng_master2.integers(0, 2**31 - 1))
                prof = jittered_profile(base_prof, rng)
                mc_instances.append((bname, tau, prof))

    layer3_rows = []
    for bname, tau, prof in mc_instances:
        r_true = eqos_schedule(model, prof, backend_names, tau)
        if not r_true.feasible:
            continue
        for noise in NOISE_LEVELS:
            for k in range(N_NOISE_TRIALS_PER_CONFIG):
                r_pred = predictive_eqos_schedule(model, prof, backend_names, tau, noise, noise_rng)
                if r_pred.feasible:
                    layer3_rows.append(dict(
                        pair=pair_label, benchmark=bname, tau=tau,
                        noise_frac=noise, trial=k,
                        true_energy_j=r_true.energy_j,
                        predictive_energy_j=r_pred.energy_j,
                        gap_j=r_pred.energy_j - r_true.energy_j,
                        true_backend=r_true.chosen_backend,
                        predictive_backend=r_pred.chosen_backend,
                        same_choice=(r_true.chosen_backend == r_pred.chosen_backend),
                    ))

    df = pd.DataFrame(layer3_rows)
    print(f"    Generated {len(df):,} rows")

    # Analyse per noise level with cluster-aware method
    result_rows = []
    for noise in NOISE_LEVELS:
        sub = df[df["noise_frac"] == noise].copy()
        if sub.empty:
            continue
        # Aggregate to instance level (average over noise trials per mc_id)
        per_inst = sub.groupby(["benchmark", "tau"]).agg(
            true_energy_j=("true_energy_j", "first"),
            pred_energy_j=("predictive_energy_j", "mean"),
            same_choice_rate=("same_choice", "mean"),
        ).reset_index()
        per_inst["gap_pct"] = 100.0 * (per_inst["pred_energy_j"] - per_inst["true_energy_j"]) / per_inst["true_energy_j"]

        # Rank inversion rate
        rank_inv = 1.0 - sub.groupby(["benchmark", "tau"])["same_choice"].mean().mean()

        # Family-level aggregation
        fam_means = per_inst.groupby("benchmark")["gap_pct"].mean()
        fam_vals = fam_means.values
        mean_gap = fam_vals.mean()
        ci_lo, ci_hi, boot_p = cluster_bootstrap_ci_and_p(fam_vals)
        rb = rank_biserial_matched(fam_vals)

        result_rows.append(dict(
            pair=pair_label,
            backend_d=backend_d.name,
            backend_e=backend_e.name,
            idle_sep_pct=round(100 * abs(backend_e.idle_power_w / backend_d.idle_power_w - 1), 1),
            noise_frac=noise,
            n_families=len(fam_vals),
            family_mean_gap_pct=round(mean_gap, 4),
            family_boot_ci95_lo=round(ci_lo, 4),
            family_boot_ci95_hi=round(ci_hi, 4),
            family_boot_p=round(boot_p, 4),
            effect_rank_biserial=round(rb, 4),
            rank_inversion_rate=round(rank_inv, 4),
        ))
        print(f"    noise={noise*100:.0f}%  mean_gap={mean_gap:.4f}%  "
              f"CI=[{ci_lo:.4f}, {ci_hi:.4f}]  rank_inv={rank_inv:.4f}")

    return result_rows


def main():
    print("=" * 70)
    print("EXPERIMENT E3: Close-Energy Backend Robustness")
    print("=" * 70)

    # Also compute for the original wide pair (SC-B vs TI-C)
    all_results = []

    # Original wide-separation pair for comparison baseline
    print("\n[Wide-sep reference pair: SC-B-lowpower vs TI-C-precise (~83% sep)]")
    wide_model_profiles = {
        "SC-B-lowpower": BACKEND_PROFILES["SC-B-lowpower"],
        "TI-C-precise": BACKEND_PROFILES["TI-C-precise"],
    }
    wide_model = EnergyModel(wide_model_profiles)
    # reuse existing Layer-3 data for wide pair (from hardware_only scenario, filtered to SC-B & TI-C)
    import gzip, io as _io
    l3_path = os.path.join(RESULTS_DIR, "layer3_noise_sweep_hardware_only.csv.gz")
    with gzip.open(l3_path, "rb") as f:
        df_orig = pd.read_csv(_io.BytesIO(f.read()))
    # Filter to decisions between SC-B and TI-C only (approximate — use all 3-backend rows)
    # For wide-sep reference, compute stats from the full hardware-only layer3
    for noise in NOISE_LEVELS:
        sub = df_orig[df_orig["noise_frac"] == noise]
        per_inst = sub.groupby(["benchmark", "tau"]).agg(
            true_energy_j=("true_energy_j", "first"),
            pred_energy_j=("predictive_energy_j", "mean"),
        ).reset_index()
        per_inst["gap_pct"] = 100.0 * (per_inst["pred_energy_j"] - per_inst["true_energy_j"]) / per_inst["true_energy_j"]
        fam_means = per_inst.groupby("benchmark")["gap_pct"].mean()
        fam_vals = fam_means.values
        mean_gap = fam_vals.mean()
        ci_lo, ci_hi, boot_p = cluster_bootstrap_ci_and_p(fam_vals)
        rb = rank_biserial_matched(fam_vals)
        all_results.append(dict(
            pair="wide_original",
            backend_d="SC-A/SC-B/TI-C (3-backend hardware-only set)",
            backend_e="—",
            idle_sep_pct=float("nan"),
            noise_frac=noise,
            n_families=len(fam_vals),
            family_mean_gap_pct=round(mean_gap, 4),
            family_boot_ci95_lo=round(ci_lo, 4),
            family_boot_ci95_hi=round(ci_hi, 4),
            family_boot_p=round(boot_p, 4),
            effect_rank_biserial=round(rb, 4),
            rank_inversion_rate=float("nan"),
        ))
    print(f"  Wide-sep reference populated from existing layer3_noise_sweep_hardware_only.csv.gz")

    # New close-energy pairs
    for pair_label, (backend_d, backend_e) in CLOSE_PAIRS.items():
        rows = run_noise_sweep_for_pair(pair_label, backend_d, backend_e)
        all_results.extend(rows)

    # Save
    df_out = pd.DataFrame(all_results)
    out = os.path.join(RESULTS_DIR, "e3_close_energy_robustness.csv")
    df_out.to_csv(out, index=False)
    print(f"\n[E3] Saved: {out}")

    # Print comparison table
    print("\n[E3] Summary table: Family-level mean gap % by noise level and backend separation")
    pivot = df_out.pivot_table(
        index="noise_frac", columns="pair", values="family_mean_gap_pct"
    ).round(4)
    print(pivot.to_string())

    print("\n[E3] Rank inversion rate by noise level and backend separation")
    pivot_ri = df_out[df_out.pair != "wide_original"].pivot_table(
        index="noise_frac", columns="pair", values="rank_inversion_rate"
    ).round(4)
    print(pivot_ri.to_string())

    # Save backend specs
    specs = []
    for pair_label, (d, e) in CLOSE_PAIRS.items():
        for bp in [d, e]:
            specs.append(dict(
                pair=pair_label, backend=bp.name, idle_power_w=bp.idle_power_w,
                e1_uj=bp.single_qubit_gate_energy_uj, e2_uj=bp.two_qubit_gate_energy_uj,
                er_uj=bp.readout_energy_uj, err1=bp.single_qubit_error,
                err2=bp.two_qubit_error, errr=bp.readout_error,
                provenance="SYNTHETIC — not calibrated against independent measurements",
            ))
    pd.DataFrame(specs).to_csv(os.path.join(RESULTS_DIR, "e3_synthetic_backend_specs.csv"), index=False)
    print(f"[E3] Backend specs saved: e3_synthetic_backend_specs.csv")


if __name__ == "__main__":
    main()
