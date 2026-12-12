"""EXP-07  Trade-offs (07a), Balanced weights (07b), Pareto (07c), energy-aware baselines (07d).

Frozen model (pending_v5), feasible set = ref.feasible_set_precision (fidelity + frozen precision rule, S={256,512,1024}).
Turnaround: frozen definition  T_total = w_b + (g1 t1 + g2 t2 + m tr)  (per-shot active time, NOT multiplied by s)  -> 'turn_frozen'
            sensitivity       T_total = w_b + s * (per-shot active time)                                          -> 'turn_s'
Scenarios: hardware-only (3 QPUs; N=3143) and Config B (5 QPUs: SC-A, SC-B, TI-C, SC-D, SC-E; the supplementary 'decorrelated' set).
Statistics: per-family means -> cluster bootstrap (11 families, 10,000 resamples, seed 13).
"""
import math, json, collections, itertools, time
import numpy as np
from common import ref, HW, FAMILIES, save_json, cluster_bootstrap_ci

inst = ref.make_instances()
BCFG = {k: v for k, v in ref.BACKENDS_SUBMITTED.items() if k in ("SC-A-fast", "SC-B-lowpower", "TI-C-precise", "SC-D-ecocost", "SC-E-fastwait")}
out = {}

def objs(c, backends, name, s):
    b = backends[name]
    return dict(E=ref.attributed_energy(c, b, s), cost=ref.cost_usd(c, b, s), tf=ref.wall_time_s(c, b),
                ts=b.w + s * ref.active_time_s(c, b), F=ref.circuit_fidelity(c, b), P=b.P)

def minmax(vals):
    lo, hi = min(vals), max(vals); return [(v - lo) / (hi - lo + 1e-30) for v in vals]

def pareto_mask(M):
    M = np.asarray(M, float); keep = np.ones(len(M), bool)
    for i in range(len(M)):
        dominated = np.all(M <= M[i], axis=1) & np.any(M < M[i], axis=1)
        keep[i] = not dominated.any()
    return keep

def select_all(c, backends, tau, rr_ctr):
    cs = ref.feasible_set_precision(c, backends, tau)
    if not cs:
        return None
    O = [objs(c, backends, n, s) for n, s in cs]
    E = [o["E"] for o in O]; cost = [o["cost"] for o in O]; tf = [o["tf"] for o in O]; F = [o["F"] for o in O]
    sel = {}
    sel["EQOS"] = int(np.argmin(E))
    fs = max(ref.feasible_set_simple(c, backends, tau), key=lambda n: ref.circuit_fidelity(c, backends[n]))
    sfs = ref.s_min_feasible(c, backends[fs], tau) or 256
    extra = {"Fidelity-first": (fs, sfs)}                       # frozen fidelity-first may be outside precision-feasible set
    sel["Cost-first"] = int(np.argmin(cost)); sel["Time-first"] = int(np.argmin(tf))
    sel["MinQueueWait"] = int(np.argmin([backends[n].w for n, s in cs]))
    nc, nt = minmax(cost), minmax(tf)
    sel["Balanced"] = int(np.argmin([(1 / 3) * (1 - F[i]) + (1 / 3) * nc[i] + (1 / 3) * nt[i] for i in range(len(cs))]))
    srt = sorted(range(len(cs)), key=lambda i: cs[i][0]); sel["RoundRobin-Feasible"] = srt[rr_ctr[0] % len(srt)]; rr_ctr[0] += 1
    ne = minmax(E)
    sel["WS-E(1/3,1/3,1/3)"] = int(np.argmin([(1 / 3) * ne[i] + (1 / 3) * nc[i] + (1 / 3) * nt[i] for i in range(len(cs))]))
    sel["EDP"] = int(np.argmin([E[i] * tf[i] for i in range(len(cs))]))
    sel["Min-Power"] = int(np.argmin([O[i]["P"] for i in range(len(cs))]))
    return cs, O, sel, extra

