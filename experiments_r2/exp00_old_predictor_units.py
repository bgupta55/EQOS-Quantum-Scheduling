"""EXP-00 part 4: replicate the OLD learned-predictor experiment (paper-v10_re/eqos/src) WITHOUT overwriting its outputs,
to settle the unit of the 'raw predictor error' reported in the manuscript (-2.75 %, SD 6.11 %, median-abs 1.60 %)."""
import sys, json, importlib.util
import numpy as np
from common import *
SRC = WS / "paper-v10_re/eqos/src"
sys.path.insert(0, str(SRC))
spec = importlib.util.spec_from_file_location("lpe", SRC / "learned_predictor_experiment.py")
lpe = importlib.util.module_from_spec(spec); spec.loader.exec_module(lpe)   # main() is guarded -> nothing is written
from energy_model import EnergyModel
from sklearn.linear_model import LinearRegression

model = EnergyModel(); rng = np.random.default_rng(lpe.SEED)
allerr = []; per_b = {}; fam_means = {}
for b in lpe.BACKENDS_HW:
    rows = lpe.make_dataset(model, b, rng); errs = []
    for held in lpe.BENCHMARKS:
        tr = [r for r in rows if r["benchmark"] != held]; te = [r for r in rows if r["benchmark"] == held]
        reg = LinearRegression().fit(np.array([lpe.feat(r) for r in tr]), np.array([r["energy_j"] for r in tr]))
        yt = np.array([r["energy_j"] for r in te]); yp = reg.predict(np.array([lpe.feat(r) for r in te]))
        e = (yp - yt) / yt
        errs.extend(e.tolist()); fam_means.setdefault(held, []).extend(e.tolist())
    per_b[b] = np.array(errs); allerr.extend(errs)
a = np.array(allerr)
out = dict(n=len(a),
           mean_fraction=float(a.mean()), sd_fraction=float(a.std()), median_abs_fraction=float(np.median(np.abs(a))),
           mean_as_percent=float(100 * a.mean()), sd_as_percent=float(100 * a.std()), median_abs_as_percent=float(100 * np.median(np.abs(a))),
           family_mean_fraction={k: float(np.mean(v)) for k, v in fam_means.items()},
           per_backend_mean_fraction={k: float(v.mean()) for k, v in per_b.items()})
stored = json.load(open(SRC / "learned_predictor_results.json"))
r = np.array(stored["raw_errors_pct"])
out["stored_json_raw_errors_pct_mean"] = float(r.mean()); out["stored_json_raw_errors_pct_sd"] = float(r.std())
out["stored_json_raw_errors_pct_median_abs"] = float(np.median(np.abs(r)))
out["stored_json_field_mean_pct"] = stored["mean_pct"]; out["stored_json_field_std_pct"] = stored["std_pct"]
out["stored_json_field_median_abs_pct"] = stored["median_abs_pct"]
out["replication_matches_stored_json"] = bool(np.allclose(np.sort(a), np.sort(r)))
out["share_predictions_negative(err<-1)"] = float((a < -1).mean())
save_json("exp00_old_predictor_units.json", out)
print(json.dumps(out, indent=1))
