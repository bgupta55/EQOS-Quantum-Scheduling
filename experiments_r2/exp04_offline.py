"""EXP-04 (offline part): re-analysis of the two stored IBM hardware JSONs + 04c profile-realism sensitivity.
NO new hardware jobs are submitted and no credentials are read (the credential block of the Reviewer-2 json is skipped).
"""
import json, math, collections, dataclasses
import numpy as np
from scipy.stats import beta
from common import ref, HW, HWSIM, FAMILIES, save_json, WS, clopper_pearson

out = {}
R1 = json.load(open(WS / "MAJOR_REVISION_JGC" / "ibm_quantum_results.json"))
R2 = json.load(open(WS / "MAJOR_REVISION_JGC" / "Reviewer 2" / "r2_ibm_hardware_results.json"))
SHOTS = 1024

def wilson(p, n=SHOTS, z=1.959964):
    k = round(p * n); ph = k / n
    d = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / d
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / d
    return [c - h, c + h]

def eq4(n1, n2, nm, f1, f2, fs):
    return (f1 ** n1) * (f2 ** n2) * (fs ** nm)

def boot_ci(v, seed=13, B=10000):
    v = np.asarray(v, float); rng = np.random.default_rng(seed)
    b = v[rng.integers(0, len(v), (B, len(v)))].mean(1)
    return [float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))]

def summ(gaps):
    g = np.asarray(gaps, float)
    return {"n": int(len(g)), "mean_signed_pp": float(g.mean()), "sd_pp": float(g.std(ddof=1)) if len(g) > 1 else None,
            "MAE_pp": float(np.abs(g).mean()), "n_conservative(pred<=meas)": int((g <= 0).sum()),
            "bootstrap95_mean": boot_ci(g)}

# ------------------------------------------------------------------ Run 1 (ibm_fez)
ch1 = R1["backend_characterisation"]
f1, f2, fsp_json = ch1["mean_1q_fidelity"], ch1["mean_2q_fidelity"], ch1["mean_spam_fidelity"]   # the json predictions reproduce with device SPAM 0.9809 (NOT the 0.990 in the stored script, line 359)
PROXY1 = {"DJ-3q": "1-P(000) (not a fidelity: any non-zero outcome counted)", "QFT-3q": "1-P(000) (proxy; ideal output is uniform)"}
rows1 = []
for name, e in R1["eq4_model_comparison"].items():
    c = R1["circuits"][name]
    meas = c["measured_fidelity"]
    nm = e["n_meas"]
    r = {"circuit": name, "shots": SHOTS, "measured": meas, "wilson95": wilson(meas),
         "transpiled": {"n1q": c["transpiled_n_1q"], "n2q": c["transpiled_n_2q"], "depth": c["transpiled_depth"]},
         "logical": {"n1q": e["n_1q_logical"], "n2q": e["n_2q_logical"], "m": nm},
         "pred_json(device mean, logical counts, SPAM=0.9809)": e["eq4_prediction"],
         "pred_recomputed_logical": eq4(e["n_1q_logical"], e["n_2q_logical"], nm, f1, f2, fsp_json),
         "pred_device_transpiled(1q counts include virtual rz)": eq4(c["transpiled_n_1q"], c["transpiled_n_2q"], nm, f1, f2, fsp_json),
         "pred_device_transpiled_spam0.990(stored-script-value)": eq4(c["transpiled_n_1q"], c["transpiled_n_2q"], nm, f1, f2, 0.990),
         "pred_profile_SCA_logical": eq4(e["n_1q_logical"], e["n_2q_logical"], nm, 1 - 5e-5, 1 - 8e-3, 1 - 5e-3),
         "pred_profile_SCA_transpiled": eq4(c["transpiled_n_1q"], c["transpiled_n_2q"], nm, 1 - 5e-5, 1 - 8e-3, 1 - 5e-3),
         "proxy_metric_flag": PROXY1.get(name)}
    for k in ("pred_json(device mean, logical counts, SPAM=0.9809)", "pred_recomputed_logical", "pred_device_transpiled(1q counts include virtual rz)",
              "pred_device_transpiled_spam0.990(stored-script-value)", "pred_profile_SCA_logical", "pred_profile_SCA_transpiled"):
        r["gap_pp|" + k] = 100 * (r[k] - meas)
    rows1.append(r)
out["run1_ibm_fez"] = {"timestamp": R1["timestamp"], "rows": rows1, "device_char": ch1}
S1 = {}
for k in ("pred_json(device mean, logical counts, SPAM=0.9809)", "pred_recomputed_logical", "pred_device_transpiled(1q counts include virtual rz)",
          "pred_device_transpiled_spam0.990(stored-script-value)", "pred_profile_SCA_logical", "pred_profile_SCA_transpiled"):
    S1[k] = summ([r["gap_pp|" + k] for r in rows1])