def run_scenario(backends, label):
    rr = [0]; rows = []
    for (_, nm, vi, tau, c) in inst:
        r = select_all(c, backends, tau, rr)
        if r is None: continue
        cs, O, sel, extra = r
        pf = pareto_mask([[o["E"], o["cost"], o["tf"]] for o in O])
        pf2 = pareto_mask([[o["E"], o["cost"], o["ts"]] for o in O])
        eq = O[sel["EQOS"]]
        row = {"fam": nm, "tau": tau, "ncand": len(cs), "n_pareto": int(pf.sum()), "pol": {}}
        for p, i in sel.items():
            o = O[i]
            row["pol"][p] = {"name": cs[i][0], "s": cs[i][1], "E": o["E"], "cost": o["cost"], "tf": o["tf"], "ts": o["ts"],
                             "margin": o["F"] - tau, "pareto": bool(pf[i]), "pareto_ts": bool(pf2[i])}
        fn, fsn = extra["Fidelity-first"]; b = backends[fn]
        o = objs(c, backends, fn, fsn)
        row["pol"]["Fidelity-first"] = {"name": fn, "s": fsn, "E": o["E"], "cost": o["cost"], "tf": o["tf"], "ts": o["ts"], "margin": o["F"] - tau, "pareto": None, "pareto_ts": None}
        rows.append(row)
    return rows

def pooled(rows, pol, key, rel_to_eqos=False):
    fam = collections.defaultdict(list)
    for r in rows:
        v = r["pol"][pol][key]
        if rel_to_eqos:
            e = r["pol"]["EQOS"][key]
            v = 100 * (v - e) / abs(e) if abs(e) > 1e-30 else 0.0
        fam[r["fam"]].append(v)
    fm = [np.mean(fam[f]) for f in FAMILIES if f in fam]
    allv = [x for f in fam.values() for x in f]
    return {"pooled_mean": float(np.mean(allv)), "family_mean": float(np.mean(fm)), "CI95_family_bootstrap": list(map(float, cluster_bootstrap_ci(fm)))}

POLS = ["EQOS", "Fidelity-first", "Cost-first", "Time-first", "Balanced", "MinQueueWait", "RoundRobin-Feasible", "WS-E(1/3,1/3,1/3)", "EDP", "Min-Power"]

def table(rows):
    T = {}
    for p in POLS:
        T[p] = {}
        for key, lab in (("E", "energy_J"), ("cost", "cost_usd"), ("tf", "turn_frozen_s"), ("ts", "turn_s_scaled_s"), ("margin", "fidelity_margin")):
            T[p][lab] = pooled(rows, p, key)
        # relative to EQOS (per-instance % change, pooled)
        T[p]["energy_rel_to_EQOS_pct"] = pooled(rows, p, "E", True)
        T[p]["cost_rel_to_EQOS_pct"] = pooled(rows, p, "cost", True)
        T[p]["turn_frozen_rel_to_EQOS_pct"] = pooled(rows, p, "tf", True)
        T[p]["turn_s_rel_to_EQOS_pct"] = pooled(rows, p, "ts", True)
        # EQOS savings vs this policy: 100*(E_p - E_eqos)/E_p  (frozen definition)
        fam = collections.defaultdict(list)
        for r in rows:
            e = r["pol"][p]["E"]; q = r["pol"]["EQOS"]["E"]; fam[r["fam"]].append(100 * (e - q) / e if e > 0 else 0.0)
        fm = [np.mean(fam[f]) for f in FAMILIES if f in fam]
        T[p]["EQOS_savings_vs_policy_pct"] = {"pooled_mean": float(np.mean([x for v in fam.values() for x in v])), "family_mean": float(np.mean(fm)),
                                               "CI95_family_bootstrap": list(map(float, cluster_bootstrap_ci(fm)))}
        T[p]["share_choice_equal_to_EQOS_pct"] = 100 * float(np.mean([r["pol"][p]["name"] == r["pol"]["EQOS"]["name"] for r in rows]))
        pr = [r["pol"][p]["pareto"] for r in rows if r["pol"][p]["pareto"] is not None]
        T[p]["share_choice_pareto_optimal_pct_(E,cost,turn_frozen)"] = 100 * float(np.mean(pr)) if pr else None
        pr = [r["pol"][p]["pareto_ts"] for r in rows if r["pol"][p]["pareto_ts"] is not None]
        T[p]["share_choice_pareto_optimal_pct_(E,cost,turn_s)"] = 100 * float(np.mean(pr)) if pr else None
        T[p]["backend_distribution"] = dict(collections.Counter(r["pol"][p]["name"] for r in rows))
    return T

