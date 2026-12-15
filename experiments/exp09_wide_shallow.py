"""EXP-09: wide-shallow circuits with a calibrated simulator-feasibility/energy model.
QPU side  : frozen reference model (src/run_all_experiments.py) fed with Qiskit-transpiled counts on the FakeFez heavy-hex map.
Simulator : T_sim from Aer timings measured on this machine (exp09_calibrate.py), power = P_node (350 W default; 250-400 W band).
"""
import json, math, collections, dataclasses, itertools
import numpy as np
from common import ref, HW, HWSIM, save_json, RES, PUBLISHED
from exp09_circuits import *

_cal = RES / "exp09_calibration.json"
CAL = json.load(open(_cal if _cal.exists() else PUBLISHED / "exp09_calibration.json"))
TAUS = [0.5, 0.7, 0.85]
NODE_MEM_GB, NODES_MAX = 256, 64
SIMB = HWSIM["SIM-fallback"]

def loglog(x, y):
    lx, ly = np.log(x), np.log(y); A = np.vstack([lx, np.ones_like(lx)]).T
    (b, a), *_ = np.linalg.lstsq(A, ly, rcond=None); r2 = 1 - ((ly - A @ np.array([b, a])) ** 2).sum() / ((ly - ly.mean()) ** 2).sum()
    return float(b), float(np.exp(a)), float(r2)

# --- calibrated simulator laws (from Aer timings on this machine) ----------------------------
sv = [r for r in CAL["statevector"] if r["n"] >= 18]
ALPHA_SV = float(np.exp(np.mean(np.log([r["T_aer_s"] / (r["gates"] * 2.0 ** r["n"]) for r in sv]))))     # geometric mean, slope fixed at 1 (measured slope 0.90, R2 0.996)
st = CAL["stabilizer"]
P_ST, A_ST, R2_ST = loglog([r["n"] for r in st], [max(r["T_aer_s"], 1e-6) for r in st])                 # T = A n^p
ms = CAL["mps"]
P_MPS, A_MPS, R2_MPS = loglog([r["g1"] + r["g2"] for r in ms], [r["T_aer_s"] for r in ms])               # T = A gates^p  (chi <= 4 in the calibration set)
LAWS = {"alpha_sv": ALPHA_SV, "stabilizer": {"p": P_ST, "A": A_ST, "R2": R2_ST}, "mps": {"p": P_MPS, "A": A_MPS, "R2": R2_MPS}}

def sim_model(method, n, g_sim, speed=1.0, P_node=350.0):
    """returns (feasible, T_s, nodes, E_J)."""
    if method == "stabilizer":
        T = A_ST * n ** P_ST; nodes = 1
    elif method == "mps":
        T = A_MPS * g_sim ** P_MPS; nodes = 1
    else:
        mem = 16 * 2.0 ** n / 2 ** 30; nodes = max(1, math.ceil(mem / NODE_MEM_GB))
        if nodes > NODES_MAX: return False, math.inf, nodes, math.inf
        T = ALPHA_SV * g_sim * 2.0 ** n / nodes          # ideal strong scaling assumed (optimistic for the simulator)
    T = T / speed
    return True, T, nodes, nodes * P_node * T

def evaluate(c_hw, c_sim, kind, method, n, tau, P_node=350.0, speed=1.0, frozen_sim=False):
    """candidates -> EQOS + baselines. c_hw: ref.Circuit with heavy-hex counts. c_sim: gate count for simulator."""
    cands = []
    for bn, b in HW.items():
        F = ref.circuit_fidelity(c_hw, b)
        if F < tau: continue
        s = ref.s_min_feasible(c_hw, b, tau)
        if s is None: continue
        cands.append(dict(b=bn, s=s, F=F, E=ref.attributed_energy(c_hw, b, s), cost=ref.cost_usd(c_hw, b, s), T=ref.wall_time_s(c_hw, b)))
    s_sim = ref.s_min_feasible(c_hw, SIMB, tau)
    if frozen_sim:
        cands.append(dict(b="SIM-fallback", s=s_sim, F=1.0, E=ref.attributed_energy(c_hw, SIMB, s_sim), cost=ref.cost_usd(c_hw, SIMB, s_sim), T=ref.wall_time_s(c_hw, SIMB)))
        sim_ok, Tsim, nodes, Esim = True, ref.active_time_s(c_hw, SIMB), 1, ref.attributed_energy(c_hw, SIMB, s_sim)
    else:
        sim_ok, Tsim, nodes, Esim = sim_model(method, n, c_sim, speed, P_node)
        if sim_ok:
            cands.append(dict(b="SIM-fallback", s=s_sim, F=1.0, E=Esim, cost=ref.cost_usd(c_hw, SIMB, s_sim), T=SIMB.w + Tsim))
    qpu = [x for x in cands if x["b"] != "SIM-fallback"]
    res = {"n_cand": len(cands), "n_qpu_feasible": len(qpu), "sim_feasible": bool(sim_ok), "T_sim_s": Tsim if sim_ok else None, "sim_nodes": nodes, "E_sim_J": Esim if sim_ok else None,
           "E_qpu_best_J": min((x["E"] for x in qpu), default=None), "best_qpu": (min(qpu, key=lambda x: x["E"])["b"] if qpu else None)}
    if not cands:
        res["eqos"] = None; return res, cands
    eq = min(cands, key=lambda x: x["E"]); res["eqos"] = eq["b"]; res["E_eqos_J"] = eq["E"]
    pol = {"Fidelity-first": max(cands, key=lambda x: (x["F"], -x["E"])), "Cost-first": min(cands, key=lambda x: x["cost"]), "Time-first": min(cands, key=lambda x: x["T"])}
    for k, v in pol.items():
        res[f"choice_{k}"] = v["b"]; res[f"sav_{k}"] = 100 * (v["E"] - eq["E"]) / v["E"] if v["E"] > 0 else 0.0
    return res, cands

