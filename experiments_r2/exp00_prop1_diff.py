"""EXP-00 part 3: Property-1 on every policy (+ predictive EQOS) and an independent numpy re-implementation (differential test)."""
import json, math, random
import numpy as np
from common import *

inst = ref.make_instances()
out = {}

POLS = {
    "fidelity_first": ref.fidelity_first, "cost_first": ref.cost_first, "time_first": ref.time_first,
    "min_queue_wait": ref.least_busy, "balanced": ref.balanced_energy_blind,
}

def prop1(backends, label):
    res = {p: dict(n=0, viol=0, first=[]) for p in list(POLS) + ["round_robin_feasible"]}
    ctr = [0]
    for fi, f, vi, tau, c in inst:
        bn, bs = ref.eqos_select(c, backends, tau)
        if bn is None: continue
        e0 = ref.attributed_energy(c, backends[bn], bs)
        for p, fn in POLS.items():
            n2, s2 = fn(c, backends, tau)
            if n2 is None: continue
            e = ref.attributed_energy(c, backends[n2], s2)
            res[p]["n"] += 1
            if e < e0 - 1e-12 * max(1, e0):
                res[p]["viol"] += 1
                if len(res[p]["first"]) < 10: res[p]["first"].append((f, vi, tau, n2, s2))
        n2, s2 = ref.round_robin_feasible(c, backends, tau, ctr)
        e = ref.attributed_energy(c, backends[n2], s2)
        res["round_robin_feasible"]["n"] += 1
        if e < e0 - 1e-12 * max(1, e0): res["round_robin_feasible"]["viol"] += 1
    out[f"prop1_{label}"] = res

prop1(HW, "hw_only"); prop1(HWSIM, "hw_plus_sim")

# Predictive EQOS (parametric noise, one draw/candidate): realized TRUE energy of the noisy argmin must be >= EQOS
def pred_prop1(backends, sigma, seed):
    rng = np.random.default_rng(seed)
    n = v = 0; minreg = 1e9
    for fi, f, vi, tau, c in inst:
        cands = ref.feasible_set_precision(c, backends, tau)
        if not cands: continue
        E = np.array([ref.attributed_energy(c, backends[a], s) for a, s in cands])
        Eh = E * np.maximum(0.05, 1 + rng.normal(0, sigma, len(E)))
        reg = (E[np.argmin(Eh)] - E.min()) / E.min()
        n += 1; v += reg < -1e-12; minreg = min(minreg, reg)
    return dict(n=n, violations=int(v), min_regret=float(minreg))
out["prop1_predictive"] = {f"hw_sigma{int(s*100)}": pred_prop1(HW, s, 20260902) for s in (0.05, 0.10, 0.20, 0.35)}

# old section 8.5 vector: interpreted as "realized-energy gap" it must be >= 0 per Property 1
import csv
vals = [float(r["rel_error_pct"]) for r in csv.DictReader(open(WS / "MAJOR_REVISION_JGC/pending_v5/results_v5/a7_lofo_errors_raw.csv"))]
neg = [v for v in vals if v < -1e-9]
out["prop1_old_sec85_vector"] = dict(n=len(vals), n_negative=len(neg), share_negative=len(neg) / len(vals),
                                     min=min(vals), first10_negative=neg[:10])

# old unrestricted RR (known)
# ---------------- independent re-implementation (numpy only, no ref functions for logic) ----------------
# parameters are read from the ref objects (shared INPUTS), all arithmetic below is re-written.
def mk_arrays(bk):
    names = list(bk)
    A = lambda a: np.array([getattr(bk[n], a) for n in names], float)
    return names, dict(P=A("P"), t1=A("t1"), t2=A("t2"), tr=A("tr"), e1=A("e1"), e2=A("e2"), er=A("er"),
                       q1=A("eps1"), q2=A("eps2"), qr=A("epsr"), w=A("w"), c=A("c"))

GRID = np.array([256, 512, 1024])

def indep_eqos(g1, g2, m, kind, tau, X):
    """returns (index, shots, energy) or None. Independent derivation of Eq. 1-6 + precision rule."""
    F = (1 - X["q1"]) ** g1 * (1 - X["q2"]) ** g2 * (1 - X["qr"]) ** m
    T = (g1 * X["t1"] + g2 * X["t2"] + m * X["tr"]) * 1e-6
    Eact = (g1 * X["e1"] + g2 * X["e2"] + m * X["er"]) * 1e-6
    if kind == "estimator":
        need = np.ceil((1.0 / (0.05 * F)) ** 2)
    else:
        with np.errstate(divide="ignore", invalid="ignore"):
            need = np.where(F > tau, np.ceil(1.645 ** 2 * F * (1 - F) / (F - tau) ** 2), np.inf)
    ok = F >= tau
    best = None
    for i in range(len(F)):
        if not ok[i]: continue
        cand = GRID[GRID >= need[i]]
        if cand.size == 0: continue
        s = int(cand[0])
        E = s * Eact[i] + X["P"][i] * T[i] * s
        if best is None or E < best[2]: best = (i, s, E)
    return best

def compare(instances, bk, label):
    names, X = mk_arrays(bk)
    mism = 0; n = 0; maxrel = 0.0
    for (f, vi, tau, c) in instances:
        r = indep_eqos(c.g1, c.g2, c.m, c.kind, tau, X)
        bn, bs = ref.eqos_select(c, bk, tau)
        n += 1
        if (r is None) != (bn is None): mism += 1; continue
        if r is None: continue
        if names[r[0]] != bn or r[1] != bs: mism += 1
        e_ref = ref.attributed_energy(c, bk[bn], bs)
        maxrel = max(maxrel, abs(r[2] - e_ref) / e_ref)
    out[f"diff_{label}"] = dict(n=n, mismatches=mism, max_rel_energy_diff=maxrel)

# (a) 11 un-jittered benchmarks x 3 tau x 2 scenarios
bench = [("%s" % c.name, 0, tau, c) for c in ref.CIRCUITS_SUBMITTED for tau in ref.TAU_VALUES]
compare(bench, HW, "11bench_hw"); compare(bench, HWSIM, "11bench_hwsim")
# (b) the 3,300 production instances
prod = [(f, vi, tau, c) for fi, f, vi, tau, c in inst]
compare(prod, HW, "3300_hw"); compare(prod, HWSIM, "3300_hwsim")
# (c) 1,000 fresh random jittered instances (numpy generator, independent of the production jitter stream)
g = np.random.default_rng(424242)
fresh = []
for _ in range(1000):
    base = ref.CIRCUITS_SUBMITTED[g.integers(0, 11)]
    j = lambda x: max(1, int(round(x * (1 + g.uniform(-0.15, 0.15)))))
    c = ref.Circuit(base.name, base.n_q, j(base.g1), j(base.g2), j(base.m), base.kind)
    fresh.append((base.name, 0, float(g.choice(ref.TAU_VALUES)), c))
compare(fresh, HW, "1000_fresh_hw"); compare(fresh, HWSIM, "1000_fresh_hwsim")

save_json("exp00_prop1_diff.json", out)
print(json.dumps(out, indent=1, default=str))
