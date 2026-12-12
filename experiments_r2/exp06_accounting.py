"""EXP-06  Accounting conventions (A: cross-evaluation, B: utilisation sweep, C: facility DES).

Model: frozen pending_v5 backends/circuits/feasibility (fidelity + frozen precision rule, S={256,512,1024}),
hardware-only scenario (3 QPUs) unless stated; hw+sim cross-evaluation also reported.
Seeds: instances 20260711 (frozen make_instances); DES arrivals 1101 + replication index.
"""
import math, json, collections, dataclasses, time
import numpy as np
from common import ref, HW, HWSIM, FAMILIES, save_json, cluster_bootstrap_ci

inst = ref.make_instances()
BN = list(HW)
out = {}

# ------------------------------------------------------------------ time models
TREP = {"SC-A-fast": 1e-4, "SC-B-lowpower": 1e-4, "TI-C-precise": 1e-3, "SIM-fallback": 0.0}   # ILLUSTRATIVE, not sourced
TJOB = {"SC-A-fast": 2.0, "SC-B-lowpower": 2.0, "TI-C-precise": 2.0, "SIM-fallback": 0.0}

def T_of(c, b, s, model):
    t = ref.active_time_s(c, b)
    if model == "M1_gate_time_only":
        return s * t
    return s * (t + TREP[b.name]) + TJOB[b.name]

def eact(c, b, s):
    return s * (c.g1 * b.e1 + c.g2 * b.e2 + c.m * b.er) * 1e-6

# conventions
def E_conv(conv, c, b, s, model, u=None):
    ea = eact(c, b, s); T = T_of(c, b, s, model)
    if conv == "A":   return ea + b.P * T
    if conv == "Q":   return ea + b.P * (T + b.w)
    if conv == "M":   return ea
    if conv == "U05": return ea + b.P * T / 0.5
    if conv == "U02": return ea + b.P * T / 0.2
    if conv == "UB":  return ea + b.P * T / u[b.name]       # per-backend utilisation dict
    raise ValueError(conv)

def cands(c, backends, tau):
    return ref.feasible_set_precision(c, backends, tau)      # [(name, s)]

# ------------------------------------------------------------------ A: cross-evaluation matrix
def cross_eval(backends, model, label):
    X = ["A", "Q", "M", "U05"]
    pol_names = [f"EQOS_{x}" for x in X] + ["Fidelity-first", "Cost-first", "Time-first"]
    recs = {p: {y: [] for y in X} for p in pol_names}
    same_choice = {p: [] for p in pol_names}; N = 0
    fam_of = []
    per_inst_choice = {p: [] for p in pol_names}
    for (_, nm, vi, tau, c) in inst:
        cs = cands(c, backends, tau)
        if not cs:
            continue
        N += 1; fam_of.append(nm)
        sel = {}
        for x in X:
            sel[f"EQOS_{x}"] = min(cs, key=lambda k: E_conv(x, c, backends[k[0]], k[1], model))
        fs = max(ref.feasible_set_simple(c, backends, tau), key=lambda n: ref.circuit_fidelity(c, backends[n]))
        sel["Fidelity-first"] = (fs, ref.s_min_feasible(c, backends[fs], tau) or 256)
        sel["Cost-first"] = min(cs, key=lambda k: ref.cost_usd(c, backends[k[0]], k[1]))
        sel["Time-first"] = min(cs, key=lambda k: ref.wall_time_s(c, backends[k[0]]))
        for p in pol_names:
            n_, s_ = sel[p]
            per_inst_choice[p].append(n_)
            for y in X:
                recs[p][y].append(E_conv(y, c, backends[n_], s_, model))
    fam_arr = np.array(fam_of)
    res = {"N": N, "label": label}
    mat_E = {}; mat_reg = {}; mat_reg_med = {}; mat_reg_ratio_of_means = {}
    for p in pol_names:
        mat_E[p] = {}; mat_reg[p] = {}; mat_reg_med[p] = {}; mat_reg_ratio_of_means[p] = {}
        for y in X:
            e = np.array(recs[p][y]); ey = np.array(recs[f"EQOS_{y}"][y])
            mat_E[p][y] = float(e.mean())
            reg = e / ey - 1
            mat_reg[p][y] = float(100 * reg.mean())                      # mean per-instance regret, %
            mat_reg_med[p][y] = float(100 * np.median(reg))
            mat_reg_ratio_of_means[p][y] = float(100 * (e.mean() / ey.mean() - 1))
    res["mean_energy_J"] = mat_E
    res["mean_per_instance_regret_pct"] = mat_reg
    res["median_per_instance_regret_pct"] = mat_reg_med
    res["ratio_of_means_regret_pct"] = mat_reg_ratio_of_means
    ref_choice = np.array(per_inst_choice["EQOS_A"])
    res["choice_agreement_with_EQOS_A_pct"] = {p: float(100 * (np.array(per_inst_choice[p]) == ref_choice).mean()) for p in pol_names}
    res["choice_distribution"] = {p: dict(collections.Counter(per_inst_choice[p])) for p in pol_names}
    # family-level (cluster) bootstrap CI of mean per-instance regret for the 4 EQOS rows off-diagonal
    ci = {}
    for p in pol_names:
        ci[p] = {}
        for y in X:
            e = np.array(recs[p][y]); ey = np.array(recs[f"EQOS_{y}"][y]); reg = 100 * (e / ey - 1)
            fm = [reg[fam_arr == f].mean() for f in FAMILIES if (fam_arr == f).any()]
            ci[p][y] = [float(np.mean(fm)), *map(float, cluster_bootstrap_ci(fm))]
    res["family_level_regret_pct_mean_and_CI"] = ci
    return res

