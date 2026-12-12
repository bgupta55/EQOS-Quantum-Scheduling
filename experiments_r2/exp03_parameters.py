"""EXP-03  Parameter provenance (03a), time-model sensitivity (03b), energy-separation decomposition (03c),
gate-time sensitivity (03d).  Frozen model = pending_v5/run_all_experiments.py (submitted Table 4/5)."""
import math, json, collections, itertools, dataclasses
import numpy as np
from common import ref, HW, HWSIM, FAMILIES, save_json

out = {}
BN = list(HWSIM.keys())                       # SC-A-fast, SC-B-lowpower, TI-C-precise, SIM-fallback
base = {c.name: c for c in ref.CIRCUITS_SUBMITTED}

# ------------------------------------------------------------------ 03a: parameter table (as coded)
par = {}
for bn, b in ref.BACKENDS_SUBMITTED.items():
    par[bn] = dataclasses.asdict(b)
out["03a_parameters_as_coded"] = par

# implied active power (the sentence "1,526 W averaged across eleven benchmarks")
ap = {}
for bn, b in HWSIM.items():
    pw = ref.implied_active_power(b, ref.CIRCUITS_SUBMITTED)
    ap[bn] = {"mean_W": float(np.mean(pw)), "min_W": float(min(pw)), "max_W": float(max(pw)), "per_circuit": dict(zip(FAMILIES, map(float, pw)))}
out["03a_implied_active_power_W_(E_active/T_active)"] = ap

# active & idle share per backend (Table idlefraction replication)
idle_share = {}
for bn, b in HWSIM.items():
    sh = []
    for c in ref.CIRCUITS_SUBMITTED:
        s = 256
        t = ref.active_time_s(c, b)
        e_gate = s * (c.g1 * b.e1 + c.g2 * b.e2 + c.m * b.er) * 1e-6
        e_idle = b.P * t * s
        sh.append(e_idle / (e_gate + e_idle))
    idle_share[bn] = {"mean_pct": 100 * float(np.mean(sh)), "min_pct": 100 * min(sh), "max_pct": 100 * max(sh)}
out["03a_idle_share_pct_of_attributed_energy"] = idle_share

# energy per primitive: implied power e/t
prim = {}
for bn, b in HWSIM.items():
    prim[bn] = {"e1/t1_W": b.e1 / b.t1, "e2/t2_W": b.e2 / b.t2, "er/tr_W": b.er / b.tr}
out["03a_primitive_implied_power_W"] = prim

# ------------------------------------------------------------------ 03c decomposition (non-jittered benchmarks)
E = np.array([[ref.attributed_energy(base[f], HWSIM[b], 256) for b in BN] for f in FAMILIES])
T = np.array([[ref.active_time_s(base[f], HWSIM[b]) for b in BN] for f in FAMILIES])
P = np.array([HWSIM[b].P for b in BN])
lnE, lnT, lnP = np.log(E), np.log(T), np.log(P)[None, :]
dec = {}
pairs = list(itertools.combinations(range(len(BN)), 2))
for (a, b) in pairs:
    r = lnE[:, a] - lnE[:, b]
    rp = (lnP[0, a] - lnP[0, b]) * np.ones(len(FAMILIES))
    rt = lnT[:, a] - lnT[:, b]
    resid = r - (rp + rt)                              # = log ratio of (E/(P*T*s)) i.e. the gate-energy term
    share = np.abs(rp) / (np.abs(rp) + np.abs(rt))
    dec[f"{BN[a]} vs {BN[b]}"] = {
        "P_ratio": float(math.exp(rp[0])),
        "T_ratio_median": float(np.exp(np.median(rt))), "T_ratio_min": float(np.exp(rt.min())), "T_ratio_max": float(np.exp(rt.max())),
        "E_ratio_median": float(np.exp(np.median(r))), "E_ratio_min": float(np.exp(r.min())), "E_ratio_max": float(np.exp(r.max())),
        "median_share_P_|lnP|/(|lnP|+|lnT|)": float(np.median(share)),
        "max_abs_decomposition_residual_(e_gate_vs_P*T)": float(np.abs(resid).max()),
        "per_circuit_E_ratio": dict(zip(FAMILIES, map(float, np.exp(r))))}
out["03c_pairwise_decomposition"] = dec

HWn = [BN.index(b) for b in HW]
mm = {f: float(E[i, HWn].max() / E[i, HWn].min()) for i, f in enumerate(FAMILIES)}
mm4 = {f: float(E[i].max() / E[i].min()) for i, f in enumerate(FAMILIES)}
out["03c_max_over_min_energy_hw3"] = mm
out["03c_max_over_min_energy_all4"] = mm4
out["03c_max_over_min_energy_hw3_summary"] = {"min": min(mm.values()), "median": float(np.median(list(mm.values()))), "max": max(mm.values()),
        "n_circuits_ge_10x": int(sum(v >= 10 for v in mm.values()))}
