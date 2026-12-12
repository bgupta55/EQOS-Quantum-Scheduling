"""EXP-02 part B2: explain the 1-2 pp residual between the manuscript's Table 13 and the two-candidate closed form.
Re-uses the ORIGINAL July/Sept-2026 code (paper-v10_re/eqos/src, imported read-only) and re-runs its close-pair Monte-Carlo
with three variants:  (V0) as in the manuscript (6 candidates = 2 backends x 3 shot options, instance-averaged inversion)
                      (V1) only 1 shot option per backend (strict 2-candidate problem)
                      (V2) V0 but with the realised ENERGY gap (not the idle-power gap) used for the closed form.
Seed 20260902 as in the original."""
import sys, os, json, importlib.util, math
import numpy as np
from common import *
SRC = WS / "paper-v10_re/eqos/src"
sys.path.insert(0, str(SRC))
spec = importlib.util.spec_from_file_location("e3", SRC / "experiment_e3_close_energy.py")
e3 = importlib.util.module_from_spec(spec); spec.loader.exec_module(e3)
from energy_model import EnergyModel
import scheduler as sch, benchmarks
from scipy import integrate, stats

SIG = [0.05, 0.10, 0.20, 0.35]
def fp(delta, sigma, floor=0.05):
    g = lambda e2: stats.norm.pdf(e2, 0, sigma) * stats.norm.sf(((1 + delta) * max(floor, 1 + e2) - 1) / sigma)
    return integrate.quad(g, -8 * sigma, 8 * sigma, points=[0.0], limit=400)[0]

def run(sep, shot_options, n_trials=30, seed=20260902):
    d, e = e3.make_close_pair(sep, "x")
    model = EnergyModel({d.name: d, e.name: e}); names = [d.name, e.name]
    base = {n: f()[0] for n, f in benchmarks.ALL_BENCHMARKS.items()}
    master = np.random.default_rng(20260711); noise_rng = np.random.default_rng(seed)
    old = sch.SHOT_OPTIONS
    sch.SHOT_OPTIONS = shot_options
    rows = []; egaps = []
    try:
        for bname, bp in base.items():
            for tau in e3.FIDELITY_THRESHOLDS:
                for t in range(e3.N_MC_PER_CONFIG):
                    rng = np.random.default_rng(master.integers(0, 2 ** 31 - 1))
                    prof = e3.jittered_profile(bp, rng)
                    r0 = sch.eqos_schedule(model, prof, names, tau)
                    if not r0.feasible: continue
                    # realised energy gap between the two backends at the best shot count
                    Ed = model.estimate(prof, d.name, shot_options[0]).energy_j
                    Ee = model.estimate(prof, e.name, shot_options[0]).energy_j
                    egaps.append(abs(Ee / Ed - 1))
                    for sg in SIG:
                        same = 0
                        for k in range(n_trials):
                            rp = sch.predictive_eqos_schedule(model, prof, names, tau, sg, noise_rng)
                            if rp.feasible and rp.chosen_backend == r0.chosen_backend: same += 1
                        rows.append((bname, tau, sg, same / n_trials))
    finally:
        sch.SHOT_OPTIONS = old
    out = {}
    for sg in SIG:
        grp = {}
        for b, tau, s, v in rows:
            if s == sg: grp.setdefault((b, tau), []).append(v)
        out[sg] = 1 - float(np.mean([np.mean(v) for v in grp.values()]))
    return out, float(np.mean(egaps)), len(rows) // len(SIG)

res = {}
for sep in (0.05, 0.10, 0.20):
    v0, eg0, n0 = run(sep, [256, 1024, 4096])
    v1, eg1, n1 = run(sep, [256])
    res[f"sep{int(sep*100)}"] = dict(
        n_instances=n0, mean_energy_gap_between_backends_pct=100 * eg0,
        V0_manuscript_style_6cand={f"s{int(k*100)}": 100 * v for k, v in v0.items()},
        V1_single_shot_2cand={f"s{int(k*100)}": 100 * v for k, v in v1.items()},
        closed_form_at_idle_sep={f"s{int(k*100)}": 100 * fp(sep, k) for k in SIG},
        closed_form_at_energy_gap={f"s{int(k*100)}": 100 * fp(eg0, k) for k in SIG})
save_json("exp02_partB2_replication.json", res)
print(json.dumps(res, indent=1))