res = {}
for lab, bk in (("hw_only_3QPU", HW), ("configB_5QPU", BCFG)):
    rows = run_scenario(bk, lab)
    res[lab] = {"N": len(rows), "table": table(rows),
                "pareto": {"mean_n_candidates": float(np.mean([r["ncand"] for r in rows])),
                           "mean_n_pareto_front": float(np.mean([r["n_pareto"] for r in rows])),
                           "share_instances_front_size_1": 100 * float(np.mean([r["n_pareto"] == 1 for r in rows])),
                           "share_instances_all_candidates_pareto": 100 * float(np.mean([r["n_pareto"] == r["ncand"] for r in rows]))}}
    if lab == "hw_only_3QPU":
        hw_rows = rows
    else:
        b_rows = rows
out["07a_07c_07d"] = res

# ------------------------------------------------------------------ why Balanced == Cost-first (and Time-first == MinQueueWait)
why = {}
for lab, rows in (("hw", hw_rows), ("configB", b_rows)):
    why[lab] = {
        "share_Balanced==Cost-first": 100 * float(np.mean([r["pol"]["Balanced"]["name"] == r["pol"]["Cost-first"]["name"] for r in rows])),
        "share_Time-first==MinQueueWait": 100 * float(np.mean([r["pol"]["Time-first"]["name"] == r["pol"]["MinQueueWait"]["name"] for r in rows])),
        "share_Cost-first==Time-first": 100 * float(np.mean([r["pol"]["Cost-first"]["name"] == r["pol"]["Time-first"]["name"] for r in rows])),
        "share_Balanced==Time-first": 100 * float(np.mean([r["pol"]["Balanced"]["name"] == r["pol"]["Time-first"]["name"] for r in rows])),
        "share_Cost-first==EQOS": 100 * float(np.mean([r["pol"]["Cost-first"]["name"] == r["pol"]["EQOS"]["name"] for r in rows])),
        "share_Time-first==EQOS": 100 * float(np.mean([r["pol"]["Time-first"]["name"] == r["pol"]["EQOS"]["name"] for r in rows])),
        "balanced_vs_cost_first_pairs_when_differ": {f"{a}->{b}": v for (a, b), v in collections.Counter((r["pol"]["Cost-first"]["name"], r["pol"]["Balanced"]["name"]) for r in rows if r["pol"]["Balanced"]["name"] != r["pol"]["Cost-first"]["name"]).items()},
        "n_candidates_distribution": dict(collections.Counter(r["ncand"] for r in rows)),
    }
# cost / time / fidelity orderings of the 3 hardware backends for nominal circuits (analytic reason)
why["hw_backend_orderings"] = {
    "cost_per_shot": {n: b.c for n, b in HW.items()}, "queue_wait_s": {n: b.w for n, b in HW.items()}, "idle_power_W": {n: b.P for n, b in HW.items()},
    "note": "SC-B has the lowest cost/shot, the lowest wait AND the lowest idle power of the three QPUs -> min cost = min wait = min energy for most circuits",
}
out["07b_why_balanced_equals_cost_first"] = why

