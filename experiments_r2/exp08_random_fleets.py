"""EXP-08  Randomly generated fleets, Gaussian-copula control of the rank correlation between energy and cost/queue-wait.
Seed 20261101.  1,000 fleets (250 per target Spearman rho in {-0.5, 0, 0.5, 0.9}), 3-8 QPU-like backends each (no simulator).
Instance set: 11 families x 3 tau x 10 jitters (330 instances / fleet).  Pipeline: frozen feasibility (fidelity + frozen precision rule, S3).

All parameter ranges below are ASSUMPTIONS taken from the dev guide table (not literature-sourced here).
"""
import math, json, random, collections, dataclasses, time
import numpy as np
from scipy.stats import spearmanr, norm, rankdata
from common import ref, FAMILIES, save_json, cluster_bootstrap_ci

SEED = 20261101
rng = np.random.default_rng(SEED)
RHOS = [-0.5, 0.0, 0.5, 0.9]
PER_RHO = 250
t_start = time.time()

# --- reduced instance set
prng = random.Random(SEED)
INST = []
for base in ref.CIRCUITS_SUBMITTED:
    for vi in range(10):
        c = ref.jitter(base, prng)
        for tau in ref.TAU_VALUES:
            INST.append((base.name, tau, c))

def loguni(lo, hi, size=None):
    return np.exp(rng.uniform(math.log(lo), math.log(hi), size))

def make_fleet(rho):
    n = int(rng.integers(3, 9))
    P = loguni(3e3, 4e4, n)
    t2 = loguni(20e-9, 1e-3, n) * 1e6                 # microseconds
    t1 = t2 * np.exp(rng.normal(math.log(0.2), 0.3, n))
    tr = t2 * np.exp(rng.normal(math.log(4.0), 0.5, n))
    act_frac = loguni(1e-3, 8e-2, n)                  # active power / idle power  (frozen: SC-A 0.059, SC-B 0.054, TI-C ~1e-6)
    # per-primitive energies: e = act_frac * P * t   (uJ, since t in us)
    e1, e2, er = act_frac * P * t1, act_frac * P * t2, act_frac * P * tr
    eps2 = loguni(1e-3, 3e-2, n); epsr = loguni(1e-3, 1e-2, n); eps1 = np.full(n, 5e-5)
    cost_vals = np.sort(loguni(1e-5, 2e-3, n))
    wait_vals = np.sort(np.exp(rng.normal(math.log(30.0), 1.0, n)))
    # energy-per-shot proxy: median over the 11 base circuits of attributed energy per shot (s=1)
    bt = []
    for i in range(n):
        es = []
        for c in ref.CIRCUITS_SUBMITTED:
            t = (c.g1 * t1[i] + c.g2 * t2[i] + c.m * tr[i]) * 1e-6
            es.append((c.g1 * e1[i] + c.g2 * e2[i] + c.m * er[i]) * 1e-6 + P[i] * t)
        bt.append(np.median(es))
    bt = np.array(bt)
    # Gaussian copula: single latent factor, Pearson r = 2 sin(pi rho / 6) gives target Spearman rho (for the bivariate normal)
    r = 2 * math.sin(math.pi * rho / 6)
    zE = norm.ppf((rankdata(bt) - 0.5) / n)
    zc = r * zE + math.sqrt(1 - r * r) * rng.standard_normal(n)
    zw = r * zE + math.sqrt(1 - r * r) * rng.standard_normal(n)
    cost = cost_vals[(rankdata(zc, method="ordinal") - 1).astype(int)]
    wait = wait_vals[(rankdata(zw, method="ordinal") - 1).astype(int)]
    be = {}
    for i in range(n):
        be[f"B{i}"] = ref.Backend(name=f"B{i}", P=float(P[i]), t1=float(t1[i]), t2=float(t2[i]), tr=float(tr[i]), e1=float(e1[i]), e2=float(e2[i]), er=float(er[i]),
                                  eps1=float(eps1[i]), eps2=float(eps2[i]), epsr=float(epsr[i]), w=float(wait[i]), c=float(cost[i]), provenance="random", config="rand")
    rs_c = spearmanr(bt, cost)[0] if n > 2 else float("nan"); rs_w = spearmanr(bt, wait)[0] if n > 2 else float("nan")
    return be, n, rs_c, rs_w, spearmanr(cost, wait)[0]

