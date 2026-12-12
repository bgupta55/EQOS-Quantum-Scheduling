"""EXP-05  Shot / precision model  (05a, 05b, 05c, 05e).  05d (Aer) is in exp05d_aer.py.

Everything is computed with the frozen reference model (pending_v5/run_all_experiments.py) via common.ref.
"""
import math, random, collections, json
import numpy as np
from common import ref, HW, HWSIM, FAMILIES, save_json, cluster_bootstrap_ci, clopper_pearson

S3 = [256, 512, 1024]
S6 = [256, 512, 1024, 2048, 4096, 8192]
out = {}

# ---------------------------------------------------------------- 05a
a = {}
a["eq7_vacuity"] = {"(1-0.5)^256": 0.5 ** 256, "below_1e-70": bool(0.5 ** 256 < 1e-70)}
s_star = math.ceil((1 / 0.05) ** 2)
a["eq8_s_star"] = s_star
a["eq8_grid_snap_S3"] = min(s for s in S3 if s >= s_star)
a["eq8_escalation_ratio_vs_256_continuous"] = s_star / 256
a["eq8_escalation_ratio_vs_256_on_grid"] = a["eq8_grid_snap_S3"] / 256

# Table 5 (shotescalation) energies at s=256 and s=400, for non-jittered estimator circuits, ON EACH backend
tab = {}
for c in ref.CIRCUITS_SUBMITTED:
    if c.kind != "estimator":
        continue
    tab[c.name] = {}
    for bn, b in ref.BACKENDS_SUBMITTED.items():
        if bn in ("SC-D-ecocost", "SC-E-fastwait"):
            continue
        tab[c.name][bn] = {
            "F": ref.circuit_fidelity(c, b),
            "E_256_J": ref.attributed_energy(c, b, 256),
            "E_400_J": ref.attributed_energy(c, b, 400),
            "E_512_J": ref.attributed_energy(c, b, 512),
            "s_req_frozen_code": ref.s_req_estimator(c, b),
            "s_min_grid_S3": ref.s_min_feasible(c, b, 0.5),
        }
a["table_shotescalation_recomputed"] = tab

# the "66.7 %" statistic  - recompute from the frozen code (jittered instances, hardware backends, 3 tau)
inst = ref.make_instances()
est = [(fi, nm, vi, tau, c) for (fi, nm, vi, tau, c) in inst if c.kind == "estimator"]
tot = gt256 = feas = 0
by_b = collections.Counter(); by_b_tot = collections.Counter()
for (_, nm, vi, tau, c) in est:
    for bn, b in HW.items():
        tot += 1; by_b_tot[bn] += 1
        smin = ref.s_min_feasible(c, b, tau)
        F = ref.circuit_fidelity(c, b)
        if F >= tau and smin is not None:
            feas += 1
            if smin > 256:
                gt256 += 1; by_b[bn] += 1
a["share_s_gt_256_estimator_frozen"] = {
    "n_backend_tau_variant_combos": tot, "n_feasible": feas, "n_feasible_with_s_gt_256": gt256,
    "share_of_feasible": gt256 / feas, "share_of_all_combos": gt256 / tot,
    "per_backend_gt256": dict(by_b), "per_backend_total": dict(by_b_tot)}
# alternatives that give 2/3: fraction of (backend) combos fidelity-feasible
cnt = collections.Counter()
for (_, nm, vi, tau, c) in est:
    for bn, b in HW.items():
        F = ref.circuit_fidelity(c, b)
        cnt[(bn, "F>=tau")] += (F >= tau)
        cnt[(bn, "s_req>256")] += (ref.s_req_estimator(c, b) > 256)
a["estimator_counts"] = {f"{k[0]}|{k[1]}": v for k, v in cnt.items()}
out["05a"] = a

# ---------------------------------------------------------------- 05b : new precision functions
def shots_estimator(F, sigma_pop=1.0, delta=0.05):
    return math.ceil((sigma_pop / (delta * F)) ** 2)

def shots_identify(p_c, p_w, z=2.326):
    d = p_c - p_w
    if d <= 0:
        return math.inf
    return math.ceil(z ** 2 * (p_c + p_w - d ** 2) / d ** 2)

def pcpw_white(F, n):
    return F + (1 - F) / 2 ** n, (1 - F) / 2 ** n