out["03c_energy_J_at_s256_per_circuit"] = {f: {b: float(E[i, j]) for j, b in enumerate(BN)} for i, f in enumerate(FAMILIES)}
out["03c_active_time_s_per_shot_per_circuit"] = {f: {b: float(T[i, j]) for j, b in enumerate(BN)} for i, f in enumerate(FAMILIES)}

vd = {}
for i, f in enumerate(FAMILIES):
    x = lnE[i, HWn]; p = np.log(P[HWn]); t = lnT[i, HWn]
    vE = np.var(x); vP = np.var(p); vT = np.var(t); cov = np.mean((p - p.mean()) * (t - t.mean()))
    vd[f] = {"VarlnE": float(vE), "VarlnP": float(vP), "VarlnT": float(vT), "2Cov": float(2 * cov), "VarP+VarT+2Cov": float(vP + vT + 2 * cov),
             "corr_lnP_lnT": float(cov / math.sqrt(vP * vT)), "share_VarlnT": float(vT / (vP + vT + 2 * cov)), "share_VarlnP": float(vP / (vP + vT + 2 * cov)),
             "share_2Cov": float(2 * cov / (vP + vT + 2 * cov))}
out["03c_variance_decomposition_hw3"] = vd
out["03c_variance_decomposition_hw3_median"] = {k: float(np.median([vd[f][k] for f in FAMILIES])) for k in ("share_VarlnT", "share_VarlnP", "share_2Cov", "corr_lnP_lnT")}

# ------------------------------------------------------------------ decisions under modified backends
inst = ref.make_instances()

def run_decisions(backends_hw, energy_fn=None):
    ef = energy_fn or ref.attributed_energy
    share = collections.Counter(); sav = collections.defaultdict(list); n = 0; shots = collections.Counter()
    for (_, nm, vi, tau, c) in inst:
        cs = ref.feasible_set_precision(c, backends_hw, tau)
        if not cs:
            continue
        n += 1
        E_ = lambda x: ef(c, backends_hw[x[0]], x[1])
        eq = min(cs, key=E_); e_eq = E_(eq); share[eq[0]] += 1; shots[eq[1]] += 1
        cost = lambda x: ref.cost_usd(c, backends_hw[x[0]], x[1])
        wt = lambda x: ref.wall_time_s(c, backends_hw[x[0]])
        fs = max(ref.feasible_set_simple(c, backends_hw, tau), key=lambda nme: ref.circuit_fidelity(c, backends_hw[nme]))
        s_fs = ref.s_min_feasible(c, backends_hw[fs], tau) or 256
        pol = {"Fidelity-first": (fs, s_fs), "Cost-first": min(cs, key=cost), "Time-first": min(cs, key=wt)}
        for k, v in pol.items():
            e = ef(c, backends_hw[v[0]], v[1]); sav[k].append(100 * (e - e_eq) / e if e > 0 else 0.0)
    return {"N": n, "EQOS_choice": dict(share), "EQOS_shot_choice": {str(k): v for k, v in shots.items()},
            **{f"savings_vs_{k}": float(np.mean(v)) for k, v in sav.items()}}

base_res = run_decisions(HW)
out["03d_baseline_frozen"] = base_res

FACT = [0.2, 0.5, 2, 5, 10]
sw = {}
for bn in HW:
    for fct in FACT:
        mod = dict(HW); mod[bn] = dataclasses.replace(HW[bn], t2=HW[bn].t2 * fct)
        sw[f"{bn}|t2x{fct}"] = run_decisions(mod)
for fct in FACT:
    mod = {k: dataclasses.replace(v, t2=v.t2 * fct) for k, v in HW.items()}
    sw[f"ALL|t2x{fct}"] = run_decisions(mod)
out["03d_t2_sweep"] = sw
mod = dict(HW); mod["SC-A-fast"] = dataclasses.replace(HW["SC-A-fast"], t2=0.2)
out["03d_SC-A_t2_0.2us_(R2-folder-value)"] = run_decisions(mod)

flip = {}
for fct in FACT:
    mod = {k: dataclasses.replace(v, t2=v.t2 * fct) for k, v in HW.items()}
    ch = 0; tot = 0
    for f in FAMILIES:
        for tau in ref.TAU_VALUES:
            c = base[f]; c0 = ref.feasible_set_precision(c, HW, tau); c1 = ref.feasible_set_precision(c, mod, tau)
            if not c0 or not c1: continue
            tot += 1
            a0 = min(c0, key=lambda x: ref.attributed_energy(c, HW[x[0]], x[1]))[0]
            a1 = min(c1, key=lambda x: ref.attributed_energy(c, mod[x[0]], x[1]))[0]
            ch += (a0 != a1)
    flip[f"x{fct}"] = {"changed": ch, "of": tot}
