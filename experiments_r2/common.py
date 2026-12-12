"""Common helpers for the r2_v2 experiments.

The *reference model* is the frozen pipeline MAJOR_REVISION_JGC/pending_v5/run_all_experiments.py
(imported unchanged via importlib, so every number can be traced to that file).
Nothing in the manuscript or in pending_v5 is modified.
"""
import importlib.util, json, math, os, sys, random
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
WS = HERE.parents[2]                      # .../23_FGCS
REF_PATH = WS / "MAJOR_REVISION_JGC" / "pending_v5" / "run_all_experiments.py"
RES = HERE / "results"
RES.mkdir(exist_ok=True)

def load_ref():
    spec = importlib.util.spec_from_file_location("ref_model", REF_PATH)
    m = importlib.util.module_from_spec(spec)
    sys.modules["ref_model"] = m
    spec.loader.exec_module(m)           # defines functions; main() is guarded
    return m

ref = load_ref()

FAMILIES = [c.name for c in ref.CIRCUITS_SUBMITTED]
HW = ref.BACKENDS_HW
HWSIM = ref.BACKENDS_A

def save_json(name, obj):
    with open(RES / name, "w") as f:
        json.dump(obj, f, indent=2, default=lambda o: o.item() if hasattr(o, "item") else str(o))

# ---------------- statistics --------------------------------------------------
def cluster_bootstrap_ci(per_family_values, n_boot=10_000, seed=13, alpha=0.05):
    rng = np.random.default_rng(seed)
    v = np.asarray(per_family_values, float)
    idx = rng.integers(0, len(v), size=(n_boot, len(v)))
    boots = v[idx].mean(axis=1)
    return tuple(np.percentile(boots, [100 * alpha / 2, 100 * (1 - alpha / 2)]))

def clopper_pearson(k, n, alpha=0.05):
    from scipy.stats import beta
    lo = 0.0 if k == 0 else beta.ppf(alpha / 2, k, n - k + 1)
    hi = 1.0 if k == n else beta.ppf(1 - alpha / 2, k + 1, n - k)
    return float(lo), float(hi)
