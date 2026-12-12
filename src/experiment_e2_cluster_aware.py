"""
experiment_e2_cluster_aware.py
================================
Resolves R1-5: Cluster-aware statistical reanalysis.

The existing Wilcoxon tests treated 3,176-3,300 jittered instances as
independent observations, but all instances derive from only 11 circuit
families.  Variants within a family are correlated (same base gate-count
profile ±15% jitter), so the effective n is 11, not thousands.

This script:
  1. Loads the existing Layer-3 noise-sweep results (no new simulation).
  2. Aggregates gap values to the FAMILY level (11 clusters) per
     (noise_frac, scenario) cell.
  3. Runs a paired Wilcoxon test at n=11 family-level means.
  4. Runs a cluster bootstrap (10,000 resamples, seed=13) for CI and p-value.
  5. Reports both instance-level (original, for continuity) and
     family-level (corrected) statistics side-by-side.
"""
import os, sys, gzip, io, json
import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, os.path.dirname(__file__))
RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results")

NOISE_LEVELS = [0.05, 0.10, 0.20, 0.35]
N_BOOT = 10_000
BOOT_SEED = 13
ALPHA = 0.05
N_COMPARISONS = 8  # 4 noise x 2 scenarios
ALPHA_CORRECTED = ALPHA / N_COMPARISONS


# 11 circuit families (matches ALL_BENCHMARKS keys)
FAMILIES = [
    "QFT", "Grover", "VQE", "QAOA-wide", "QAOA-deep",
    "BernsteinVazirani", "DeutschJozsa", "GHZ", "RepetitionCode",
    "QFT-16q-large", "GHZ-20q-large",
]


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


def cluster_bootstrap_ci_and_p(family_means, n_boot=N_BOOT, seed=BOOT_SEED):
    """Resample 11 families with replacement; return (ci_lo, ci_hi, boot_p)."""
    rng = np.random.default_rng(seed)
    x = np.asarray(family_means, dtype=float)
    n = len(x)
    obs_mean = x.mean()
    boots = np.array([rng.choice(x, size=n, replace=True).mean() for _ in range(n_boot)])
    ci_lo = np.percentile(boots, 2.5)
    ci_hi = np.percentile(boots, 97.5)
    # two-sided bootstrap p-value: fraction of resamples as or more extreme
    boot_p = 2 * min((boots >= obs_mean).mean(), (boots <= obs_mean).mean())
    return ci_lo, ci_hi, float(boot_p)


def load_layer3(scen_name):
    path = os.path.join(RESULTS_DIR, f"layer3_noise_sweep_{scen_name}.csv.gz")
    with gzip.open(path, "rb") as f:
        return pd.read_csv(io.BytesIO(f.read()))


