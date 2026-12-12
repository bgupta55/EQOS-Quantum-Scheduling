"""
make_figures.py (REVISED)
==========================
Produces vector PDF figures directly from saved result files. Figure 5 (the
noise-sweep robustness curve) is now the paper's primary result figure,
replacing the old (circular) significance bar chart.
"""
import json, os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams.update({
    "font.size": 10, "pdf.fonttype": 42, "ps.fonttype": 42,
    "axes.spines.top": False, "axes.spines.right": False,
})
CB = {
    "EQOS": "#0072B2", "Predictive-EQOS": "#56B4E9", "Fidelity-Greedy": "#E69F00",
    "Cost-Greedy": "#009E73", "Time-Greedy": "#CC79A7", "Weighted-MultiObj": "#F0E442",
    "Round-Robin": "#D55E00", "sim": "#56B4E9", "hw": "#0072B2",
}

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results")
FIG_DIR = os.path.join(os.path.dirname(__file__), "..", "figures")
os.makedirs(FIG_DIR, exist_ok=True)


def load(name):
    with open(os.path.join(RESULTS_DIR, name)) as f:
        return json.load(f)


def fig_architecture():
    fig, ax = plt.subplots(figsize=(7.4, 3.8))
    ax.axis("off")
    boxes = [
        ("Incoming\nJob Queue", 0.02, 0.4, 0.13, 0.22, "#EEEEEE"),
        ("Circuit\nProfiler\n(transpile)", 0.20, 0.4, 0.14, 0.22, "#D9E8F5"),
        ("Energy\nModel\n(predicted\nor oracle)", 0.39, 0.62, 0.15, 0.26, CB["sim"]),
        ("Fidelity\nModel", 0.39, 0.14, 0.15, 0.22, "#F5D9D9"),
        ("EQOS /\nPredictive-EQOS\nSelector", 0.60, 0.4, 0.17, 0.24, CB["EQOS"]),
        ("SC-A-fast", 0.83, 0.76, 0.15, 0.13, "#F0F0F0"),
        ("SC-B-lowpower", 0.83, 0.56, 0.15, 0.13, "#F0F0F0"),
        ("TI-C-precise", 0.83, 0.36, 0.15, 0.13, "#F0F0F0"),
        ("SIM-fallback", 0.83, 0.16, 0.15, 0.13, "#F0F0F0"),
    ]
    for label, x, y, w, h, color in boxes:
        ax.add_patch(plt.Rectangle((x, y), w, h, facecolor=color, edgecolor="black", lw=1.1, zorder=2))
        ax.text(x + w / 2, y + h / 2, label, ha="center", va="center", fontsize=7.8, zorder=3)

    def arrow(x1, y1, x2, y2):
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                     arrowprops=dict(arrowstyle="->", lw=1.1, color="black"))
    arrow(0.15, 0.51, 0.20, 0.51)
    arrow(0.34, 0.55, 0.39, 0.72)
    arrow(0.34, 0.47, 0.39, 0.25)
    arrow(0.54, 0.72, 0.60, 0.55)
    arrow(0.54, 0.25, 0.60, 0.45)
    arrow(0.77, 0.55, 0.83, 0.80)
    arrow(0.77, 0.52, 0.83, 0.61)
    arrow(0.77, 0.48, 0.83, 0.41)
    arrow(0.77, 0.45, 0.83, 0.20)
    ax.set_xlim(0, 1); ax.set_ylim(0, 1)
    ax.set_title("EQOS / Predictive-EQOS mechanism across 4 backend archetypes", fontsize=9.5)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "fig1_architecture.pdf"))
    fig.savefig(os.path.join(FIG_DIR, "fig1_architecture.png"), dpi=200)
    plt.close(fig)


def fig_worked_example():
    rows = load("layer1_circuit_grounded_hardware_only.json")
    df = pd.DataFrame(rows)
    all_cands = df[(df.benchmark == "QFT") & (df.tau == 0.5)]
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    policies = all_cands["policy"].tolist()
    energies = [e if e is not None else 0 for e in all_cands["energy_j"].tolist()]
    colors = [CB.get(p, "gray") for p in policies]
    bars = ax.bar(policies, energies, color=colors, edgecolor="black", linewidth=0.8)
    for b, e in zip(bars, energies):
        ax.text(b.get_x() + b.get_width() / 2, e, f"{e:.1f} J", ha="center", va="bottom", fontsize=7.5)
    ax.set_ylabel("Energy (J), illustrative model units")
    ax.set_title("Worked example: QFT-5q, hardware-only backends, tau=0.5", fontsize=9)
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right", fontsize=7.5)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "fig2_worked_example.pdf"))
    fig.savefig(os.path.join(FIG_DIR, "fig2_worked_example.png"), dpi=200)
    plt.close(fig)