out["run1_summary_all6"] = S1
valid1 = [r for r in rows1 if r["proxy_metric_flag"] is None]
out["run1_summary_valid_metric_only(GHZ3,GHZ5,BV,Grover)"] = {
    k: summ([r["gap_pp|" + k] for r in valid1]) for k in S1}
out["run1_json_reproduction_max_abs_diff"] = float(max(abs(r["pred_recomputed_logical"] - r["pred_json(device mean, logical counts, SPAM=0.9809)"]) for r in rows1))

# ------------------------------------------------------------------ Run 2 (ibm_kingston)
ch2 = R2["backend_characterisation"]
g1, g2, gs = ch2["mean_1q_fidelity"], ch2["mean_2q_fidelity"], ch2["mean_spam_fidelity"]
PROXY2 = {"DJ-3q": "1-P(0000)", "QFT-3q": "1-P(000)", "QAOA-3q": "max-outcome probability (not a fidelity)",
          "VQE-3q": "max-outcome probability (not a fidelity)"}
rows2 = []
for name, e in R2["eq4_model_comparison"].items():
    c = R2["circuits"][name]; meas = c["measured_fidelity"]; nm = e["n_meas"]
    r = {"circuit": name, "measured": meas, "wilson95": wilson(meas), "method": c["fidelity_method"],
         "transpiled": {"n1q": c["transpiled_n_1q"], "n2q": c["transpiled_n_2q"], "depth": c["transpiled_depth"]},
         "logical": {"n1q": e["n_1q_logical"], "n2q": e["n_2q_logical"], "m": nm},
         "pred_json_hw_chars": e["pred_using_hw_chars"],
         "pred_recomputed_hw_logical": eq4(e["n_1q_logical"], e["n_2q_logical"], nm, g1, g2, gs),
         "pred_hw_transpiled": eq4(c["transpiled_n_1q"], c["transpiled_n_2q"], nm, g1, g2, gs),
         "pred_json_SCA": e["pred_SC-A-fast"], "pred_json_TIC": e["pred_TI-C-precise"],
         "pred_SCA_recomputed_logical": eq4(e["n_1q_logical"], e["n_2q_logical"], nm, 1 - 5e-5, 1 - 8e-3, 1 - 5e-3),
         "pred_SCA_transpiled": eq4(c["transpiled_n_1q"], c["transpiled_n_2q"], nm, 1 - 5e-5, 1 - 8e-3, 1 - 5e-3),
         "proxy_metric_flag": PROXY2.get(name)}
    for k in ("pred_json_hw_chars", "pred_recomputed_hw_logical", "pred_hw_transpiled", "pred_json_SCA", "pred_SCA_recomputed_logical", "pred_SCA_transpiled", "pred_json_TIC"):
        r["gap_pp|" + k] = 100 * (r[k] - meas)
    rows2.append(r)
out["run2_ibm_kingston"] = {"timestamp": R2["timestamp"], "rows": rows2,
                            "device_char": {k: v for k, v in ch2.items()}}
keys2 = ("pred_json_hw_chars", "pred_recomputed_hw_logical", "pred_hw_transpiled", "pred_json_SCA", "pred_SCA_recomputed_logical", "pred_SCA_transpiled", "pred_json_TIC")
out["run2_summary_all10"] = {k: summ([r["gap_pp|" + k] for r in rows2]) for k in keys2}
valid2 = [r for r in rows2 if r["proxy_metric_flag"] is None]
out["run2_summary_valid_metric_only(GHZ3,GHZ5,GHZ7,BV,RepCode,Grover)"] = {k: summ([r["gap_pp|" + k] for r in valid2]) for k in keys2}
out["run2_json_reproduction_max_abs_diff_hw"] = float(max(abs(r["pred_recomputed_hw_logical"] - r["pred_json_hw_chars"]) for r in rows2))
out["run2_json_reproduction_max_abs_diff_SCA"] = float(max(abs(r["pred_SCA_recomputed_logical"] - r["pred_json_SCA"]) for r in rows2))

# circuits common to both runs: run-to-run variability
common = {}
for nm_ in R1["circuits"]:
    if nm_ in R2["circuits"]:
        common[nm_] = {"fez": R1["circuits"][nm_]["measured_fidelity"], "kingston": R2["circuits"][nm_]["measured_fidelity"]}
out["common_circuits_fez_vs_kingston"] = common