out["A_hw_M1"] = cross_eval(HW, "M1_gate_time_only", "hardware-only, frozen gate-time model")
out["A_hwsim_M1"] = cross_eval(HWSIM, "M1_gate_time_only", "hardware+sim, frozen gate-time model")
out["A_hw_M2"] = cross_eval(HW, "M2_trep_tjob", "hardware-only, M2 time model (t_rep SC 100us/TI 1ms, t_job 2 s; ILLUSTRATIVE)")

# ------------------------------------------------------------------ B: utilisation sweep
def policy_savings(backends, model, conv, uvec=None):
    N = 0; sav = collections.defaultdict(list); share = collections.Counter(); rr = [0]
    for (_, nm, vi, tau, c) in inst:
        cs = cands(c, backends, tau)
        if not cs: continue
        N += 1
        E = lambda k: E_conv(conv, c, backends[k[0]], k[1], model, uvec)
        eq = min(cs, key=E); e_eq = E(eq); share[eq[0]] += 1
        fs = max(ref.feasible_set_simple(c, backends, tau), key=lambda n: ref.circuit_fidelity(c, backends[n]))
        pol = {"Fidelity-first": (fs, ref.s_min_feasible(c, backends[fs], tau) or 256),
               "Cost-first": min(cs, key=lambda k: ref.cost_usd(c, backends[k[0]], k[1])),
               "Time-first": min(cs, key=lambda k: ref.wall_time_s(c, backends[k[0]]))}
        srt = sorted(cs, key=lambda k: k[0]); pol["RoundRobin-Feasible"] = srt[rr[0] % len(srt)]; rr[0] += 1
        for k, v in pol.items():
            e = E(v); sav[k].append(100 * (e - e_eq) / e if e > 0 else 0.0)
    return {"N": N, "EQOS_choice": dict(share), **{f"savings_vs_{k}": float(np.mean(v)) for k, v in sav.items()}}

B = {}
for u in (1.0, 0.8, 0.5, 0.25, 0.1):
    B[f"uniform_u={u}"] = policy_savings(HW, "M1_gate_time_only", "UB", {b: u for b in BN})