def fig_main_results(scen_name, fig_num):
    df = pd.read_csv(os.path.join(RESULTS_DIR, f"table_energy_summary_{scen_name}.csv"))
    benchmarks = sorted(df["benchmark"].unique())
    policies = ["EQOS", "Predictive-EQOS", "Fidelity-Greedy", "Cost-Greedy", "Time-Greedy", "Weighted-MultiObj", "Round-Robin"]
    n = len(benchmarks)
    fig, axes = plt.subplots(1, n, figsize=(2.0 * n, 3.2), sharey=False)
    for ax, bm in zip(axes, benchmarks):
        sub = df[df.benchmark == bm].set_index("policy").reindex(policies)
        x = np.arange(len(policies))
        yerr = np.vstack([sub["mean"] - sub["ci95_lo"], sub["ci95_hi"] - sub["mean"]])
        yerr = np.nan_to_num(yerr)
        ax.bar(x, sub["mean"].fillna(0), yerr=yerr, capsize=2,
               color=[CB[p] for p in policies], edgecolor="black", linewidth=0.6)
        ax.set_xticks(x); ax.set_xticklabels(policies, rotation=60, ha="right", fontsize=6)
        ax.set_title(bm, fontsize=8)
        if ax is axes[0]:
            ax.set_ylabel("Mean energy (J) +/- 95% CI")
    fig.suptitle(f"Main results across 9 benchmarks -- scenario: {scen_name}", fontsize=10)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, f"fig{fig_num}_main_results_{scen_name}.pdf"))
    fig.savefig(os.path.join(FIG_DIR, f"fig{fig_num}_main_results_{scen_name}.png"), dpi=200)
    plt.close(fig)


def fig_noise_sweep():
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    for scen, color, marker in [("hardware_only", CB["EQOS"], "o"), ("hardware_plus_sim", CB["sim"], "s")]:
        df = pd.read_csv(os.path.join(RESULTS_DIR, f"table_noise_sweep_{scen}.csv"))
        df = df.sort_values("noise_frac")
        yerr = np.vstack([df["mean_energy_gap_pct"] - df["gap_pct_ci95_lo"],
                           df["gap_pct_ci95_hi"] - df["mean_energy_gap_pct"]])
        ax.errorbar(df["noise_frac"] * 100, df["mean_energy_gap_pct"], yerr=np.abs(yerr),
                     marker=marker, color=color, capsize=3, linewidth=1.6, label=scen)
        for _, row in df.iterrows():
            if row["significant_after_correction"]:
                ax.annotate("*", (row["noise_frac"] * 100, row["mean_energy_gap_pct"]),
                             textcoords="offset points", xytext=(0, 8), ha="center", fontsize=12, color=color)
    ax.set_xlabel("Prediction-error level (%, std. dev. of relative energy-estimate noise)")
    ax.set_ylabel("Mean realized-energy gap vs. true EQOS (%)")
    ax.set_title("Robustness of EQOS's energy advantage to realistic prediction error\n(* = significant after Bonferroni correction, alpha=0.00625)", fontsize=9)
    ax.legend(fontsize=8)
    ax.axhline(0, color="gray", linewidth=0.8, linestyle="--")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "fig5_noise_sweep_PRIMARY.pdf"))
    fig.savefig(os.path.join(FIG_DIR, "fig5_noise_sweep_PRIMARY.png"), dpi=200)
    plt.close(fig)


def fig_feasibility_sensitivity():
    rows = load("layer2_monte_carlo_hardware_only.json")
    df = pd.DataFrame(rows)
    fig, ax = plt.subplots(figsize=(6.2, 3.6))
    for policy in ["EQOS", "Fidelity-Greedy", "Weighted-MultiObj", "Round-Robin"]:
        sub = df[df.policy == policy]
        rates = sub.groupby("tau")["feasible"].mean()
        ax.plot(rates.index, rates.values, marker="o", label=policy,
                color=CB.get(policy, "gray"), linewidth=1.6)
    ax.set_xlabel("Fidelity threshold tau")
    ax.set_ylabel("Feasibility rate")
    ax.set_title("Sensitivity: feasibility rate vs. fidelity threshold\n(hardware-only scenario, 9 benchmarks pooled)", fontsize=9)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "fig6_sensitivity_tau.pdf"))
    fig.savefig(os.path.join(FIG_DIR, "fig6_sensitivity_tau.png"), dpi=200)
    plt.close(fig)