def pcpw_kappa(F, n, kappa):
    """kappa = share of the failure mass (1-F) that sits on the single most likely wrong string"""
    return F + (1 - F) * (1 - kappa) / 2 ** n, (1 - F) * kappa

b_examples = {F: shots_estimator(F) for F in (0.9, 0.7, 0.5, 0.3)}
out["05b_examples_guide"] = b_examples                  # guide says 494, 817, 1600, 4445
out["05b_guide_check_F0.05_n20"] = shots_identify(*pcpw_white(0.05, 20))

def feas(c, b, tau, s_grid, rule="white", delta=0.05, sigma_pop=1.0, kappa=0.1):
    """single feasibility function -> (s_min or None, reason).  reason in {'', 'fidelity', 'precision'}"""
    F = ref.circuit_fidelity(c, b)
    if F < tau:
        return None, "fidelity"
    if c.kind == "estimator":
        need = shots_estimator(F, sigma_pop, delta)
    elif rule == "white":
        need = shots_identify(*pcpw_white(F, c.n_q))
    elif rule == "kappa":
        need = shots_identify(*pcpw_kappa(F, c.n_q, kappa))
    elif rule == "worst":
        need = shots_identify(*pcpw_kappa(F, c.n_q, 1.0))
    elif rule == "frozen_cert":
        need = ref.s_req_deterministic(c, b, tau)
    else:
        raise ValueError(rule)
    for s in s_grid:
        if s >= need:
            return s, ""
    return None, "precision"

# deterministic benchmarks: s needed by every rule, only fidelity-feasible rows
rows = []
by_rule = {}
for rule in ("white", "kappa", "worst", "frozen_cert"):
    need_list = []
    for (_, nm, vi, tau, c) in inst:
        if c.kind != "deterministic":
            continue
        for bn, b in HW.items():
            F = ref.circuit_fidelity(c, b)
            if F < tau:
                continue
            if rule == "frozen_cert":
                need = ref.s_req_deterministic(c, b, tau)
            elif rule == "white":
                need = shots_identify(*pcpw_white(F, c.n_q))
            elif rule == "kappa":
                need = shots_identify(*pcpw_kappa(F, c.n_q, 0.1))
            else:
                need = shots_identify(*pcpw_kappa(F, c.n_q, 1.0))
            need_list.append((nm, bn, tau, need))
    needs = np.array([x[3] for x in need_list], float)
    fin = needs[np.isfinite(needs)]
    by_rule[rule] = {
        "n_fidelity_feasible_rows": len(needs),
        "max_need": float(fin.max()) if len(fin) else None,
        "median_need": float(np.median(fin)),
        "share_need_le_256": float((needs <= 256).mean()),
        "share_need_le_1024": float((needs <= 1024).mean()),
        "share_need_le_8192": float((needs <= 8192).mean()),
        "share_infinite": float(np.isinf(needs).mean()),
        "per_family_max_need": {f: float(max([x[3] for x in need_list if x[0] == f and np.isfinite(x[3])] or [0])) for f in FAMILIES if f not in ref.ESTIMATOR_FAMILIES}}
out["05b_deterministic_need"] = by_rule

# ---------------------------------------------------------------- 05c : unified feasibility with reasons
def reason_table(backends, s_grid, rule, label):
    cnt = collections.Counter(); per_inst_any = 0; N = 0
    for (_, nm, vi, tau, c) in inst:
        N += 1
        ok_any = False
        for bn, b in backends.items():
            s, r = feas(c, b, tau, s_grid, rule)
            cnt[r or "feasible"] += 1
            ok_any |= (s is not None)
        per_inst_any += ok_any
    return {"label": label, "n_instances": N, "n_instances_with_feasible_candidate": per_inst_any,
            "candidate_level_counts": dict(cnt)}