profiles = {
    "SC-A 0.8 / SC-B 0.2 / TI-C 0.5": {"SC-A-fast": 0.8, "SC-B-lowpower": 0.2, "TI-C-precise": 0.5},
    "SC-A 0.2 / SC-B 0.8 / TI-C 0.5": {"SC-A-fast": 0.2, "SC-B-lowpower": 0.8, "TI-C-precise": 0.5},
    "SC-A 0.8 / SC-B 0.8 / TI-C 0.2": {"SC-A-fast": 0.8, "SC-B-lowpower": 0.8, "TI-C-precise": 0.2},
    "SC-A 0.5 / SC-B 0.5 / TI-C 0.05": {"SC-A-fast": 0.5, "SC-B-lowpower": 0.5, "TI-C-precise": 0.05},
    "SC-A 0.8 / SC-B 0.1 / TI-C 0.8": {"SC-A-fast": 0.8, "SC-B-lowpower": 0.1, "TI-C-precise": 0.8},
}
for lab, uv in profiles.items():
    B[f"per_backend_{lab}"] = policy_savings(HW, "M1_gate_time_only", "UB", uv)
# break-even utilisation ratio: SC-B (P=11k) vs SC-A (P=26k) idle-dominated => 1/u_B vs 1/u_A  (analytic, per nominal circuit)
be = {}
for f in FAMILIES:
    c = [x for x in ref.CIRCUITS_SUBMITTED if x.name == f][0]
    a, b = HW["SC-A-fast"], HW["SC-B-lowpower"]
    # ratio uB/uA at which E_B == E_A (s=256): ea_B + P_B T_B/uB = ea_A + P_A T_A/uA ; solve for uB given uA=1
    ea_A, ea_B = eact(c, a, 256), eact(c, b, 256); T_A, T_B = ref.active_time_s(c, a) * 256, ref.active_time_s(c, b) * 256
    be[f] = float(b.P * T_B / (ea_A + a.P * T_A - ea_B)) if (ea_A + a.P * T_A - ea_B) > 0 else None
B["break_even_uB_for_SC-B_to_tie_SC-A_at_uA=1_(by circuit)"] = be
out["B_utilisation"] = B

# ------------------------------------------------------------------ C: facility-level DES
def precompute(model, backends):
    """per-instance arrays over backends: feasible mask, s, T, e_act, F, cost"""
    names = list(backends); rows = []
    for (_, nm, vi, tau, c) in inst:
        cs = dict(cands(c, backends, tau))
        simple = ref.feasible_set_simple(c, backends, tau)
        row = {"fam": nm, "tau": tau, "feas": [], "s": [], "T": [], "ea": [], "F": [], "cost": [], "w": []}
        for n in names:
            b = backends[n]; s = cs.get(n)
            row["feas"].append(s is not None)
            s_ = s if s is not None else (ref.s_min_feasible(c, b, tau) or 256)
            row["s"].append(s_); row["T"].append(T_of(c, b, s_, model)); row["ea"].append(eact(c, b, s_))
            row["F"].append(ref.circuit_fidelity(c, b)); row["cost"].append(ref.cost_usd(c, b, s_)); row["w"].append(b.w)
        row["fid_ok"] = [n in simple for n in names]
        rows.append(row)
    return names, rows