out["03d_nominal_circuit_flips_ALL_t2"] = flip

# ------------------------------------------------------------------ 03b: time model (t_rep, t_job)  -- values ILLUSTRATIVE, not sourced
def make_energy_fn(trep_s, tjob_s):
    def ef(c, b, s):
        t = ref.active_time_s(c, b)
        e_gate = s * (c.g1 * b.e1 + c.g2 * b.e2 + c.m * b.er) * 1e-6
        tact = s * (t + trep_s.get(b.name, 0.0)) + tjob_s.get(b.name, 0.0)
        return e_gate + b.P * tact
    return ef

tm = {}
configs = {
    "none (frozen)": ({}, {}),
    "t_rep SC=10us, TI=100us": ({"SC-A-fast": 1e-5, "SC-B-lowpower": 1e-5, "TI-C-precise": 1e-4}, {}),
    "t_rep SC=100us, TI=1ms": ({"SC-A-fast": 1e-4, "SC-B-lowpower": 1e-4, "TI-C-precise": 1e-3}, {}),
    "t_rep SC=100us, TI=1ms, t_job=2s all QPU": ({"SC-A-fast": 1e-4, "SC-B-lowpower": 1e-4, "TI-C-precise": 1e-3},
                                                    {"SC-A-fast": 2.0, "SC-B-lowpower": 2.0, "TI-C-precise": 2.0}),
    "t_rep SC=1ms, TI=10ms": ({"SC-A-fast": 1e-3, "SC-B-lowpower": 1e-3, "TI-C-precise": 1e-2}, {}),
    "t_rep equal 100us all QPU": ({"SC-A-fast": 1e-4, "SC-B-lowpower": 1e-4, "TI-C-precise": 1e-4}, {}),
}
for lab, (tr_, tj_) in configs.items():
    ef = make_energy_fn(tr_, tj_)
    r = run_decisions(HW, energy_fn=ef)
    ch = collections.Counter(); N = 0
    for (_, nm, vi, tau, c) in inst:
        cs = ref.feasible_set_precision(c, HWSIM, tau)
        if cs:
            ch[min(cs, key=lambda x: ef(c, HWSIM[x[0]], x[1]))[0]] += 1; N += 1
    r["hwsim_choice"] = dict(ch)
    rr = []
    for f in FAMILIES:
        es = [ef(base[f], HW[b], 256) for b in HW]; rr.append(max(es) / min(es))
    r["max_over_min_energy_hw3_[median,min,max]"] = [float(np.median(rr)), float(min(rr)), float(max(rr))]
    flips = 0; tot = 0
    for (_, nm, vi, tau, c) in inst:
        cs = ref.feasible_set_precision(c, HW, tau)
        if not cs: continue
        a0 = min(cs, key=lambda x: ref.attributed_energy(c, HW[x[0]], x[1]))[0]; a1 = min(cs, key=lambda x: ef(c, HW[x[0]], x[1]))[0]
        flips += (a0 != a1); tot += 1
    r["share_decisions_changed_vs_frozen"] = flips / tot
    # idle share under this time model (mean over circuits, per backend, s=256)
    ids = {}
    for bn, b in HW.items():
        sh = []
        for c in ref.CIRCUITS_SUBMITTED:
            e_gate = 256 * (c.g1 * b.e1 + c.g2 * b.e2 + c.m * b.er) * 1e-6
            e_tot = ef(c, b, 256); sh.append((e_tot - e_gate) / e_tot)
        ids[bn] = 100 * float(np.mean(sh))
    r["idle_share_pct"] = ids
    tm[lab] = r
out["03b_time_model_sensitivity_(UNSOURCED_values_illustrative)"] = tm

save_json("exp03_parameters.json", out)
print(json.dumps({k: {kk: round(vv["mean_W"], 1) for kk, vv in [(k2, v2) for k2, v2 in v.items()]} for k, v in {"ap": ap}.items()}))
print(json.dumps(idle_share, indent=0)); print(json.dumps(prim, indent=0))
print(json.dumps(mm)); print(json.dumps(out["03c_max_over_min_energy_hw3_summary"])); print(json.dumps(out["03c_variance_decomposition_hw3_median"]))
for k, v in dec.items(): print(k, {kk: (round(vv, 4) if isinstance(vv, float) else vv) for kk, vv in v.items() if kk != "per_circuit_E_ratio"})
print("BASE", base_res)
for k, v in sw.items(): print(k, v)
print(flip); print(out["03d_SC-A_t2_0.2us_(R2-folder-value)"])
for k, v in tm.items(): print(k, v)