def build_cases(opt):
    cases = []
    for fam, (bld, sizes, kind, method) in SUITE.items():
        for n in sizes:
            qc = bld(n)
            tc = compile_heavyhex(qc, opt); ch = counts(tc)
            ts = compile_all2all(qc, opt); cs = counts(ts)
            nq = qc.num_qubits
            cases.append(dict(fam=fam, n=n, n_q=nq, kind=kind, method=method, hw=ch, sim=cs))
    return cases

def run_suite(cases, g1_mode="all", **kw):
    rows = []
    for cs in cases:
        g1 = cs["hw"]["g1"] if g1_mode == "all" else cs["hw"]["g1_phys"]
        c = ref.Circuit(f'{cs["fam"]}-{cs["n"]}', cs["n_q"], g1, cs["hw"]["g2"], cs["hw"]["m"], cs["kind"])
        gsim = cs["sim"]["g1"] + cs["sim"]["g2"]
        for tau in TAUS:
            r, _ = evaluate(c, gsim, cs["kind"], cs["method"], cs["n_q"], tau, **kw)
            F = {bn: ref.circuit_fidelity(c, b) for bn, b in HW.items()}
            r.update(dict(fam=cs["fam"], n=cs["n"], n_q=cs["n_q"], tau=tau, kind=cs["kind"], method=cs["method"], g1=g1, g2=cs["hw"]["g2"], m=cs["hw"]["m"], depth=cs["hw"]["depth"],
                          g_sim=gsim, F=F))
            rows.append(r)
    return rows

def summarize(rows):
    n = len(rows); feas = [r for r in rows if r.get("eqos")]
    not_sim = [r for r in feas if r["eqos"] != "SIM-fallback"]
    out = {"n_decisions": n, "n_with_candidate": len(feas), "n_no_candidate": n - len(feas), "eqos_share": dict(collections.Counter(r["eqos"] for r in feas)),
           "share_sim_not_selected": len(not_sim) / max(1, len(feas)), "n_sim_not_selected": len(not_sim),
           "n_sim_infeasible": sum(1 for r in rows if not r["sim_feasible"])}
    out["by_family_eqos"] = {f: dict(collections.Counter(r["eqos"] for r in feas if r["fam"] == f)) for f in SUITE}
    for k in ("Fidelity-first", "Cost-first", "Time-first"):
        v = [r[f"sav_{k}"] for r in feas]; out[f"mean_savings_vs_{k}_all"] = float(np.mean(v)) if v else None
        v2 = [r[f"sav_{k}"] for r in not_sim]; out[f"mean_savings_vs_{k}_when_sim_not_selected"] = float(np.mean(v2)) if v2 else None
        out[f"baseline_picks_{k}"] = dict(collections.Counter(r[f"choice_{k}"] for r in feas))
    return out