def simulate(policy, names, backends, rows, jobs_idx, arrivals, horizon):
    nb = len(names); P = np.array([backends[n].P for n in names])
    busy_until = np.zeros(nb); busy = np.zeros(nb); eact_tot = np.zeros(nb); njob = np.zeros(nb, int)
    wait = []; turn = []; rejected = 0; rr = 0
    job_energy_parts = []                     # (backend, ea, T) for realised-utilisation attribution
    for t, ji in zip(arrivals, jobs_idx):
        r = rows[ji]
        fe = [k for k in range(nb) if r["feas"][k]]
        if not fe:
            rejected += 1; continue
        if policy == "EQOS_A":
            k = min(fe, key=lambda k: r["ea"][k] + P[k] * r["T"][k])
        elif policy == "EQOS_U":
            def sc(k):
                u_hat = max(0.05, busy[k] / max(t, 1.0)) if t > 0 else 0.5
                return r["ea"][k] + P[k] * r["T"][k] / min(1.0, u_hat)
            k = min(fe, key=sc)
        elif policy == "Cost-first":
            k = min(fe, key=lambda k: r["cost"][k])
        elif policy == "Time-first":            # earliest completion
            k = min(fe, key=lambda k: max(t, busy_until[k]) + r["T"][k])
        elif policy == "Fidelity-first":
            k = max([j for j in range(nb) if r["fid_ok"][j]] or fe, key=lambda k: r["F"][k])
            if not r["feas"][k]:               # frozen fidelity-first uses s_min (may be unmet); keep s
                pass
        elif policy == "RoundRobin-Feasible":
            k = fe[rr % len(fe)]; rr += 1
        elif policy == "MinQueueWait":          # earliest start
            k = min(fe, key=lambda k: max(t, busy_until[k]))
        else:
            raise ValueError(policy)
        start = max(t, busy_until[k]); T = r["T"][k]
        busy_until[k] = start + T; busy[k] += T; eact_tot[k] += r["ea"][k]; njob[k] += 1
        wait.append(start - t); turn.append(start - t + T)
        job_energy_parts.append((k, r["ea"][k], T))
    u_real = busy / horizon
    E_fac_always_on = float((P * horizon).sum() + eact_tot.sum())
    # per-job attributed energy with realised utilisation
    per_job = [ea + P[k] * T / max(u_real[k], 1e-9) for k, ea, T in job_energy_parts]
    # consolidation (planning-level, post-hoc): backends with job share < theta are powered down for the whole horizon
    jobs_done = max(1, int(njob.sum()))
    cons = {}
    for theta in (0.05, 0.20):
        off = [k for k in range(nb) if njob[k] / jobs_done < theta]
        cons[theta] = {"n_off": len(off), "E_fac": float(sum(P[k] * horizon for k in range(nb) if k not in off) + eact_tot.sum())}
    return {"E_fac_always_on": E_fac_always_on, "E_active_total": float(eact_tot.sum()), "u_real": u_real.tolist(),
            "mean_wait_s": float(np.mean(wait)) if wait else 0.0, "p95_turn_s": float(np.percentile(turn, 95)) if turn else 0.0,
            "mean_turn_s": float(np.mean(turn)) if turn else 0.0, "rejected": rejected, "jobs": int(njob.sum()),
            "mean_job_E_realised_util_J": float(np.mean(per_job)) if per_job else 0.0,
            "share_jobs": (njob / jobs_done).tolist(), "consolidation": cons}