rt = {}
rt["HW|S3|frozen_cert(est: frozen)"] = reason_table(HW, S3, "frozen_cert", "hardware-only, S3, deterministic = frozen certification rule")
rt["HWSIM|S3|frozen_cert"] = reason_table(HWSIM, S3, "frozen_cert", "hw+sim, S3, frozen rule")
rt["HW|S3|white"] = reason_table(HW, S3, "white", "hardware-only, S3, shots_identify white-noise")
rt["HW|S6|white"] = reason_table(HW, S6, "white", "hardware-only, S6, shots_identify white-noise")
rt["HW|S6|kappa0.1"] = reason_table(HW, S6, "kappa", "hardware-only, S6, 10 % of failure mass on one wrong string")
rt["HW|S6|worst"] = reason_table(HW, S6, "worst", "hardware-only, S6, all failure mass on one wrong string")
rt["HW|S6|frozen_cert"] = reason_table(HW, S6, "frozen_cert", "hardware-only, S6, frozen cert. rule")
out["05c_reason_tables"] = rt

# the frozen precision-infeasible hw-only drops (157 instances) classified by reason
frozen_drop = collections.Counter()
for (_, nm, vi, tau, c) in inst:
    fs = ref.feasible_set_precision(c, HW, tau)
    if fs:
        continue
    reasons = [feas(c, b, tau, S3, "frozen_cert")[1] for b in HW.values()]
    key = "all-fidelity" if all(r == "fidelity" for r in reasons) else "some-precision(" + ",".join(sorted(set(reasons))) + ")"
    frozen_drop[(nm, tau, key)] += 1
out["05c_frozen_hw_drops_by_reason"] = {f"{k[0]}|tau={k[1]}|{k[2]}": v for k, v in frozen_drop.items()}

# ---------------------------------------------------------------- 05e impact  + pipeline v3 headline recompute
def energy(c, b, s): return ref.attributed_energy(c, b, s)

def cand_list(c, backends, tau, s_grid, rule, fixed_est=None):
    res = []
    for bn, b in backends.items():
        if fixed_est is not None and c.kind == "estimator":
            F = ref.circuit_fidelity(c, b)
            if F < tau: continue
            s = fixed_est
            res.append((bn, s))
            continue
        s, r = feas(c, b, tau, s_grid, rule)
        if s is not None:
            res.append((bn, s))
    return res

# 05e: estimator circuits only
imp = {"n": 0, "choice_changed_vs_fixed512": 0, "choice_changed_vs_frozen": 0, "feasible_set_shrinks": 0,
       "mean_energy_ratio_new_vs_fixed512": [], "examples": []}
ch = collections.Counter()
for (_, nm, vi, tau, c) in est:
    cs_new = cand_list(c, HW, tau, S6, "white")
    cs_fix = cand_list(c, HW, tau, S6, "white", fixed_est=512)
    cs_old = ref.feasible_set_precision(c, HW, tau)
    if not cs_new or not cs_fix:
        continue
    imp["n"] += 1
    bn_new = min(cs_new, key=lambda x: energy(c, HW[x[0]], x[1]))
    bn_fix = min(cs_fix, key=lambda x: energy(c, HW[x[0]], x[1]))
    bn_old = min(cs_old, key=lambda x: energy(c, HW[x[0]], x[1])) if cs_old else None
    if bn_new[0] != bn_fix[0]:
        imp["choice_changed_vs_fixed512"] += 1
        ch[(nm, tau, bn_fix[0], bn_new[0])] += 1
        if len(imp["examples"]) < 3 and c == next(cc for (_, n2, v2, t2, cc) in est if n2 == nm and v2 == vi and t2 == tau):
            imp["examples"].append({"family": nm, "tau": tau, "variant": vi, "fixed512_choice": bn_fix,
                "fixed512_E_J": energy(c, HW[bn_fix[0]], 512), "s_star_choice": bn_new,
                "s_star_E_J": energy(c, HW[bn_new[0]], bn_new[1]),
                "candidates_new": [(n, s, energy(c, HW[n], s)) for n, s in cs_new],
                "candidates_fixed": [(n, s, energy(c, HW[n], s)) for n, s in cs_fix]})
    if bn_old is None or bn_new[0] != bn_old[0]:
        imp["choice_changed_vs_frozen"] += 1
    if len(cs_new) < len(cs_fix):
        imp["feasible_set_shrinks"] += 1
    imp["mean_energy_ratio_new_vs_fixed512"].append(energy(c, HW[bn_new[0]], bn_new[1]) / energy(c, HW[bn_fix[0]], bn_fix[1]))
