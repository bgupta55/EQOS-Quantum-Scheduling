"""EXP-01: end-to-end Predictive-EQOS with leave-one-family-out (LOFO) predictors.
Frozen model = src/run_all_experiments.py (parameters of config/backends.json, S={256,512,1024}).
Seeds: predictor-noise 777, bootstrap 13 and 42.
Note: the frozen Circuit object has NO depth/n_q-to-depth field, so features are g1,g2,m,s (depth is not available).
"""
import json, math, collections, warnings
import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import GradientBoostingRegressor
from common import *
warnings.filterwarnings("ignore")

SEED = 777
inst = ref.make_instances()
fam_idx = {f: i for i, f in enumerate(FAMILIES)}
S = ref.SHOTS_S

def feats(g1, g2, m, s, interactions):
    base = [g1, g2, m, s]
    if interactions:
        base += [s * g1, s * g2, s * m]
    return base

def run(backends, label):
    bnames = list(backends)
    # training table: (family, variant) x backend x shots  (tau-independent)
    variants = {}
    for fi, f, vi, tau, c in inst:
        variants[(f, vi)] = c
    rows = collections.defaultdict(list)   # backend -> list of (family, X_raw(g1,g2,m,s), E)
    for (f, vi), c in variants.items():
        for b in bnames:
            for s in S:
                rows[b].append((f, (c.g1, c.g2, c.m, s), ref.attributed_energy(c, backends[b], s)))
    rng = np.random.default_rng(SEED)

    predictors = ["P-lin", "P-int", "P-gbr", "P-lin-noisy", "P-gbr-noisy"]
    results = []        # per instance x predictor
    raw_err = collections.defaultdict(list)   # (predictor, family) -> list of (E_hat-E)/E over feasible candidates

    for held in FAMILIES:
        models = {}
        for b in bnames:
            tr = [r for r in rows[b] if r[0] != held]
            E = np.array([r[2] for r in tr])
            Xl = np.array([feats(*r[1], False) for r in tr], float)
            Xi = np.array([feats(*r[1], True) for r in tr], float)
            eta = rng.normal(0, 0.05, len(E))
            En = E * (1 + eta)
            models[(b, "P-lin")] = ("lin", LinearRegression().fit(Xl, E))
            models[(b, "P-int")] = ("lin", LinearRegression().fit(Xi, E))
            models[(b, "P-gbr")] = ("log", GradientBoostingRegressor(random_state=0, n_estimators=200, max_depth=3).fit(Xi, np.log(E)))
            models[(b, "P-lin-noisy")] = ("lin", LinearRegression().fit(Xl, En))
            models[(b, "P-gbr-noisy")] = ("log", GradientBoostingRegressor(random_state=0, n_estimators=200, max_depth=3).fit(Xi, np.log(En)))
        def pred(p, b, raw):
            kind, mdl = models[(b, p)]
            interactions = p in ("P-int", "P-gbr", "P-gbr-noisy")
            x = np.array([feats(*raw, interactions)], float)
            y = mdl.predict(x)[0]
            return math.exp(y) if kind == "log" else y
        for fi, f, vi, tau, c in inst:
            if f != held: continue
            cands = ref.feasible_set_precision(c, backends, tau)
            if not cands: continue
            Et = np.array([ref.attributed_energy(c, backends[n], s) for n, s in cands])
            a_star = int(np.argmin(Et))
            for p in predictors:
                Eh = np.array([pred(p, n, (c.g1, c.g2, c.m, s)) for n, s in cands])
                # a negative predicted energy is legal for a linear model; no clipping (reported)
                a_hat = int(np.argmin(Eh))
                regret = (Et[a_hat] - Et[a_star]) / Et[a_star]
                flip = int(abs(Et[a_hat] - Et[a_star]) > 1e-9 * Et[a_star])
                results.append(dict(family=f, variant=vi, tau=tau, predictor=p, regret=regret, flip=flip,
                                    E_opt=Et[a_star], E_choice=Et[a_hat], n_cand=len(cands),
                                    neg_pred=int((Eh <= 0).any())))
                raw_err[(p, f)].extend(((Eh - Et) / Et).tolist())
    return predictors, results, raw_err