def run_fleet(be):
    names = list(be)
    sav = {"Fidelity-first": [], "Cost-first": [], "Time-first": [], "Balanced": [], "MinQueueWait": []}
    pen_cost = []; pen_time = []; n_feas = 0; same_cost = 0; same_time = 0; ch = collections.Counter()
    fam = collections.defaultdict(lambda: collections.defaultdict(list))
    for (nm, tau, c) in INST:
        cs = ref.feasible_set_precision(c, be, tau)
        if not cs:
            continue
        n_feas += 1
        eq = min(cs, key=lambda k: ref.attributed_energy(c, be[k[0]], k[1])); e_q = ref.attributed_energy(c, be[eq[0]], eq[1])
        ch[eq[0]] += 1
        fs = max(ref.feasible_set_simple(c, be, tau), key=lambda n: ref.circuit_fidelity(c, be[n]))
        pol = {"Fidelity-first": (fs, ref.s_min_feasible(c, be[fs], tau) or 256),
               "Cost-first": ref.cost_first(c, be, tau), "Time-first": ref.time_first(c, be, tau),
               "Balanced": ref.balanced_energy_blind(c, be, tau), "MinQueueWait": ref.least_busy(c, be, tau)}
        for k, (n, s) in pol.items():
            e = ref.attributed_energy(c, be[n], s)
            v = 100 * (e - e_q) / e if e > 0 else 0.0
            sav[k].append(v); fam[k][nm].append(v)
        cf = pol["Cost-first"]; tf = pol["Time-first"]
        pen_cost.append(100 * (ref.cost_usd(c, be[eq[0]], eq[1]) / ref.cost_usd(c, be[cf[0]], cf[1]) - 1))
        pen_time.append(100 * ((be[eq[0]].w + ref.active_time_s(c, be[eq[0]])) / (be[tf[0]].w + ref.active_time_s(c, be[tf[0]])) - 1))
        same_cost += (cf[0] == eq[0]); same_time += (tf[0] == eq[0])
    if n_feas == 0:
        return None
    r = {"n_feasible_instances": n_feas, "share_instances_feasible": n_feas / len(INST),
         **{f"sav_{k}": float(np.mean(v)) for k, v in sav.items()},
         "eqos_cost_penalty_vs_cost_first_pct": float(np.mean(pen_cost)), "eqos_turn_penalty_vs_time_first_pct": float(np.mean(pen_time)),
         "share_eqos_equals_cost_first": same_cost / n_feas, "share_eqos_equals_time_first": same_time / n_feas, "n_distinct_eqos_backends": len(ch)}
    return r

rows = []
for rho in RHOS:
    for k in range(PER_RHO):
        be, n, rs_c, rs_w, rs_cw = make_fleet(rho)
        r = run_fleet(be)
        if r is None:
            rows.append({"rho": rho, "n": n, "infeasible_fleet": True}); continue
        r.update({"rho": rho, "n": n, "realised_spearman_E_cost": rs_c, "realised_spearman_E_wait": rs_w, "realised_spearman_cost_wait": rs_cw, "infeasible_fleet": False})
        rows.append(r)
    print("rho", rho, "done", time.time() - t_start, flush=True)

import csv
(WS_RES := __import__("common").RES)
with open(WS_RES / "exp08_fleets.csv", "w", newline="") as f:
    keys = sorted({k for r in rows for k in r})
    w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)

def q(v, ps=(5, 25, 50, 75, 95)):
    return {f"p{p}": float(np.percentile(v, p)) for p in ps}

