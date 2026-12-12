"""EXP-00 part 2: reconstruct the old §8.5 number, Property-1 on all policies, independent differential test."""
import csv, json, statistics, math, collections
import numpy as np
from common import *

inst = ref.make_instances()
out = {}

# ---------------- B. reconstruct the −0.083 % ---------------------------------
raw = collections.defaultdict(list)
with open(WS / "MAJOR_REVISION_JGC/pending_v5/results_v5/a7_lofo_errors_raw.csv") as f:
    for r in csv.DictReader(f):
        raw[r["family"]].append(float(r["rel_error_pct"]))
allv = np.array([x for v in raw.values() for x in v])
fam_mean = {k: float(np.mean(v)) for k, v in raw.items()}
fm = np.array([fam_mean[k] for k in FAMILIES])
out["B_rows_in_csv"] = int(len(allv))
out["B_family_row_counts"] = {k: len(raw[k]) for k in FAMILIES}
out["B_family_means_pct"] = fam_mean
out["B_mean_of_family_means"] = float(fm.mean())
out["B_sd_of_family_means"] = float(fm.std(ddof=1))
out["B_sd_over_sqrt11_of_family_means"] = float(fm.std(ddof=1) / math.sqrt(11))
out["B_pooled_row_mean"] = float(allv.mean())
out["B_pooled_row_sd"] = float(allv.std(ddof=1))
out["B_pooled_row_median_abs"] = float(np.median(np.abs(allv)))
out["B_pooled_row_SD_over_sqrt_n"] = float(allv.std(ddof=1) / math.sqrt(len(allv)))
out["B_reported_bootstrap_CI"] = [-0.4864, 1.0283]
out["B_reported_CI_halfwidth"] = (1.0283 + 0.4864) / 2
out["B_n_negative_families"] = int((fm < 0).sum())
# is the vector a regret? regret must be >= 0
out["B_any_negative_values_in_raw_vector"] = bool((allv < 0).any())
out["B_share_negative_rows"] = float((allv < 0).mean())
# how many rows would exist without the feasibility filters
hw = ["SC-A-fast", "SC-B-lowpower", "TI-C-precise"]
n_all = len(inst) * 3
n_fid = sum(1 for _, _, _, tau, c in inst for b in hw if ref.circuit_fidelity(c, HW[b]) >= tau)
n_prec = sum(1 for _, _, _, tau, c in inst for b in hw
             if ref.circuit_fidelity(c, HW[b]) >= tau and ref.s_min_feasible(c, HW[b], tau) is not None)
out["B_rows_no_filter(3300x3)"] = n_all
out["B_rows_fidelity_filter"] = n_fid
out["B_rows_fidelity_and_precision_filter"] = n_prec
# replay generator exactly as run_a7 does and compare with csv
rng = random.Random(ref.NOISE_SEED)
rep = collections.defaultdict(list)
for fi, f, vi, tau, c in inst:
    for bn in hw:
        b = HW[bn]
        if ref.circuit_fidelity(c, b) < tau: continue
        s = ref.s_min_feasible(c, b, tau)
        if s is None: continue
        e = ref.attributed_energy(c, b, s)
        noise = rng.gauss(0, 0.20)
        ep = e * max(0.05, 1 + noise)
        rep[f].append(round(100 * (ep - e) / e, 5))
same = all(len(rep[k]) == len(raw[k]) and np.allclose(rep[k], raw[k], atol=1e-5) for k in FAMILIES)
out["B_replay_matches_csv"] = bool(same)
# the "regret" interpretation: the sample is Gaussian-noise relative error, nothing to do with decisions
out["B_theory_median_abs_of_N(0,0.2)_pct"] = float(100 * 0.2 * 0.6744897501960817)
# what the old learned-predictor file reported (different model, July 2026)
lp = WS / "paper-v10_re/eqos/src/learned_predictor_results.json"
out["B_old_learned_predictor_results_exists"] = lp.exists()
save_json("exp00_reconstruct_8_5.json", out)
print(json.dumps(out, indent=1))