def summarize(predictors, results, raw_err, label):
    out = {}
    for p in predictors:
        R = [r for r in results if r["predictor"] == p]
        regs = np.array([r["regret"] for r in R]); flips = np.array([r["flip"] for r in R])
        g = {}
        for f in FAMILIES:
            Rf = [r for r in R if r["family"] == f]
            if Rf:
                g[f] = 100 * sum(r["E_choice"] - r["E_opt"] for r in Rf) / sum(r["E_opt"] for r in Rf)
        gv = np.array(list(g.values()))
        # per-instance regret means by family (the dev-guide's pooled-regret cluster estimate)
        mean_reg_f = np.array([100 * np.mean([r["regret"] for r in R if r["family"] == f]) for f in g])
        k = int(flips.sum()); n = len(flips)
        raw_all = np.concatenate([raw_err[(p, f)] for f in FAMILIES if (p, f) in raw_err]) * 100
        per_fam_raw = {f: float(np.mean(raw_err[(p, f)]) * 100) for f in FAMILIES if (p, f) in raw_err}
        out[p] = dict(
            n_instances=n, min_regret=float(regs.min()), mean_regret_pct=float(100 * regs.mean()),
            median_regret_pct=float(100 * np.median(regs)), p95_regret_pct=float(100 * np.percentile(regs, 95)),
            max_regret_pct=float(100 * regs.max()),
            flip_k=k, flip_rate_pct=100 * k / n, flip_CP95_pct=[100 * x for x in clopper_pearson(k, n)],
            family_gap_pct=g,
            pooled_family_gap_mean_pct=float(gv.mean()),
            family_gap_boot13_CI=list(cluster_bootstrap_ci(gv, seed=13)),
            family_gap_boot42_CI=list(cluster_bootstrap_ci(gv, seed=42)),
            families_with_gap_0=int((gv == 0).sum()), n_eff_gap_gt0=int((gv > 0).sum()),
            raw_err_mean_pct=float(raw_all.mean()), raw_err_sd_pct=float(raw_all.std(ddof=1)),
            raw_err_median_abs_pct=float(np.median(np.abs(raw_all))), raw_err_family_means_pct=per_fam_raw,
            n_instances_with_negative_prediction=int(sum(r["neg_pred"] for r in R)),
            flips_among_instances_with_all_positive_predictions=int(sum(r["flip"] for r in R if not r["neg_pred"])),
            n_instances_all_positive_predictions=int(sum(1 for r in R if not r["neg_pred"])),
            mean_regret_pct_all_positive_predictions=float(100*np.mean([r["regret"] for r in R if not r["neg_pred"]])) if any(not r["neg_pred"] for r in R) else None,
            flips_by_family={f: int(sum(r["flip"] for r in R if r["family"] == f)) for f in FAMILIES},
        )
    return out

full = {}
for label, bk in (("hw_only", HW), ("hw_plus_sim", HWSIM)):
    pr, res, re_ = run(bk, label)
    full[label] = summarize(pr, res, re_, label)
    # keep the worst offenders for the report
    worst = sorted([r for r in res if r["predictor"] in ("P-lin", "P-gbr")], key=lambda r: -r["regret"])[:10]
    full[label]["_worst_rows"] = [dict(family=r["family"], variant=r["variant"], tau=r["tau"], predictor=r["predictor"],
                                       regret_pct=100 * r["regret"]) for r in worst]
save_json("exp01_lofo_regret.json", full)
for lab in full:
    print("=====", lab)
    for p, d in full[lab].items():
        if p.startswith("_"): continue
        print(p, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in d.items()
                  if k in ("n_instances", "min_regret", "mean_regret_pct", "median_regret_pct", "p95_regret_pct", "max_regret_pct",
                           "flip_k", "flip_rate_pct", "flip_CP95_pct", "pooled_family_gap_mean_pct", "family_gap_boot13_CI",
                           "families_with_gap_0", "n_eff_gap_gt0", "raw_err_mean_pct", "raw_err_sd_pct", "raw_err_median_abs_pct",
                           "n_instances_with_negative_prediction")})