imp["mean_energy_ratio_new_vs_fixed512"] = float(np.mean(imp["mean_energy_ratio_new_vs_fixed512"]))
imp["changes_by_family_tau"] = {f"{k[0]}|tau={k[1]}|{k[2]}->{k[3]}": v for k, v in ch.items()}
out["05e_impact"] = imp

# new-pipeline (v3-precision) headline savings, hardware-only & hw+sim
def policies(c, backends, tau, s_grid, rule):
    cs = cand_list(c, backends, tau, s_grid, rule)
    if not cs: return None
    E = lambda x: energy(c, backends[x[0]], x[1])
    F = lambda x: ref.circuit_fidelity(c, backends[x[0]])
    cost = lambda x: ref.cost_usd(c, backends[x[0]], x[1])
    wt = lambda x: ref.wall_time_s(c, backends[x[0]])
    eq = min(cs, key=E)
    sel = {"EQOS": eq,
           "Fidelity-first": max(cs, key=F),
           "Cost-first": min(cs, key=cost),
           "Time-first": min(cs, key=wt),
           "MinQueueWait": min(cs, key=lambda x: backends[x[0]].w)}
    # balanced energy-blind (copy of frozen definition)
    mnc, mxc = min(map(cost, cs)), max(map(cost, cs)); mnt, mxt = min(map(wt, cs)), max(map(wt, cs))
    sel["Balanced"] = min(cs, key=lambda x: (1/3)*(1-F(x)) + (1/3)*(cost(x)-mnc)/(mxc-mnc+1e-30) + (1/3)*(wt(x)-mnt)/(mxt-mnt+1e-30))
    return cs, {k: (v, E(v)) for k, v in sel.items()}

def headline(backends, s_grid, rule):
    sav = collections.defaultdict(list); rr_counter = [0]; rr_sav = []; N = 0
    ch_share = collections.Counter(); sh = collections.Counter()
    for (_, nm, vi, tau, c) in inst:
        r = policies(c, backends, tau, s_grid, rule)
        if r is None: continue
        cs, sel = r; N += 1
        e_eq = sel["EQOS"][1]
        ch_share[sel["EQOS"][0][0]] += 1; sh[sel["EQOS"][0][1]] += 1
        for k, (v, e) in sel.items():
            if k != "EQOS": sav[k].append(100 * (e - e_eq) / e if e > 0 else 0.0)
        cs_sorted = sorted(cs, key=lambda x: x[0]); pick = cs_sorted[rr_counter[0] % len(cs_sorted)]; rr_counter[0] += 1
        e = energy(c, backends[pick[0]], pick[1]); rr_sav.append(100 * (e - e_eq) / e if e > 0 else 0.0)
    res = {"N": N, "EQOS_backend_share": dict(ch_share), "EQOS_shot_share": {str(k): v for k, v in sh.items()}}
    for k, v in sav.items(): res[f"savings_vs_{k}_mean_pct"] = float(np.mean(v))
    res["savings_vs_RoundRobin-Feasible_mean_pct"] = float(np.mean(rr_sav))
    return res

hl = {}
hl["frozen_pipeline_HW_S3_frozen_cert"] = headline(HW, S3, "frozen_cert")
hl["v3_HW_S6_white"] = headline(HW, S6, "white")
hl["v3_HWSIM_S6_white"] = headline(HWSIM, S6, "white")
hl["v3_HW_S6_kappa0.1"] = headline(HW, S6, "kappa")
hl["v3_HW_S6_worst"] = headline(HW, S6, "worst")
hl["frozen_pipeline_HWSIM_S3_frozen_cert"] = headline(HWSIM, S3, "frozen_cert")
out["05e_headline_recompute"] = hl

save_json("exp05_precision.json", out)
print(json.dumps({k: out[k] for k in ("05a", "05b_examples_guide", "05b_guide_check_F0.05_n20")}, indent=1, default=str)[:3500])
print(json.dumps(out["05b_deterministic_need"], indent=1)[:3000])
print(json.dumps(out["05c_reason_tables"], indent=1))
print(json.dumps(out["05c_frozen_hw_drops_by_reason"], indent=1))
print(json.dumps({k: v for k, v in out["05e_impact"].items() if k != "examples"}, indent=1))
print(json.dumps(out["05e_headline_recompute"], indent=1))
