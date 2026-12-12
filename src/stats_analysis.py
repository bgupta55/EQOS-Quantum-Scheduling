"""
stats_analysis.py (REVISED per AUDIT.md Sec.1 and Sec.4 "Statistician" hat)
=============================================================================
Two fundamentally different kinds of claim, kept explicitly separate:

  (1) DETERMINISTIC MAGNITUDE (Layer 2, vs. Fidelity-Greedy/Cost-Greedy/
      Time-Greedy/Weighted-MultiObj/Round-Robin): EQOS's energy savings over
      these are mathematically guaranteed (Proposition 1). We report the
      magnitude (mean %, bootstrap CI on the magnitude) but explicitly do
      NOT run a hypothesis test -- there is no null hypothesis under
      genuine uncertainty to reject.

  (2) STOCHASTIC HYPOTHESIS TEST (Layer 3, Predictive-EQOS noise sweep):
      the genuinely uncertain question -- does a realistic, imperfect
      energy predictor still retain most of EQOS's advantage, and how does
      the retained advantage degrade as prediction noise grows? Paired
      Wilcoxon signed-rank test (same jittered circuit instance under both
      arms), matched-pairs rank-biserial effect size, and Bonferroni
      correction across the 4 noise levels x 2 scenarios = 8 tests
      (alpha_corrected = 0.05 / 8 = 0.00625).
"""
import json, os
import numpy as np
import pandas as pd
from scipy import stats

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results")
N_COMPARISONS = 8  # 4 noise levels x 2 scenarios -> Bonferroni divisor
ALPHA = 0.05
ALPHA_CORRECTED = ALPHA / N_COMPARISONS


def bootstrap_ci_ratio(numer, denom, n_boot=10000, ci=0.95, seed=0):
    """Bootstrap CI for a ratio-of-sums statistic (100*mean(numer)/mean(denom)),
    resampling (numer, denom) pairs jointly so the bootstrap statistic matches
    the point estimate's definition exactly."""
    rng = np.random.default_rng(seed)
    numer = np.asarray(numer, dtype=float)
    denom = np.asarray(denom, dtype=float)
    n = len(numer)
    idx_boot = rng.integers(0, n, size=(n_boot, n))
    boots = 100 * numer[idx_boot].mean(axis=1) / denom[idx_boot].mean(axis=1)
    lo = np.percentile(boots, (1 - ci) / 2 * 100)
    hi = np.percentile(boots, (1 + ci) / 2 * 100)
    return lo, hi


def bootstrap_ci(x, n_boot=10000, ci=0.95, seed=0):
    rng = np.random.default_rng(seed)
    x = np.asarray(x, dtype=float)
    boots = np.array([rng.choice(x, size=len(x), replace=True).mean() for _ in range(n_boot)])
    lo = np.percentile(boots, (1 - ci) / 2 * 100)
    hi = np.percentile(boots, (1 + ci) / 2 * 100)
    return lo, hi


def rank_biserial_matched(diffs):
    diffs = np.asarray(diffs)
    diffs = diffs[diffs != 0]
    n = len(diffs)
    if n == 0:
        return 0.0
    ranks = stats.rankdata(np.abs(diffs))
    r_plus = ranks[diffs > 0].sum()
    r_minus = ranks[diffs < 0].sum()
    return (r_plus - r_minus) / (n * (n + 1) / 2)


def deterministic_magnitude_table(scen_name):
    with open(os.path.join(RESULTS_DIR, f"layer2_monte_carlo_{scen_name}.json")) as f:
        rows = json.load(f)
    df = pd.DataFrame(rows)
    df_feas = df[df.feasible].copy()

    summary = (df_feas.groupby(["benchmark", "policy"])["energy_j"]
               .agg(["mean", "std", "count"]).reset_index())
    ci_lo, ci_hi = [], []
    for _, row in summary.iterrows():
        vals = df_feas[(df_feas.benchmark == row.benchmark) & (df_feas.policy == row.policy)]["energy_j"]
        lo, hi = bootstrap_ci(vals.values, seed=42)
        ci_lo.append(lo); ci_hi.append(hi)
    summary["ci95_lo"] = ci_lo
    summary["ci95_hi"] = ci_hi
    summary.to_csv(os.path.join(RESULTS_DIR, f"table_energy_summary_{scen_name}.csv"), index=False)

    pivot = df_feas.pivot_table(index=["benchmark", "tau", "mc_id"], columns="policy", values="energy_j")
    mag_rows = []
    for baseline in ["Fidelity-Greedy", "Cost-Greedy", "Time-Greedy", "Weighted-MultiObj", "Round-Robin"]:
        if baseline not in pivot.columns:
            continue
        paired = pivot[["EQOS", baseline]].dropna()
        if len(paired) < 5:
            continue
        diffs = paired[baseline].values - paired["EQOS"].values
        identical = np.allclose(diffs, 0)
        pct_savings = 100 * diffs.mean() / paired[baseline].values.mean()
        lo, hi = bootstrap_ci_ratio(diffs, paired[baseline].values, seed=7)
        mag_rows.append(dict(
            comparison=f"EQOS vs {baseline}", n_pairs=len(paired),
            identical_decisions=bool(identical),
            mean_energy_savings_pct=round(pct_savings, 2),
            savings_pct_ci95_lo=round(lo, 2), savings_pct_ci95_hi=round(hi, 2),
            note="GUARANTEED BY CONSTRUCTION (Prop. 1) -- magnitude only, no hypothesis test",
        ))
    mag_df = pd.DataFrame(mag_rows)
    mag_df.to_csv(os.path.join(RESULTS_DIR, f"table_deterministic_magnitude_{scen_name}.csv"), index=False)

    feas_summary = df.groupby("policy")["feasible"].agg(["mean", "count"]).reset_index()
    feas_summary.columns = ["policy", "feasibility_rate", "n"]
    feas_summary.to_csv(os.path.join(RESULTS_DIR, f"table_feasibility_{scen_name}.csv"), index=False)

    return summary, mag_df, feas_summary


