"""EXP-00 part 1: reproduce counts, classify infeasible sets, replay the unrestricted Round-Robin."""
import collections, json, statistics
from common import *

inst = ref.make_instances()
TAUS = ref.TAU_VALUES
out = {}

# ---------- counts ----------------------------------------------------------
def n_prec(backends):
    return sum(1 for _, _, _, tau, c in inst if ref.feasible_set_precision(c, backends, tau))
def n_fid(backends):
    return sum(1 for _, _, _, tau, c in inst if ref.feasible_set_simple(c, backends, tau))

out["raw_instances"] = len(inst)
out["hw_precision_feasible"] = n_prec(HW)
out["hwsim_precision_feasible"] = n_prec(HWSIM)
out["hw_fidelity_feasible"] = n_fid(HW)
out["hwsim_fidelity_feasible"] = n_fid(HWSIM)
out["fidelity_feasible_both_scenarios"] = out["hw_fidelity_feasible"] + out["hwsim_fidelity_feasible"]
out["precision_feasible_both_scenarios"] = out["hw_precision_feasible"] + out["hwsim_precision_feasible"]

# ---------- family x tau tables of the instances that vanish ----------------
def tab(pred):
    t = collections.Counter()
    for _, f, _, tau, c in inst:
        if pred(c, tau): t[(f, tau)] += 1
    return {f"{f}|{tau}": v for (f, tau), v in sorted(t.items())}

out["hw_no_precision_feasible_by_family_tau"] = tab(lambda c, tau: not ref.feasible_set_precision(c, HW, tau))
out["hw_no_fidelity_feasible_by_family_tau"] = tab(lambda c, tau: not ref.feasible_set_simple(c, HW, tau))
# fidelity-feasible somewhere but precision-infeasible everywhere (the "33")
def fid_not_prec(c, tau):
    return bool(ref.feasible_set_simple(c, HW, tau)) and not ref.feasible_set_precision(c, HW, tau)
out["hw_fid_feasible_but_precision_infeasible_by_family_tau"] = tab(fid_not_prec)
out["n_hw_fid_feasible_but_precision_infeasible"] = sum(out["hw_fid_feasible_but_precision_infeasible_by_family_tau"].values())

# detail rows for the "33"
rows33 = []
for fi, f, vi, tau, c in inst:
    if fid_not_prec(c, tau):
        det = {}
        for n, b in HW.items():
            F = ref.circuit_fidelity(c, b)
            sreq = (ref.s_req_estimator(c, b) if c.kind == "estimator" else ref.s_req_deterministic(c, b, tau))
            det[n] = dict(F=round(F, 5), fid_ok=F >= tau, s_req=("inf" if sreq == math.inf else int(sreq)))
        rows33.append(dict(family=f, variant=vi, tau=tau, g1=c.g1, g2=c.g2, m=c.m, kind=c.kind, backends=det))
out["rows_fid_feasible_but_precision_infeasible"] = rows33

# which reason? per backend: fidelity fail vs precision fail among all 157
reasons = collections.Counter()
for fi, f, vi, tau, c in inst:
    if ref.feasible_set_precision(c, HW, tau): continue
    key = []
    for n, b in HW.items():
        F = ref.circuit_fidelity(c, b)
        if F < tau: key.append(f"{n}:fid")
        else: key.append(f"{n}:prec")
    reasons[" ".join(key)] += 1
out["hw_infeasible_reason_signature"] = dict(reasons)

# ---------- replay the old (unrestricted) Round-Robin -----------------------
# old code: cands = sorted(feasible_set_simple) ; s = s_min_feasible or SHOTS_S[0] ; counter incremented always
def old_rr(c, backends, tau, ctr):
    cands = sorted(ref.feasible_set_simple(c, backends, tau))
    if not cands: return None, None
    n = cands[ctr[0] % len(cands)]; ctr[0] += 1
    s = ref.s_min_feasible(c, backends[n], tau) or ref.SHOTS_S[0]
    return n, s

def replay(ordering):
    """ordering: 'all' -> counter advances on every instance with a fidelity-feasible set (A4 order);
       'eqos' -> counter advances only for instances where EQOS has a decision."""
    ctr = [0]; sav = []; viol = []
    for fi, f, vi, tau, c in inst:
        best_n, best_s = ref.eqos_select(c, HW, tau)
        if ordering == "all":
            n2, s2 = old_rr(c, HW, tau, ctr)
        else:
            if best_n is None: continue
            n2, s2 = old_rr(c, HW, tau, ctr)
        if best_n is None or n2 is None: continue
        e_eq = ref.attributed_energy(c, HW[best_n], best_s)
        e_rr = ref.attributed_energy(c, HW[n2], s2)
        sav.append(100 * (e_rr - e_eq) / e_rr)
        need = (ref.s_req_estimator(c, HW[n2]) if c.kind == "estimator" else ref.s_req_deterministic(c, HW[n2], tau))
        prec_ok = need <= max(ref.SHOTS_S)
        if not prec_ok:
            viol.append(dict(family=f, variant=vi, tau=tau, backend=n2, s_used=s2,
                             s_req=("inf" if need == math.inf else int(need)),
                             F=round(ref.circuit_fidelity(c, HW[n2]), 5), sav=round(sav[-1], 3),
                             eqos_backend=best_n))
    return sav, viol

for ordering in ("all", "eqos"):
    sav, viol = replay(ordering)
    out[f"old_unrestricted_RR_{ordering}"] = dict(
        n=len(sav), mean_savings_pct=statistics.mean(sav),
        n_precision_infeasible_selections=len(viol),
        n_negative_savings=sum(1 for s in sav if s < -1e-9),
        min_savings=min(sav), rows=viol)

# fixed RR (reference)
ctr = [0]; sv = []
for fi, f, vi, tau, c in inst:
    bn, bs = ref.eqos_select(c, HW, tau)
    if bn is None: continue
    n2, s2 = ref.round_robin_feasible(c, HW, tau, ctr)
    sv.append(ref.savings_pct(ref.attributed_energy(c, HW[n2], s2), ref.attributed_energy(c, HW[bn], bs)))
out["fixed_RR_mean_savings_pct"] = statistics.mean(sv)
out["fixed_RR_n"] = len(sv)

save_json("exp00_counts.json", out)
print(json.dumps({k: v for k, v in out.items() if not k.startswith("rows") and k not in ("old_unrestricted_RR_all", "old_unrestricted_RR_eqos")}, indent=1))
for k in ("old_unrestricted_RR_all", "old_unrestricted_RR_eqos"):
    d = out[k]
    print(k, {x: d[x] for x in d if x != "rows"})
    for r in d["rows"][:25]: print("   ", r)
