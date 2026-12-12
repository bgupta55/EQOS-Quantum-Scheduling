"""EXP-10: the three 'still open' re-runs: Table 3 latency, Fig. 6 modal choices, LHS sweep.

Nothing in the manuscript, pending_v5 or paper-v10_re is modified; those files are only imported/read.
Outputs: results/exp10_latency.json, exp10_fig6.json, exp10_lhs.json
"""
import dataclasses, importlib.util, json, os, platform, statistics, sys, time
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from common import ref, save_json, WS

PAPER10 = WS / "paper-v10_re" / "eqos"
B = ref.Backend

# ----------------------------------------------------------------------------------------------
# 10a  Table 3 latency
# ----------------------------------------------------------------------------------------------
def load_energy_model():
    spec = importlib.util.spec_from_file_location("energy_model_v10", PAPER10 / "src" / "energy_model.py")
    m = importlib.util.module_from_spec(spec); sys.modules["energy_model_v10"] = m
    spec.loader.exec_module(m); return m

def latency_paper_method(reps_outer=7):
    """Same procedure as paper-v10_re/eqos/src/scheduler_latency_experiment.py (200 reps, 3 shot options,
    EnergyModel.estimate, filter F>=0.7, min energy). Repeated `reps_outer` times for spread."""
    em = load_energy_model()
    circ = em.CircuitProfile("QFT-5q", 5, 37, 47, 26, 5)
    base = list(em.BACKEND_PROFILES.values())
    out = {}
    for n in [3, 4, 10, 50, 100, 500]:
        rng = np.random.default_rng(0)
        pool = []
        for i in range(n):
            b = base[i % len(base)]
            pool.append(dataclasses.replace(b, name=f"{b.name}-{i}", idle_power_w=b.idle_power_w * (1 + rng.normal(0, 0.05))))
        model = em.EnergyModel(profiles={b.name: b for b in pool}); names = [b.name for b in pool]
        vals = []
        for _ in range(reps_outer):
            t0 = time.perf_counter()
            for _ in range(200):
                cands = [model.estimate(circ, bn, s) for bn in names for s in [256, 1024, 4096]]
                feas = [c for c in cands if c.est_fidelity >= 0.7]
                if feas: min(feas, key=lambda c: c.energy_j)
            vals.append((time.perf_counter() - t0) / 200 * 1000)
        out[n] = dict(n_pairs=3 * n, ms_runs=vals, ms_median=float(np.median(vals)), ms_min=min(vals), ms_max=max(vals))
    return out

def latency_frozen_method(reps_outer=7):
    """Frozen model eqos_select (the A16 procedure: 500 reps, synthetic random backends, seed 42)."""
    rng = ref.random.Random(42)
    c_test = ref.CIRCUITS_SUBMITTED[0]
    out = {}
    for n in [3, 4, 10, 50, 100, 500]:
        bk = {}
        for i in range(n):
            bk[f"B{i}"] = B(name=f"B{i}", P=rng.uniform(5000, 30000), t1=rng.uniform(0.01, 20), t2=rng.uniform(0.1, 200),
                            tr=rng.uniform(0.5, 200), e1=rng.uniform(0.01, 50), e2=rng.uniform(0.1, 300), er=rng.uniform(0.01, 20),
                            eps1=rng.uniform(1e-5, 1e-3), eps2=rng.uniform(1e-4, 2e-2), epsr=rng.uniform(1e-3, 1e-2),
                            w=rng.uniform(1, 100), c=rng.uniform(1e-5, 2e-3), provenance="synthetic", config="A")
        vals = []; n_feas = None
        for _ in range(reps_outer):
            t0 = time.perf_counter()
            for _ in range(500):
                ref.eqos_select(c_test, bk, 0.70)
            vals.append((time.perf_counter() - t0) / 500 * 1000)
        n_feas = len(ref.feasible_set_precision(c_test, bk, 0.70))
        out[n] = dict(ms_runs=vals, ms_median=float(np.median(vals)), ms_min=min(vals), ms_max=max(vals), n_feasible_in_pool=n_feas)
    return out

# ----------------------------------------------------------------------------------------------
# 10b  Fig. 6 modal EQOS backend per benchmark x tau (hardware-only)
# ----------------------------------------------------------------------------------------------
FIG6_ORDER = ["BernsteinVazirani", "DeutschJozsa", "GHZ", "RepetitionCode", "VQE", "QAOA-deep", "QAOA-wide", "QFT", "Grover"]
MAP_FROZEN = {"BernsteinVazirani": "BV", "DeutschJozsa": "DJ", "GHZ": "GHZ", "RepetitionCode": "Rep", "VQE": "VQE",
              "QAOA-deep": "QAOA-deep", "QAOA-wide": "QAOA-wide", "QFT": "QFT", "Grover": "Grover"}