def run_for_scenario(scen_name):
    df = load_layer3(scen_name)
    print(f"\n{'='*70}")
    print(f"  SCENARIO: {scen_name}  |  total rows: {len(df):,}")
    print(f"{'='*70}")

    out_rows = []

    for noise in sorted(df["noise_frac"].unique()):
        sub = df[df["noise_frac"] == noise].copy()

        # ---- ORIGINAL (instance-level) averaging per mc_id ----
        per_inst = sub.groupby(["mc_id", "benchmark"]).agg(
            true_energy_j=("true_energy_j", "first"),
            pred_energy_j=("predictive_energy_j", "mean"),
        ).reset_index()
        per_inst["gap_j"] = per_inst["pred_energy_j"] - per_inst["true_energy_j"]
        per_inst["gap_pct"] = 100.0 * per_inst["gap_j"] / per_inst["true_energy_j"]

        n_inst = len(per_inst)
        mean_gap_pct_inst = per_inst["gap_pct"].mean()

        # instance-level Wilcoxon
        if np.allclose(per_inst["gap_j"].values, 0):
            w_inst, p_inst = np.nan, 1.0
        else:
            w_inst, p_inst = stats.wilcoxon(
                per_inst["pred_energy_j"].values,
                per_inst["true_energy_j"].values,
                alternative="greater",
            )

        # ---- FAMILY-LEVEL aggregation ----
        family_agg = per_inst.groupby("benchmark")["gap_pct"].mean()
        # ensure all 11 families represented; fill missing with NaN
        family_means_series = family_agg.reindex(FAMILIES)
        available = family_means_series.dropna()
        n_families = len(available)
        family_vals = available.values
        mean_gap_pct_fam = family_vals.mean()

        # family-level Wilcoxon
        if np.allclose(family_vals, 0):
            w_fam, p_fam = np.nan, 1.0
            rb_fam = 0.0
        else:
            try:
                w_fam, p_fam = stats.wilcoxon(family_vals, alternative="greater")
            except Exception:
                w_fam, p_fam = np.nan, 1.0
            rb_fam = rank_biserial_matched(family_vals)

        ci_lo, ci_hi, boot_p = cluster_bootstrap_ci_and_p(family_vals)

        row = dict(
            scenario=scen_name,
            noise_frac=noise,
            # Instance-level (original, for continuity)
            n_instances=n_inst,
            instance_mean_gap_pct=round(mean_gap_pct_inst, 4),
            instance_p_value=float(p_inst),
            instance_sig_bonferroni=(float(p_inst) < ALPHA_CORRECTED),
            # Family-level (corrected)
            n_families=n_families,
            family_mean_gap_pct=round(mean_gap_pct_fam, 4),
            family_wilcoxon_stat=(None if np.isnan(w_fam) else float(w_fam)),
            family_p_value=float(p_fam),
            family_sig_bonferroni=(float(p_fam) < ALPHA_CORRECTED),
            family_effect_rank_biserial=round(rb_fam, 4),
            family_boot_ci95_lo=round(ci_lo, 4),
            family_boot_ci95_hi=round(ci_hi, 4),
            family_boot_p=round(boot_p, 4),
            per_family_means={k: round(float(v), 4) for k, v in family_agg.items()},
        )
        out_rows.append(row)

        # Console summary
        print(f"\n  noise={noise*100:.0f}%")
        print(f"    Instance-level  n={n_inst:,}  mean_gap={mean_gap_pct_inst:.4f}%  p={p_inst:.3e}  sig={p_inst < ALPHA_CORRECTED}")
        print(f"    Family-level    n={n_families}  mean_gap={mean_gap_pct_fam:.4f}%  p={p_fam:.4f}  sig={p_fam < ALPHA_CORRECTED}")
        print(f"      Bootstrap 95% CI: [{ci_lo:.4f}%, {ci_hi:.4f}%]  boot_p={boot_p:.4f}")
        print(f"      Effect (rank-biserial): {rb_fam:.4f}")
        print(f"      Per-family means: {dict(family_agg.round(4))}")

    return out_rows


def main():
    all_rows = []
    for scen in ["hardware_only", "hardware_plus_sim"]:
        rows = run_for_scenario(scen)
        all_rows.extend(rows)

    # Save JSON (contains per_family_means nested)
    out_json = os.path.join(RESULTS_DIR, "e2_cluster_reanalysis.json")
    with open(out_json, "w") as f:
        json.dump(all_rows, f, indent=2)
    print(f"\n[E2] Saved: {out_json}")

    # Save flat CSV (drop nested dict column)
    flat = []
    for r in all_rows:
        r2 = {k: v for k, v in r.items() if k != "per_family_means"}
        flat.append(r2)
    out_csv = os.path.join(RESULTS_DIR, "e2_cluster_reanalysis.csv")
    pd.DataFrame(flat).to_csv(out_csv, index=False)
    print(f"[E2] Saved: {out_csv}")

    # Save per-family transparency table
    pfm_rows = []
    for r in all_rows:
        for fam, mean_gap in r["per_family_means"].items():
            pfm_rows.append(dict(
                scenario=r["scenario"],
                noise_frac=r["noise_frac"],
                family=fam,
                mean_gap_pct=mean_gap,
            ))
    out_pfm = os.path.join(RESULTS_DIR, "e2_per_family_means.csv")
    pd.DataFrame(pfm_rows).to_csv(out_pfm, index=False)
    print(f"[E2] Saved: {out_pfm}")


if __name__ == "__main__":
    main()
