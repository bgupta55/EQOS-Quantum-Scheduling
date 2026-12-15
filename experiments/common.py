"""Common helpers for the experiments in experiments/.

The reference model is the frozen pipeline ``src/run_all_experiments.py`` (imported unchanged via
importlib, so every number can be traced to that file).

Paths (all relative to the repository root, so the scripts run from a fresh clone):
    WS / REPO   repository root
    FROZEN      results/frozen_pipeline/   outputs of src/run_all_experiments.py (read-only inputs here)
    DATA        data/                      raw hardware results used by the offline re-analyses
    LEGACY      data/legacy/               earlier predictor sources, read only by the audit scripts
    RES         where THIS run writes its outputs. Default: results/rerun/ (git-ignored), so that a rerun
                never overwrites the stored files in results/experiments/. Override with the
                environment variable EQOS_RESULTS_DIR.
"""
import importlib.util
import json
import math
import os
import random
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
WS = REPO                                   # name kept for the scripts that import WS
FROZEN = REPO / "results" / "frozen_pipeline"
PUBLISHED = REPO / "results" / "experiments"
DATA = REPO / "data"
LEGACY = DATA / "legacy"
RES = Path(os.environ.get("EQOS_RESULTS_DIR", REPO / "results" / "rerun"))
RES.mkdir(parents=True, exist_ok=True)

REF_PATH = REPO / "src" / "run_all_experiments.py"


def load_ref():
    if not REF_PATH.exists():
        raise FileNotFoundError(f"Cannot locate frozen reference pipeline at {REF_PATH}")
    spec = importlib.util.spec_from_file_location("ref_model", REF_PATH)
    m = importlib.util.module_from_spec(spec)
    sys.modules["ref_model"] = m
    spec.loader.exec_module(m)               # defines functions; main() is guarded
    return m


ref = load_ref()

FAMILIES = [c.name for c in ref.ALL_CIRCUITS]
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