def fig_scalability():
    rows = load("layer2_monte_carlo_hardware_only.json")
    df = pd.DataFrame(rows)
    eqos = df[(df.policy == "EQOS") & df.feasible]
    order = ["BernsteinVazirani", "DeutschJozsa", "GHZ", "RepetitionCode", "VQE", "QAOA-deep", "QAOA-wide", "QFT", "Grover"]
    order = [o for o in order if o in eqos["benchmark"].unique()]
    means = eqos.groupby("benchmark")["energy_j"].mean().reindex(order)
    times = eqos.groupby("benchmark")["wall_time_s"].mean().reindex(order)
    fig, ax1 = plt.subplots(figsize=(8.2, 3.8))
    x = np.arange(len(order))
    ax1.bar(x - 0.18, means.values, width=0.36, label="Energy (J)", color=CB["EQOS"], edgecolor="black")
    ax1.set_ylabel("Mean EQOS energy (J)", color=CB["EQOS"])
    ax1.set_yscale("log")
    ax2 = ax1.twinx()
    ax2.bar(x + 0.18, times.values, width=0.36, label="Wall time (s)", color=CB["Fidelity-Greedy"], edgecolor="black")
    ax2.set_ylabel("Mean EQOS wall time (s)", color=CB["Fidelity-Greedy"])
    ax2.set_yscale("log")
    ax1.set_xticks(x); ax1.set_xticklabels(order, rotation=35, ha="right", fontsize=7.5)
    ax1.set_title("Scalability across all 9 benchmark circuits (hardware-only, EQOS, log scale)", fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "fig7_scalability.pdf"))
    fig.savefig(os.path.join(FIG_DIR, "fig7_scalability.png"), dpi=200)
    plt.close(fig)


def fig_heatmap_backend_choice():
    rows = load("layer2_monte_carlo_hardware_only.json")
    df = pd.DataFrame(rows)
    eqos = df[(df.policy == "EQOS") & df.feasible]
    order = ["BernsteinVazirani", "DeutschJozsa", "GHZ", "RepetitionCode", "VQE", "QAOA-deep", "QAOA-wide", "QFT", "Grover"]
    order = [o for o in order if o in eqos["benchmark"].unique()]
    taus = sorted(eqos["tau"].unique())
    backends = ["SC-A-fast", "SC-B-lowpower", "TI-C-precise"]
    mat = np.zeros((len(order), len(taus)))
    for i, bm in enumerate(order):
        for j, tau in enumerate(taus):
            sub = eqos[(eqos.benchmark == bm) & (eqos.tau == tau)]
            if len(sub):
                counts = sub["chosen_backend"].value_counts(normalize=True)
                mat[i, j] = backends.index(counts.idxmax()) if counts.idxmax() in backends else -1
    fig, ax = plt.subplots(figsize=(5.6, 4.6))
    im = ax.imshow(mat, cmap="viridis", vmin=0, vmax=len(backends) - 1, aspect="auto")
    ax.set_xticks(range(len(taus))); ax.set_xticklabels(taus)
    ax.set_yticks(range(len(order))); ax.set_yticklabels(order, fontsize=7.5)
    ax.set_xlabel("Fidelity threshold tau")
    ax.set_title("Modal EQOS backend choice per benchmark x tau\n(hardware-only scenario)", fontsize=9)
    cbar = fig.colorbar(im, ax=ax, ticks=range(len(backends)))
    cbar.ax.set_yticklabels(backends, fontsize=7)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "fig8_backend_choice_heatmap.pdf"))
    fig.savefig(os.path.join(FIG_DIR, "fig8_backend_choice_heatmap.png"), dpi=200)
    plt.close(fig)


def fig_green_boundary():
    hw = pd.read_csv(os.path.join(RESULTS_DIR, "table_energy_summary_hardware_only.csv"))
    hs = pd.read_csv(os.path.join(RESULTS_DIR, "table_energy_summary_hardware_plus_sim.csv"))
    hw_e = hw[hw.policy == "EQOS"].set_index("benchmark")["mean"]
    hs_e = hs[hs.policy == "EQOS"].set_index("benchmark")["mean"]
    order = sorted(set(hw_e.index) & set(hs_e.index))
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    x = np.arange(len(order))
    ax.bar(x - 0.18, hw_e.reindex(order), width=0.36, label="Hardware-only", color=CB["hw"], edgecolor="black")
    ax.bar(x + 0.18, hs_e.reindex(order), width=0.36, label="Hardware+Simulator", color=CB["sim"], edgecolor="black")
    ax.set_yscale("log")
    ax.set_ylabel("Mean EQOS energy (J), log scale")
    ax.set_xticks(x); ax.set_xticklabels(order, rotation=35, ha="right", fontsize=7.5)
    ax.set_title("Green-advantage boundary across all 9 benchmarks:\nadding a classical-simulator option collapses energy for small circuits", fontsize=9)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "fig9_green_boundary.pdf"))
    fig.savefig(os.path.join(FIG_DIR, "fig9_green_boundary.png"), dpi=200)
    plt.close(fig)