# pooled SC-A profile over run1(valid) + run2(valid)  (note: different devices, same circuits partly)
pool_valid = [r["gap_pp|pred_profile_SCA_logical"] for r in valid1] + [r["gap_pp|pred_SCA_recomputed_logical"] for r in valid2]
out["pooled_profile_SCA_gap_valid_metric_only(10 circuit-runs)"] = summ(pool_valid)
pool_dev = [r["gap_pp|pred_recomputed_logical"] for r in valid1] + [r["gap_pp|pred_recomputed_hw_logical"] for r in valid2]
out["pooled_device_gap_valid_metric_only(10 circuit-runs)"] = summ(pool_dev)

# ------------------------------------------------------------------ 04a: what a mean vs median looks like on a real Heron snapshot (FakeFez, STALE snapshot; not live)
try:
    from qiskit_ibm_runtime.fake_provider import FakeFez
    be = FakeFez(); tgt = be.target
    def stats(op):
        e = [p.error for q, p in tgt[op].items() if p is not None and p.error is not None]
        return {"n": len(e), "median": float(np.median(e)), "mean": float(np.mean(e)), "max": float(np.max(e)), "p95": float(np.percentile(e, 95))}
    out["04a_FakeFez_snapshot_error_stats"] = {"note": "FakeFez = static calibration snapshot shipped with qiskit-ibm-runtime 0.49.0 (not live ibm_fez). Shows mean-vs-median gap only.",
                                               "cz": stats("cz"), "sx": stats("sx"), "x": stats("x"), "measure": stats("measure")}
except Exception as ex:
    out["04a_FakeFez_snapshot_error_stats"] = {"error": str(ex)}

# ------------------------------------------------------------------ 04c  profile-realism sensitivity (full frozen pipeline)
inst = ref.make_instances()

def scaled(sc_mult, ti_mult, include_sim=False):
    d = {}
    base = HWSIM if include_sim else HW
    for k, v in base.items():
        if k.startswith("SC"): d[k] = dataclasses.replace(v, eps2=min(v.eps2 * sc_mult, 0.999))
        elif k.startswith("TI"): d[k] = dataclasses.replace(v, eps2=min(v.eps2 * ti_mult, 0.999))
        else: d[k] = v
    return d

def run(backends, tag):
    n_inst = len(inst); n_feas = 0; share = collections.Counter(); shots = collections.Counter()
    feas_by_tau = collections.defaultdict(lambda: [0, 0]); cand_sizes = []; fid_sizes = []
    nofeas_by_family = collections.Counter(); sav = collections.defaultdict(list)
    for (_, nm, vi, tau, c) in inst:
        feas_by_tau[tau][1] += 1
        fid_sizes.append(len(ref.feasible_set_simple(c, backends, tau)))
        cs = ref.feasible_set_precision(c, backends, tau)
        cand_sizes.append(len(cs))
        if not cs:
            nofeas_by_family[nm] += 1; continue
        feas_by_tau[tau][0] += 1; n_feas += 1
        E_ = lambda x: ref.attributed_energy(c, backends[x[0]], x[1])
        eq = min(cs, key=E_); e_eq = E_(eq); share[eq[0]] += 1; shots[eq[1]] += 1
        cost = lambda x: ref.cost_usd(c, backends[x[0]], x[1]); wt = lambda x: ref.wall_time_s(c, backends[x[0]])
        fs = max(ref.feasible_set_simple(c, backends, tau), key=lambda q: ref.circuit_fidelity(c, backends[q]))
        s_fs = ref.s_min_feasible(c, backends[fs], tau) or 256
        pol = {"Fidelity-first": (fs, s_fs), "Cost-first": min(cs, key=cost), "Time-first": min(cs, key=wt)}
        for k, v in pol.items():
            e = ref.attributed_energy(c, backends[v[0]], v[1]); sav[k].append(100 * (e - e_eq) / e if e > 0 else 0.0)
    return {"tag": tag, "N_instances": n_inst, "N_feasible": n_feas, "share_no_feasible": 1 - n_feas / n_inst,
            "feasible_by_tau": {str(t): {"feasible": v[0], "total": v[1], "share_infeasible": 1 - v[0] / v[1]} for t, v in sorted(feas_by_tau.items())},
            "mean_n_fidelity_feasible_backends": float(np.mean(fid_sizes)), "mean_n_precision_feasible_candidates": float(np.mean(cand_sizes)),
            "EQOS_backend_share": dict(share), "EQOS_shots": {str(k): v for k, v in shots.items()},
            "no_feasible_by_family": dict(nofeas_by_family),
            **{f"savings_vs_{k}": (float(np.mean(v)) if v else None) for k, v in sav.items()}}

grid = {}
for m in (1, 2, 4, 8):
    grid[f"SC_x{m}|TI_x1|HW"] = run(scaled(m, 1), f"SC eps2 x{m}, TI-C x1, hardware-only")