def fig6():
    rows = json.load(open(PAPER10 / "results" / "layer2_monte_carlo_hardware_only.json"))
    stored = defaultdict(Counter); infeas = Counter()
    for r in rows:
        if r["policy"] != "EQOS": continue
        if not r["feasible"]: infeas[(r["benchmark"], r["tau"])] += 1; continue
        stored[(r["benchmark"], r["tau"])][r["chosen_backend"]] += 1
    taus = [0.5, 0.7, 0.85]
    # frozen model (3,300 instances; same instances as every other r2_v2 experiment)
    inst = ref.make_instances()
    frozen = defaultdict(Counter)
    for fi, fname, vi, tau, c in inst:
        n, s = ref.eqos_select(c, ref.BACKENDS_HW, tau)
        frozen[(fname, tau)][n if n else "INFEASIBLE"] += 1
    cells = []
    for bm in FIG6_ORDER:
        for tau in taus:
            sc = stored.get((bm, tau), Counter()); fc = frozen.get((MAP_FROZEN[bm], tau), Counter())
            s_mode = sc.most_common(1)[0][0] if sc else None
            f_mode = fc.most_common(1)[0][0] if fc else None
            cells.append(dict(benchmark=bm, tau=tau, stored_counts=dict(sc), stored_modal=s_mode,
                              frozen_counts=dict(fc), frozen_modal=f_mode, same_modal=(s_mode == f_mode)))
    # overall pick share
    ov_s = Counter(); ov_f = Counter()
    for k, c in stored.items(): ov_s.update(c)
    for k, c in frozen.items():
        for kk, v in c.items():
            if kk != "INFEASIBLE": ov_f[kk] += v
    return dict(cells=cells, n_same=sum(c["same_modal"] for c in cells), n_cells=len(cells),
                stored_overall_eqos_picks=dict(ov_s), frozen_overall_eqos_picks=dict(ov_f),
                stored_infeasible_counts={f"{k[0]}|{k[1]}": v for k, v in infeas.items()},
                stored_n_rows_total=len(rows))

# ----------------------------------------------------------------------------------------------
# 10c  +/-30 % joint Latin-Hypercube sweep of SC-B-lowpower (N=500, seed 20260711), frozen model
# ----------------------------------------------------------------------------------------------
def evaluate_hw(bks, inst):
    sv = defaultdict(list); sel = Counter(); tie_c = 0; tie_t = 0; n = 0
    for fi, fname, vi, tau, c in inst:
        bn, bs = ref.eqos_select(c, bks, tau)
        if bn is None: continue
        n += 1; sel[bn] += 1
        e = ref.attributed_energy(c, bks[bn], bs)
        for pol, fn in (("fid", ref.fidelity_first), ("cost", ref.cost_first), ("time", ref.time_first)):
            pn, ps = fn(c, bks, tau)
            if pn is None: sv[pol].append(0.0); continue
            sv[pol].append(ref.savings_pct(ref.attributed_energy(c, bks[pn], ps), e) or 0.0)
            if pol == "cost" and pn == bn: tie_c += 1
            if pol == "time" and pn == bn: tie_t += 1
    return dict(n=n, fid=statistics.mean(sv["fid"]), cost=statistics.mean(sv["cost"]), time=statistics.mean(sv["time"]),
                scb_pct=100 * sel["SC-B-lowpower"] / n, sel=dict(sel), tie_cost_pct=100 * tie_c / n, tie_time_pct=100 * tie_t / n)

def lhs(N=500, seed=20260711):
    from scipy.stats import qmc
    inst = ref.make_instances()
    base = ref.BACKENDS_HW["SC-B-lowpower"]
    base_eval = evaluate_hw(ref.BACKENDS_HW, inst)
    sampler = qmc.LatinHypercube(d=5, seed=seed)
    u = sampler.random(N)                       # in [0,1)^5
    mult = 0.7 + 0.6 * u                         # +/-30 %  -> [0.7, 1.3]
    res = []
    for k in range(N):
        mP, mt2, mc, mw, me = mult[k]
        scb = dataclasses.replace(base, P=base.P * mP, t2=base.t2 * mt2, t1=base.t1 * mt2, tr=base.tr * mt2,
                                  c=base.c * mc, w=base.w * mw, eps2=base.eps2 * me)
        bks = dict(ref.BACKENDS_HW); bks["SC-B-lowpower"] = scb
        r = evaluate_hw(bks, inst); r["mult"] = [float(x) for x in mult[k]]; res.append(r)
    def summ(key):
        v = np.array([r[key] for r in res]); return dict(min=float(v.min()), mean=float(v.mean()), max=float(v.max()), sd=float(v.std(ddof=1)))
    return dict(N=N, seed=seed, sampler="scipy.stats.qmc.LatinHypercube(d=5), multipliers 0.7+0.6u; t1,tr scaled with t2",
                baseline=base_eval, summary={k: summ(k) for k in ("cost", "time", "fid", "scb_pct", "tie_cost_pct", "tie_time_pct")},
                n_draws_scb_zero=sum(1 for r in res if r["scb_pct"] == 0), draws=res)

if __name__ == "__main__":
    env = dict(machine=platform.platform(), python=sys.version.split()[0], numpy=np.__version__,
               note="single Python thread, in-memory, no I/O in the timed loop")
    t = time.time()
    lat = dict(env=env, paper_method=latency_paper_method(), frozen_method=latency_frozen_method())
    save_json("exp10_latency.json", lat); print("latency done", round(time.time() - t, 1), "s")
    f6 = fig6(); save_json("exp10_fig6.json", f6); print("fig6 done; same modal in", f6["n_same"], "of", f6["n_cells"])
    t = time.time(); L = lhs(); save_json("exp10_lhs.json", L)
    print("lhs done", round(time.time() - t, 1), "s"); print(json.dumps({k: L[k] for k in ("baseline", "summary", "n_draws_scb_zero")}, indent=1, default=str)[:3000])