def fig_model_validation():
    """NEW: energy model validated against 3 independent public sources for idle
    power, plus 1 independent source for active power -- addresses the request
    to validate beyond a single anchor."""
    with open(os.path.join(RESULTS_DIR, "energy_model_validation.json")) as f:
        v = json.load(f)
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 3.8))

    ax = axes[0]
    labels = [s["source"].split(" (")[0] for s in v["idle_power_sources"]]
    los = [s["low_kw"] for s in v["idle_power_sources"]]
    his = [s["high_kw"] for s in v["idle_power_sources"]]
    y = np.arange(len(labels))
    for i, (lo, hi) in enumerate(zip(los, his)):
        ax.plot([lo, hi], [i, i], color="#666666", linewidth=4, solid_capstyle="round")
    ax.axvline(v["idle_power_model_kw"], color=CB["EQOS"], linewidth=2, linestyle="--", label="Model (SC-A-fast)")
    ax.set_yticks(y); ax.set_yticklabels(labels, fontsize=7.5)
    ax.set_xlabel("Idle / cooling power (kW)")
    ax.set_title("Idle-power anchor vs. 3 independent sources", fontsize=9)
    ax.legend(fontsize=7.5, loc="lower right")

    ax2 = axes[1]
    s = v["active_power_sources"][0]
    ax2.axvspan(s["low_kw"], s["high_kw"], color="#DDDDDD", label=f"{s['source'].split(' (')[0]} range")
    per_bm = v["per_benchmark_active_power"]
    names = [r["benchmark"] for r in per_bm]
    vals_kw = [r["implied_active_power_w"] / 1000 for r in per_bm]
    ax2.scatter(vals_kw, range(len(names)), color=CB["EQOS"], zorder=3)
    ax2.set_yticks(range(len(names))); ax2.set_yticklabels(names, fontsize=6.5)
    ax2.axvline(v["mean_implied_active_power_kw"], color=CB["EQOS"], linewidth=1.5, linestyle="--",
                label=f"mean = {v['mean_implied_active_power_kw']:.2f} kW")
    ax2.set_xlabel("Implied active-power delta (kW)")
    ax2.set_title("Model's active power vs. 1 independent source", fontsize=9)
    ax2.legend(fontsize=7.5, loc="lower right")

    fig.suptitle("Energy model validated against 4 independent public data points (not just 1 anchor)", fontsize=9.5)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "fig10_model_validation.pdf"))
    fig.savefig(os.path.join(FIG_DIR, "fig10_model_validation.png"), dpi=200)
    plt.close(fig)


def fig_large_benchmark_scalability():
    """NEW: EQOS behavior on 2 larger benchmarks (16- and 20-qubit) vs. the
    9 smaller ones, hardware-only scenario."""
    rows = load("layer2_monte_carlo_hardware_only.json")
    df = pd.DataFrame(rows)
    eqos = df[(df.policy == "EQOS") & df.feasible]
    small = [b for b in eqos["benchmark"].unique() if "large" not in b]
    large = [b for b in eqos["benchmark"].unique() if "large" in b]
    order = small + large
    means = eqos.groupby("benchmark")["energy_j"].mean().reindex(order)
    colors = [CB["EQOS"]] * len(small) + ["#CC0000"] * len(large)
    fig, ax = plt.subplots(figsize=(8.6, 3.8))
    x = np.arange(len(order))
    ax.bar(x, means.values, color=colors, edgecolor="black")
    ax.set_yscale("log")
    ax.set_xticks(x); ax.set_xticklabels(order, rotation=40, ha="right", fontsize=7.5)
    ax.set_ylabel("Mean EQOS energy (J), log scale")
    ax.set_title("EQOS energy across circuit sizes, including two larger (16q, 20q) benchmarks\n(red bars = larger benchmarks; hardware-only scenario)", fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "fig11_large_benchmark_scalability.pdf"))
    fig.savefig(os.path.join(FIG_DIR, "fig11_large_benchmark_scalability.png"), dpi=200)
    plt.close(fig)


if __name__ == "__main__":
    fig_architecture()
    fig_worked_example()
    fig_main_results("hardware_only", 3)
    fig_main_results("hardware_plus_sim", 4)
    fig_noise_sweep()
    fig_feasibility_sensitivity()
    fig_scalability()
    fig_heatmap_backend_choice()
    fig_green_boundary()
    fig_model_validation()
    fig_large_benchmark_scalability()
    print("All figures written to", FIG_DIR)