# ------------------------------------------------------------------ 07b: Balanced weights sweep (simplex step 0.1 -> 66 points)
def balanced_sweep(backends, label, f_minmax=False):
    pts = [(i / 10, j / 10, (10 - i - j) / 10) for i in range(11) for j in range(11 - i)]
    assert len(pts) == 66
    pre = []
    for (_, nm, vi, tau, c) in inst:
        cs = ref.feasible_set_precision(c, backends, tau)
        if not cs: continue
        O = [objs(c, backends, n, s) for n, s in cs]
        E = np.array([o["E"] for o in O]); F = np.array([o["F"] for o in O])
        Fn = np.array(minmax(list(1 - F))) if f_minmax else (1 - F)
        pre.append((nm, E, Fn, np.array(minmax([o["cost"] for o in O])), np.array(minmax([o["tf"] for o in O]))))
    res = []
    for (wa, wc, wt) in pts:
        fam = collections.defaultdict(list); agree_eqos = []
        for (nm, E, Fn, nc, nt) in pre:
            sc = wa * Fn + wc * nc + wt * nt
            # numerical tie-break: first index (same as frozen argmin over list order)
            k = int(np.argmin(sc)); e_b = E[k]; e_q = E.min()
            fam[nm].append(100 * (e_b - e_q) / e_b if e_b > 0 else 0.0); agree_eqos.append(k == int(np.argmin(E)))
        fm = [np.mean(fam[f]) for f in FAMILIES if f in fam]
        res.append({"w_acc": wa, "w_cost": wc, "w_time": wt, "EQOS_savings_vs_Balanced_pooled_pct": float(np.mean([x for v in fam.values() for x in v])),
                    "family_mean_pct": float(np.mean(fm)), "share_balanced_equals_EQOS_pct": 100 * float(np.mean(agree_eqos))})
    v = np.array([r["EQOS_savings_vs_Balanced_pooled_pct"] for r in res])
    return {"label": label, "n_points": len(res), "min": float(v.min()), "p25": float(np.percentile(v, 25)), "median": float(np.median(v)), "p75": float(np.percentile(v, 75)), "max": float(v.max()),
            "default_(1/3,1/3,1/3)_not_on_grid_value": None, "points": res}

out["07b_balanced_sweep_hw_rawF"] = balanced_sweep(HW, "hardware-only, (1-F) raw (as coded in frozen Balanced)")
out["07b_balanced_sweep_hw_minmaxF"] = balanced_sweep(HW, "hardware-only, (1-F) min-max normalised per instance (guide formula)", True)
out["07b_balanced_sweep_configB_rawF"] = balanced_sweep(BCFG, "config B, raw (1-F)")

# ------------------------------------------------------------------ 07d: WS-E weight sweep and EQOS-C
def wse_sweep(backends):
    pts = [(i / 10, j / 10, (10 - i - j) / 10) for i in range(11) for j in range(11 - i)]
    pre = []
    for (_, nm, vi, tau, c) in inst:
        cs = ref.feasible_set_precision(c, backends, tau)
        if not cs: continue
        O = [objs(c, backends, n, s) for n, s in cs]
        pre.append((nm, np.array([o["E"] for o in O]), np.array(minmax([o["E"] for o in O])), np.array(minmax([o["cost"] for o in O])), np.array(minmax([o["tf"] for o in O])),
                    np.array([o["cost"] for o in O]), np.array([o["tf"] for o in O])))
    out_ = []
    for (we, wc, wt) in pts:
        fam = collections.defaultdict(list); pen_c = []; pen_t = []
        for (nm, E, ne, nc, nt, cost, tf) in pre:
            k = int(np.argmin(we * ne + wc * nc + wt * nt)); q = int(np.argmin(E))
            fam[nm].append(100 * (E[k] - E[q]) / E[k] if E[k] > 0 else 0.0)
            pen_c.append(100 * (cost[q] - cost[k]) / cost[k]); pen_t.append(100 * (tf[q] - tf[k]) / tf[k])
        fm = [np.mean(fam[f]) for f in FAMILIES if f in fam]
        out_.append({"w_e": we, "w_c": wc, "w_t": wt, "EQOS_savings_pct": float(np.mean(fm)), "EQOS_cost_penalty_vs_WSE_pct": float(np.mean(pen_c)), "EQOS_turn_penalty_vs_WSE_pct": float(np.mean(pen_t))})
    v = np.array([r["EQOS_savings_pct"] for r in out_])
    return {"n_points": len(out_), "min": float(v.min()), "median": float(np.median(v)), "max": float(v.max()), "points": out_}
out["07d_WS-E_sweep_hw"] = wse_sweep(HW)
out["07d_WS-E_sweep_configB"] = wse_sweep(BCFG)