for m in (1, 10, 34):
    grid[f"SC_x1|TI_x{m}|HW"] = run(scaled(1, m), f"SC x1, TI-C eps2 x{m}, hardware-only")
grid["SC_x4|TI_x34|HW"] = run(scaled(4, 34), "SC x4 and TI-C x34 (paper's discrepancy factors), hardware-only")
for m in (1, 2, 4, 8):
    grid[f"SC_x{m}|TI_x1|HW+SIM"] = run(scaled(m, 1, True), f"SC eps2 x{m}, hardware+sim")
grid["SC_x4|TI_x34|HW+SIM"] = run(scaled(4, 34, True), "SC x4, TI x34, hardware+sim")
out["04c_realism_sensitivity"] = grid

# per-family F at the scaled eps2 (nominal circuits) for the guide's quick expectation
quick = {}
base = {c.name: c for c in ref.CIRCUITS_SUBMITTED}
for m in (1, 2, 4, 8):
    b = scaled(m, 1)
    quick[f"SCx{m}"] = {f: {bn: ref.circuit_fidelity(base[f], b[bn]) for bn in ("SC-A-fast", "SC-B-lowpower", "TI-C-precise")} for f in FAMILIES}
b = scaled(4, 34)
quick["SCx4_TIx34"] = {f: {bn: ref.circuit_fidelity(base[f], b[bn]) for bn in ("SC-A-fast", "SC-B-lowpower", "TI-C-precise")} for f in FAMILIES}
out["04c_nominal_circuit_fidelities"] = quick
# quick expectation in the guide uses eps2=0.032 (4x SC-A) on 2q gates only
out["04c_guide_quick_expectation_check(2q only, eps2=0.032)"] = {f: float((1 - 0.032) ** base[f].g2) for f in FAMILIES}

save_json("exp04_offline.json", out)
print("done")
for k in ("run1_summary_all6", "run2_summary_all10"):
    for kk, v in out[k].items():
        print(k, kk, {a: (round(b, 3) if isinstance(b, float) else b) for a, b in v.items() if a != "bootstrap95_mean"}, [round(x, 2) for x in v["bootstrap95_mean"]])
print("repro", out["run1_json_reproduction_max_abs_diff"], out["run2_json_reproduction_max_abs_diff_hw"], out["run2_json_reproduction_max_abs_diff_SCA"])
for k, v in grid.items():
    print(k, v["N_feasible"], round(100 * v["share_no_feasible"], 2), v["EQOS_backend_share"], v.get("savings_vs_Cost-first"), v.get("savings_vs_Fidelity-first"))
print(json.dumps(out["04a_FakeFez_snapshot_error_stats"], indent=1))

# ------------------------------------------------------------------ addendum: DJ-3q recomputed with the specific correct outcome; IonQ-sim gap
add = {}
dj_top = R1["circuits"]["DJ-3q"]["top5_outcomes"]
dj_specific = max(dj_top.values())        # '011' = 0.9385 is the dominant (correct) balanced-oracle outcome
gaps = [r["gap_pp|pred_json(device mean, logical counts, SPAM=0.9809)"] for r in rows1]
gaps_dj = [(100 * (r["pred_json(device mean, logical counts, SPAM=0.9809)"] - (dj_specific if r["circuit"] == "DJ-3q" else r["measured"]))) for r in rows1]
add["DJ_top_outcome_prob"] = dj_specific; add["DJ_top5"] = dj_top
add["run1_mean_gap_with_DJ_specific_outcome"] = summ(gaps_dj)
IO = json.load(open(WS / "paper-v10_re" / "eqos" / "results" / "ionq_hardware_results.json"))
ig = {c: 100 * (v["forte-1"]["eqos_model_fidelity_forte1"] - v["forte-1"]["measured_fidelity"]) for c, v in IO["results"].items()}
add["ionq_sim_forte1_gaps_pp"] = ig; add["ionq_sim_forte1_summary"] = summ(list(ig.values()))
ia = {c: 100 * (v["aria-1"]["eqos_model_fidelity_aria1"] - v["aria-1"]["measured_fidelity"]) for c, v in IO["results"].items()}
add["ionq_sim_aria1_gaps_pp"] = ia
# any combination that gives -10.7?  mean of fez gaps using transpiled counts on the six, etc. (report only the candidates already computed)
add["candidates_for_-10.7"] = {k: v["mean_signed_pp"] for k, v in S1.items()}
add["candidates_for_-10.7"]["DJ_corrected"] = add["run1_mean_gap_with_DJ_specific_outcome"]["mean_signed_pp"]
out["addendum"] = add
save_json("exp04_offline.json", out)
print(json.dumps(add, indent=1, default=float)[:2500])