def crossover(fam, bld, kind, method, sizes, opt=1, P_node=350.0, speed=1.0, g1_mode="all"):
    """smallest n where best feasible-QPU energy < simulator energy (and, separately, ignoring QPU fidelity)."""
    res = {}
    for tau in TAUS:
        n_e = None; n_f = None; table = []
        for n in sizes:
            qc = bld(n); ch = counts(compile_heavyhex(qc, opt)); cs = counts(compile_all2all(qc, opt)); nq = qc.num_qubits
            g1 = ch["g1"] if g1_mode == "all" else ch["g1_phys"]
            c = ref.Circuit("x", nq, g1, ch["g2"], ch["m"], kind)
            ok, T, nodes, E = sim_model(method, nq, cs["g1"] + cs["g2"], speed, P_node)
            # best QPU energy ignoring fidelity (min over QPUs of E at the shots needed to meet precision where possible else 256)
            e_any = []
            for bn, b in HW.items():
                s = ref.s_min_feasible(c, b, tau) or 256
                e_any.append((ref.attributed_energy(c, b, s), bn, ref.circuit_fidelity(c, b)))
            e_best_any = min(e_any)
            e_feas = [(e, bn, F) for (e, bn, F) in e_any if F >= tau and ref.s_min_feasible(c, HW[bn], tau) is not None]
            e_best_feas = min(e_feas) if e_feas else None
            table.append({"n": nq, "sim_ok": ok, "T_sim": T if ok else None, "nodes": nodes, "E_sim": E if ok else None, "E_qpu_any": e_best_any[0], "qpu_any": e_best_any[1],
                          "E_qpu_feas": e_best_feas[0] if e_best_feas else None, "qpu_feas": e_best_feas[1] if e_best_feas else None, "F_best": max(x[2] for x in e_any)})
            if n_e is None and (not ok or e_best_any[0] < E): n_e = nq
            if n_f is None and e_best_feas and (not ok or e_best_feas[0] < E): n_f = nq
        res[str(tau)] = {"n_star_energy_ignoring_fidelity": n_e, "n_star_with_fidelity_feasible_QPU": n_f, "table": table}
    return res

if __name__ == "__main__":
    out = {"laws": LAWS, "machine_note": CAL["machine"], "assumptions": {"node_mem_gb": NODE_MEM_GB, "nodes_max": NODES_MAX, "P_node_W_default": 350.0, "P_node_band": [250, 400],
           "strong_scaling": "ideal (T/nodes), optimistic for simulator", "alpha_sv_extrapolation": "calibrated n<=28 on one 24 GB node; applied to n<=40 (x4096 extrapolation)",
           "sim_time_independent_of_shots": True, "sim_qubit_limit": "statevector nodes>64 => infeasible (n>40)"}}
    # --- main suite
    cases1 = build_cases(1); cases3 = build_cases(3)
    out["circuits_opt1"] = [{k: v for k, v in c.items() if k != "sim"} | {"sim_g": c["sim"]["g1"] + c["sim"]["g2"], "hw_ops": c["hw"]["ops"]} for c in cases1]
    main = run_suite(cases1); out["main_rows"] = main; out["main_summary"] = summarize(main)
    frozen = run_suite(cases1, frozen_sim=True); out["frozen_sim_summary"] = summarize(frozen)
    # --- sensitivities
    sens = {}
    sens["opt3"] = summarize(run_suite(cases3))
    sens["g1_phys_only(no virtual rz)"] = summarize(run_suite(cases1, g1_mode="phys"))
    for P in (250.0, 400.0): sens[f"P_node_{int(P)}W"] = summarize(run_suite(cases1, P_node=P))
    for sp in (0.1, 10.0): sens[f"sim_speed_x{sp}"] = summarize(run_suite(cases1, speed=sp))
    out["sensitivity_summary"] = sens
    # --- crossover (dense statevector family, plus the others)
    even = list(range(10, 41, 2))
    xo = {"QAOA-3reg_statevector": {"default": crossover("QAOA-3reg", qaoa_3reg, "estimator", "statevector", even)}}
    for P in (250.0, 400.0): xo["QAOA-3reg_statevector"][f"P{int(P)}"] = crossover("QAOA-3reg", qaoa_3reg, "estimator", "statevector", even, P_node=P)
    for sp in (0.1, 10.0): xo["QAOA-3reg_statevector"][f"speed_x{sp}"] = crossover("QAOA-3reg", qaoa_3reg, "estimator", "statevector", even, speed=sp)
    xo["QAOA-3reg_statevector"]["opt3"] = crossover("QAOA-3reg", qaoa_3reg, "estimator", "statevector", even, opt=3)
    for fam, (bld, sizes, kind, method) in SUITE.items():
        if fam == "QAOA-3reg": continue
        xo[fam] = {"default": crossover(fam, bld, kind, method, sizes)}
    # dense circuit forced onto statevector for the other estimator families (what-if: no MPS available)
    xo["HEA_forced_statevector"] = {"default": crossover("VQE-HEA", vqe_hea, "estimator", "statevector", list(range(10, 41, 2)))}
    out["crossover"] = xo
    save_json("exp09_wide_shallow.json", out)
    ms_ = out["main_summary"]; print(json.dumps({k: v for k, v in ms_.items()}, indent=1, default=float)[:3500])
    print("frozen-sim:", json.dumps(out["frozen_sim_summary"]["eqos_share"]))
    for k, v in sens.items(): print(k, v["eqos_share"], round(100 * v["share_sim_not_selected"], 1), "% not sim")
    for fam, d in xo.items():
        for key, t in d.items():
            print(fam, key, {tau: (t[tau]["n_star_energy_ignoring_fidelity"], t[tau]["n_star_with_fidelity_feasible_QPU"]) for tau in t})