def eqos_c(backends, label):
    res = {}
    pre = []
    for (_, nm, vi, tau, c) in inst:
        cs = ref.feasible_set_precision(c, backends, tau)
        if not cs: continue
        O = [objs(c, backends, n, s) for n, s in cs]
        pre.append((nm, np.array([o["E"] for o in O]), np.array([o["cost"] for o in O]), np.array([o["tf"] for o in O])))
    for beta in (1.0, 1.1, 1.25, 1.5, 2.0, 5.0, math.inf):
        for dlt in (1.0, 1.25, 1.5, 2.0, 5.0, math.inf):
            fam = collections.defaultdict(list); infeas = 0; fcost = []; ftime = []
            for (nm, E, cost, tf) in pre:
                ok = (cost <= beta * cost.min() + 1e-15) & (tf <= dlt * tf.min() + 1e-15)
                if not ok.any():
                    infeas += 1; continue
                k = int(np.where(ok)[0][np.argmin(E[ok])]); q = int(np.argmin(E))
                fam[nm].append(100 * (E[k] / E[q] - 1)); fcost.append(100 * (cost[k] / cost[q] - 1)); ftime.append(100 * (tf[k] / tf[q] - 1))
            fm = [np.mean(fam[f]) for f in FAMILIES if f in fam]
            res[f"B={beta}xmin_cost,D={dlt}xmin_turn"] = {"energy_price_vs_EQOS_pct_family_mean": float(np.mean(fm)) if fm else None,
                    "infeasible_share_pct": 100 * infeas / len(pre), "cost_change_vs_EQOS_pct": float(np.mean(fcost)) if fcost else None,
                    "turn_change_vs_EQOS_pct": float(np.mean(ftime)) if ftime else None}
    return res
out["07d_EQOS-C_hw"] = eqos_c(HW, "hw")
out["07d_EQOS-C_configB"] = eqos_c(BCFG, "configB")

out["07d_ListEnergy"] = {"implemented": False,
    "reason": "The single-job adaptation of an energy-aware list heuristic (Nesmachnow et al. 2013) is not uniquely defined from the dev guide; any such adaptation collapses to either energy-first ranking (= EQOS) or a weighted/EDP-type choice (= WS-E / EDP, both implemented). The paper itself was not available offline, so no claim about its exact rule is made. Needs user decision."}

save_json("exp07_tradeoffs.json", out)
for lab in ("hw_only_3QPU", "configB_5QPU"):
    print("=====", lab, res[lab]["N"], res[lab]["pareto"])
    for p, t in res[lab]["table"].items():
        print(p.ljust(20), "E %.2f cost %.4f tf %.2f ts %.2f margin %.3f" % (t["energy_J"]["pooled_mean"], t["cost_usd"]["pooled_mean"], t["turn_frozen_s"]["pooled_mean"], t["turn_s_scaled_s"]["pooled_mean"], t["fidelity_margin"]["pooled_mean"]),
              "| sav %.3f [%.3f,%.3f] fam" % (t["EQOS_savings_vs_policy_pct"]["pooled_mean"], *t["EQOS_savings_vs_policy_pct"]["CI95_family_bootstrap"]),
              "| dE %.2f%% dC %.2f%% dT %.2f%%" % (t["energy_rel_to_EQOS_pct"]["pooled_mean"], t["cost_rel_to_EQOS_pct"]["pooled_mean"], t["turn_frozen_rel_to_EQOS_pct"]["pooled_mean"]),
              "| =EQOS %.1f%% pareto %s" % (t["share_choice_equal_to_EQOS_pct"], t["share_choice_pareto_optimal_pct_(E,cost,turn_frozen)"]))
print(json.dumps(why, indent=0)[:2500])
for k in ("07b_balanced_sweep_hw_rawF", "07b_balanced_sweep_hw_minmaxF", "07b_balanced_sweep_configB_rawF"):
    d = out[k]; print(k, {x: d[x] for x in ("min", "p25", "median", "p75", "max")})
print({k: out["07d_WS-E_sweep_hw"][k] for k in ("min", "median", "max")}, {k: out["07d_WS-E_sweep_configB"][k] for k in ("min", "median", "max")})
