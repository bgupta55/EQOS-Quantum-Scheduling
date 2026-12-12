"""EXP-02: regret-based robustness (Part A) and closed-form close-backend flip probability (Part B).
Part A seed 20260711 (numpy Generator), K=30 independent noise draws per candidate per instance.
Part B Monte-Carlo seed 20260902, N=5000 per cell.
"""
import json, math
import numpy as np
from scipy import integrate, stats
from scipy.stats import wilcoxon, norm
from common import *

inst = ref.make_instances()
SIGMAS = [0.05, 0.10, 0.20, 0.35]
K = 30

def partA(backends, scen):
    rng = np.random.default_rng(20260711)
    per_inst = []   # (family, E_opt, mean-over-K regret, flip-rate-over-K, sum_E_choice over K)
    out = {}
    cand_cache = []
    for fi, f, vi, tau, c in inst:
        cands = ref.feasible_set_precision(c, backends, tau)
        if not cands: continue
        E = np.array([ref.attributed_energy(c, backends[n], s) for n, s in cands])
        cand_cache.append((f, E))
    for sg in SIGMAS:
        fam = {f: dict(dE=0.0, Eopt=0.0, regs=[], flips=0, n=0) for f in FAMILIES}
        all_regs = []; kflips = 0; ktot = 0
        for f, E in cand_cache:
            eps = rng.normal(0, sg, size=(K, len(E)))
            Eh = E[None, :] * np.maximum(0.05, 1 + eps)
            a = Eh.argmin(axis=1)
            reg = (E[a] - E.min()) / E.min()
            fl = (np.abs(E[a] - E.min()) > 1e-9 * E.min())
            d = fam[f]; d["dE"] += (E[a] - E.min()).sum(); d["Eopt"] += E.min() * K
            d["regs"].extend(reg.tolist()); d["flips"] += int(fl.sum()); d["n"] += K
            all_regs.extend(reg.tolist()); kflips += int(fl.sum()); ktot += K
        g = {f: 100 * fam[f]["dE"] / fam[f]["Eopt"] for f in FAMILIES if fam[f]["n"]}
        gv = np.array(list(g.values()))
        regs = np.array(all_regs)
        res = dict(
            sigma_pct=int(sg * 100), n_instances=len(cand_cache), K=K, n_draws=ktot,
            family_gap_pct=g, pooled_mean_gap_pct=float(gv.mean()),
            cluster_boot_CI_seed13=list(cluster_bootstrap_ci(gv, seed=13)),
            family_min=float(gv.min()), family_median=float(np.median(gv)), family_max=float(gv.max()),
            flip_k=kflips, flip_n=ktot, flip_rate_pct=100 * kflips / ktot,
            flip_CP95_pct=[100 * x for x in clopper_pearson(kflips, ktot)],
            regret_p95_pct=float(100 * np.percentile(regs, 95)), regret_max_pct=float(100 * regs.max()),
            regret_min=float(regs.min()), n_eff=int((gv > 1e-12).sum()),
            upper95_lt_1pct=bool(cluster_bootstrap_ci(gv, seed=13)[1] < 1.0),
            upper95_lt_5pct=bool(cluster_bootstrap_ci(gv, seed=13)[1] < 5.0),
        )
        nz = gv[gv > 1e-12]
        if len(nz) >= 1:
            # exact one-sided Wilcoxon vs 0 on the family gaps (zeros dropped as zero_method='wilcox'); p_min = 2^-n_eff
            try:
                res["wilcoxon_exact_greater_p"] = float(wilcoxon(gv, alternative="greater", method="exact", zero_method="wilcox").pvalue)
            except Exception as e:
                res["wilcoxon_exact_greater_p"] = f"ERR {e}"
            res["wilcoxon_p_min_attainable"] = 2.0 ** (-len(nz))
        else:
            res["wilcoxon_exact_greater_p"] = "not applicable (all gaps are exactly 0)"
            res["all_gaps_zero"] = bool(np.all(gv == 0))
        out[f"sigma{int(sg*100)}"] = res
    return out

A = {"hw_only": partA(HW, "hw"), "hw_plus_sim": partA(HWSIM, "hwsim")}

# ---- Part B ----------------------------------------------------------------
def flip_prob(delta, sigma, floor=0.05):
    g = lambda e2: stats.norm.pdf(e2, 0, sigma) * stats.norm.sf(((1 + delta) * max(floor, 1 + e2) - 1) / sigma)
    return integrate.quad(g, -8 * sigma, 8 * sigma, points=[0.0], limit=400)[0]