summ = {}
for rho in RHOS:
    R = [r for r in rows if r["rho"] == rho and not r["infeasible_fleet"]]
    d = {"n_fleets_total": sum(1 for r in rows if r["rho"] == rho), "n_fleets_with_feasible_instances": len(R),
         "mean_n_backends": float(np.mean([r["n"] for r in R])),
         "realised_spearman_E_cost_mean": float(np.nanmean([r["realised_spearman_E_cost"] for r in R])),
         "realised_spearman_E_wait_mean": float(np.nanmean([r["realised_spearman_E_wait"] for r in R])),
         "mean_share_instances_feasible": float(np.mean([r["share_instances_feasible"] for r in R]))}
    for k in ("Fidelity-first", "Cost-first", "Time-first", "Balanced", "MinQueueWait"):
        v = np.array([r[f"sav_{k}"] for r in R])
        d[f"sav_{k}"] = {**q(v), "mean": float(v.mean()), "share_fleets_lt_5pct": float((v < 5).mean()), "share_fleets_lt_1pct": float((v < 1).mean())}
    d["eqos_cost_penalty_vs_cost_first_pct"] = {**q([r["eqos_cost_penalty_vs_cost_first_pct"] for r in R]), "mean": float(np.mean([r["eqos_cost_penalty_vs_cost_first_pct"] for r in R]))}
    d["eqos_turn_penalty_vs_time_first_pct"] = {**q([r["eqos_turn_penalty_vs_time_first_pct"] for r in R]), "mean": float(np.mean([r["eqos_turn_penalty_vs_time_first_pct"] for r in R]))}
    d["share_eqos_equals_cost_first_mean"] = float(np.mean([r["share_eqos_equals_cost_first"] for r in R]))
    d["share_eqos_equals_time_first_mean"] = float(np.mean([r["share_eqos_equals_time_first"] for r in R]))
    summ[str(rho)] = d
# pooled relation between realised correlation and savings
Rall = [r for r in rows if not r["infeasible_fleet"] and r["n"] >= 4]
rel = {}
for k in ("Cost-first", "Time-first", "Balanced"):
    x = [r["realised_spearman_E_cost"] if k != "Time-first" else r["realised_spearman_E_wait"] for r in Rall]
    y = [r[f"sav_{k}"] for r in Rall]
    rel[k] = {"spearman_realised_corr_vs_savings": float(spearmanr(x, y, nan_policy="omit")[0]), "n": len(Rall)}
# binned
bins = [(-1.01, -0.5), (-0.5, 0.0), (0.0, 0.5), (0.5, 0.8), (0.8, 1.01)]
binned = {}
for (lo, hi) in bins:
    S = [r for r in Rall if lo <= r["realised_spearman_E_cost"] < hi]
    if S:
        binned[f"[{lo},{hi})"] = {"n": len(S), "median_sav_vs_Cost-first": float(np.median([r["sav_Cost-first"] for r in S])),
                                  "share_lt_5pct": float(np.mean([r["sav_Cost-first"] < 5 for r in S]))}
out = {"seed": SEED, "n_fleets": len(rows), "n_instances_per_fleet": len(INST), "per_rho": summ, "relation_realised_corr_savings_(n>=4_backends)": rel,
       "binned_by_realised_E_cost_corr": binned, "assumptions": {
           "P_idle": "log-uniform 3-40 kW", "t2": "log-uniform 20 ns - 1 ms", "t1": "t2 * lognormal(median 0.2, sd_ln 0.3)", "tr": "t2 * lognormal(median 4, sd_ln 0.5)",
           "active power / idle power": "log-uniform 1e-3 - 8e-2 (frozen: SC-A 0.059, SC-B 0.054, TI-C ~1e-6) ; e_x = frac * P * t_x", "eps1": "5e-5 fixed", "eps2": "log-uniform 1e-3 - 3e-2",
           "epsr": "log-uniform 1e-3 - 1e-2", "queue wait": "lognormal median 30 s, sigma_ln 1", "cost/shot": "log-uniform 1e-5 - 2e-3 USD",
           "copula": "single-factor Gaussian copula, Pearson r = 2 sin(pi rho/6) between normal score of the per-fleet energy proxy and cost/wait (marginals reassigned by rank)",
           "energy proxy": "median over the 11 base circuits of attributed energy per shot (s=1)"}, "wall_s": time.time() - t_start}
save_json("exp08_random_fleets.json", out)
print(json.dumps(summ, indent=0)[:6000]); print(rel); print(binned)