def noise_sweep_hypothesis_tests(scen_name):
    """The paper's PRIMARY statistical result: paired Wilcoxon test, true EQOS vs
    Predictive-EQOS realized energy, per noise level, Bonferroni-corrected."""
    df = pd.read_csv(os.path.join(RESULTS_DIR, f"layer3_noise_sweep_{scen_name}.csv.gz"), compression="gzip")

    out_rows = []
    for noise in sorted(df["noise_frac"].unique()):
        sub = df[df["noise_frac"] == noise]
        # average over the N_NOISE_TRIALS_PER_CONFIG re-draws per mc_id first, so each
        # mc_id contributes one paired observation (avoids pseudo-replication across
        # noise re-draws of the SAME circuit instance inflating n)
        per_instance = sub.groupby("mc_id").agg(
            true_energy_j=("true_energy_j", "first"),
            predictive_energy_j=("predictive_energy_j", "mean"),
        ).reset_index()
        diffs = per_instance["predictive_energy_j"].values - per_instance["true_energy_j"].values
        n = len(diffs)
        if n < 5:
            continue
        if np.allclose(diffs, 0):
            w_stat, p_val, effect = np.nan, 1.0, 0.0
        else:
            w_stat, p_val = stats.wilcoxon(per_instance["predictive_energy_j"].values,
                                            per_instance["true_energy_j"].values, alternative="greater")
            effect = rank_biserial_matched(diffs)
        pct_gap = 100 * diffs.mean() / per_instance["true_energy_j"].values.mean()
        lo, hi = bootstrap_ci_ratio(diffs, per_instance["true_energy_j"].values, seed=13)
        significant_corrected = p_val < ALPHA_CORRECTED
        out_rows.append(dict(
            scenario=scen_name, noise_frac=noise, n_instances=n,
            mean_energy_gap_pct=round(pct_gap, 3),
            gap_pct_ci95_lo=round(lo, 3), gap_pct_ci95_hi=round(hi, 3),
            wilcoxon_stat=(None if np.isnan(w_stat) else float(w_stat)),
            p_value=float(p_val),
            p_value_bonferroni_threshold=ALPHA_CORRECTED,
            significant_after_correction=bool(significant_corrected),
            effect_size_rank_biserial=round(float(effect), 4),
        ))
    out_df = pd.DataFrame(out_rows)
    out_df.to_csv(os.path.join(RESULTS_DIR, f"table_noise_sweep_{scen_name}.csv"), index=False)
    return out_df


def main():
    for scen in ["hardware_only", "hardware_plus_sim"]:
        print("\n" + "#" * 70 + f"\n# SCENARIO: {scen}\n" + "#" * 70)

        summary, mag_df, feas_df = deterministic_magnitude_table(scen)
        print("\n=== (1) Deterministic-magnitude savings vs. energy-blind baselines ===")
        print("(guaranteed by construction -- NO hypothesis test; magnitude only)")
        print(mag_df.to_string(index=False))

        noise_df = noise_sweep_hypothesis_tests(scen)
        print("\n=== (2) PRIMARY RESULT: Predictive-EQOS noise sweep (paired Wilcoxon, Bonferroni-corrected) ===")
        print(noise_df.to_string(index=False))

        print("\n=== Feasibility rate by policy ===")
        print(feas_df.to_string(index=False))


if __name__ == "__main__":
    main()