def normal_approx(delta, sigma):
    return 1 - norm.cdf(delta / (sigma * math.sqrt(1 + (1 + delta) ** 2)))

def flip_prob_v2(delta, sigma, floor=0.05):
    """exact, with both floors: P[max(f,1+e1)*E1 > max(f,1+e2)*E2]; E2=E1(1+delta)."""
    def inner(e2):
        thr = (1 + delta) * max(floor, 1 + e2)          # need max(f,1+e1) > thr
        return norm.pdf(e2, 0, sigma) * (norm.sf((thr - 1) / sigma) if thr > floor else 1.0)
    return integrate.quad(inner, -8 * sigma, 8 * sigma, points=[0.0], limit=400)[0]

DELTAS = [0.05, 0.10, 0.20]
B = {"grid": []}
for dl in DELTAS:
    for sg in SIGMAS:
        cf = flip_prob(dl, sg); na = normal_approx(dl, sg)
        # (i) definition in the dev guide: E2 = E1(1+dl), multiplicative noise N(0,s^2) on each, floor 0.05
        rng = np.random.default_rng(20260902 + int(dl * 1000) * 100 + int(sg * 100))
        N = 5000
        e1 = rng.normal(0, sg, N); e2 = rng.normal(0, sg, N)
        mc_mult = np.mean(np.maximum(0.05, 1 + e1) * 1.0 > np.maximum(0.05, 1 + e2) * (1 + dl))
        # (ii) legacy script of pending_v5 (run_a13): additive N(0,s)*E noise, UNCLIPPED, E1=1000
        rg = random.Random(ref.NOISE_SEED + 13 + int(dl * 100) * 1000 + int(sg * 100))
        inv = 0
        for _ in range(N):
            E1 = 1000.0; E2 = E1 * (1 + dl)
            if (E1 + rg.gauss(0, sg) * E1) > (E2 + rg.gauss(0, sg) * E2): inv += 1
        mc_legacy = inv / N
        # (iii) 1-sided Delta defined relative to E2: E1 = E2/(1+dl) is the same condition, so identical.
        k = int(round(mc_mult * N)); lo, hi = clopper_pearson(k, N)
        B["grid"].append(dict(delta_pct=int(dl * 100), sigma_pct=int(sg * 100),
                              closed_form_quad=cf, normal_approx_no_floor=na,
                              MC_N5000_mult_floor=float(mc_mult), MC_CP95=[lo, hi],
                              MC_legacy_script_style=float(mc_legacy),
                              exp_regret_pct=100 * dl * cf, max_regret_pct=100 * dl,
                              mc_minus_cf_pp=100 * (mc_mult - cf)))
# also reproduce the legacy table over the same delta set + the 40/100 deltas the script used
B["legacy_script_table_a13"] = open(WS / "MAJOR_REVISION_JGC/pending_v5/results_v5/a13_close_pairs.csv").read()
# manuscript table 13 numbers quoted in the dev guide
B["manuscript_quoted"] = {"d5_s5": 26.1, "d5_s35": 46.3, "d20_s5": 0.0}
# systematic residual: mean (MC - closed form)
res = np.array([r["mc_minus_cf_pp"] for r in B["grid"]])
B["mean_mc_minus_cf_pp"] = float(res.mean()); B["max_abs_mc_minus_cf_pp"] = float(np.abs(res).max())
B["mc_standard_error_pp_at_p05"] = float(100 * math.sqrt(0.25 / 5000))
# analytic sanity for the legacy (additive, unclipped) definition: P = 1 - Phi(d/(s*sqrt(1+(1+d)^2)))  (identical without floor)
B["flip_prob_v2_check_max_abs_diff"] = float(max(abs(flip_prob(d, s) - flip_prob_v2(d, s)) for d in DELTAS for s in SIGMAS))
save_json("exp02_partA.json", A); save_json("exp02_partB.json", B)

for sc in A:
    print("=====", sc)
    for k, d in A[sc].items():
        print(k, {x: (round(v, 4) if isinstance(v, float) else v) for x, v in d.items() if x not in ("family_gap_pct",)})
for r in B["grid"]: print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})
print("residuals", B["mean_mc_minus_cf_pp"], B["max_abs_mc_minus_cf_pp"], B["mc_standard_error_pp_at_p05"], B["flip_prob_v2_check_max_abs_diff"])