POLICIES = ["EQOS_A", "EQOS_U", "Cost-first", "Time-first", "Fidelity-first", "RoundRobin-Feasible", "MinQueueWait"]
NJOBS = 3000; NREP = 20
UTARGETS = (0.05, 0.20, 0.50, 0.80)
C = {}
t0 = time.time()
for model in ("M1_gate_time_only", "M2_trep_tjob"):
    names, rows = precompute(model, HW)
    nI = len(rows)
    # mean service time of the EQOS_A choice (over feasible instances)
    TA = []; k_ct = np.zeros(len(names))
    for r in rows:
        fe = [k for k in range(len(names)) if r["feas"][k]]
        if not fe: continue
        k = min(fe, key=lambda k: r["ea"][k] + HW[names[k]].P * r["T"][k]); TA.append(r["T"][k]); k_ct[k] += 1
    shareA = k_ct / k_ct.sum(); T_by_b = [np.mean([r["T"][k] for r in rows if r["feas"][k]]) for k in range(len(names))]
    # bottleneck backend under EQOS_A: argmax share_k * mean T_k  (busy seconds per job)
    load_per_job = np.array([np.mean([r["T"][k] for r in rows if r["feas"][k] and min([j for j in range(len(names)) if r["feas"][j]], key=lambda j: r["ea"][j] + HW[names[j]].P * r["T"][j]) == k] or [0]) * shareA[k] for k in range(len(names))])
    bott = int(np.argmax(load_per_job))
    C[model] = {"EQOS_A_share_by_backend": dict(zip(names, shareA.tolist())), "mean_service_time_s_by_backend": dict(zip(names, map(float, T_by_b))),
                "bottleneck_backend_under_EQOS_A": names[bott], "bottleneck_load_s_per_job": float(load_per_job[bott]), "levels": {}}
    for ut in UTARGETS:
        lam = ut / load_per_job[bott]               # jobs / s such that bottleneck busy fraction = ut under EQOS_A
        res = {p: [] for p in POLICIES}
        for rep in range(NREP):
            rng = np.random.default_rng(1101 + rep)
            arr = np.cumsum(rng.exponential(1.0 / lam, NJOBS)); horizon = float(arr[-1])
            jidx = rng.integers(0, nI, NJOBS)
            for p in POLICIES:
                res[p].append(simulate(p, names, HW, rows, jidx, arr, horizon))
        agg = {}
        for p in POLICIES:
            def m(key): return float(np.mean([x[key] for x in res[p]]))
            def ci(key):
                v = np.array([x[key] for x in res[p]]); return float(1.96 * v.std(ddof=1) / math.sqrt(len(v)))
            agg[p] = {"E_fac_always_on_J_mean": m("E_fac_always_on"), "E_fac_CI95": ci("E_fac_always_on"),
                      "E_active_J_mean": m("E_active_total"), "mean_job_E_realised_util_J": m("mean_job_E_realised_util_J"),
                      "mean_wait_s": m("mean_wait_s"), "mean_turn_s": m("mean_turn_s"), "p95_turn_s": m("p95_turn_s"), "rejected": m("rejected"),
                      "u_real_by_backend": np.mean([x["u_real"] for x in res[p]], axis=0).tolist(),
                      "share_jobs": np.mean([x["share_jobs"] for x in res[p]], axis=0).tolist(),
                      "consol_theta5_E_fac": float(np.mean([x["consolidation"][0.05]["E_fac"] for x in res[p]])),
                      "consol_theta5_n_off": float(np.mean([x["consolidation"][0.05]["n_off"] for x in res[p]])),
                      "consol_theta20_E_fac": float(np.mean([x["consolidation"][0.20]["E_fac"] for x in res[p]])),
                      "consol_theta20_n_off": float(np.mean([x["consolidation"][0.20]["n_off"] for x in res[p]]))}
        # relative to EQOS_A
        for p in POLICIES:
            agg[p]["E_fac_rel_to_EQOS_A_pct"] = 100 * (agg[p]["E_fac_always_on_J_mean"] / agg["EQOS_A"]["E_fac_always_on_J_mean"] - 1)
            agg[p]["E_active_rel_to_EQOS_A_pct"] = 100 * (agg[p]["E_active_J_mean"] / agg["EQOS_A"]["E_active_J_mean"] - 1)
            agg[p]["job_E_realised_rel_to_EQOS_A_pct"] = 100 * (agg[p]["mean_job_E_realised_util_J"] / agg["EQOS_A"]["mean_job_E_realised_util_J"] - 1)
            agg[p]["consol5_rel_to_EQOS_A_pct"] = 100 * (agg[p]["consol_theta5_E_fac"] / agg["EQOS_A"]["consol_theta5_E_fac"] - 1)
        C[model]["levels"][f"bottleneck_u={ut}"] = {"lambda_jobs_per_s": lam, "horizon_s_mean": float(np.mean([1.0 / lam * NJOBS])), "policies": agg}
        print(model, ut, "lam=%.4g" % lam, "t=%.0fs" % (time.time() - t0), flush=True)
out["C_des"] = C
out["C_config"] = {"NJOBS_per_rep": NJOBS, "NREP": NREP, "arrival_seed_base": 1101, "U_targets_bottleneck_under_EQOS_A": UTARGETS,
                   "M2_TREP_s": TREP, "M2_TJOB_s": TJOB, "backends": BN, "wall_s": time.time() - t0}
save_json("exp06_accounting.json", out)
print("done", time.time() - t0)
