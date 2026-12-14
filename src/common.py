"""
Common helpers and frozen reference loader for EQOS experiments.

This module provides self-contained loading of the frozen reference pipeline
(run_all_experiments.py) without relying on external workspace paths.
"""
import importlib.util
import json
import math
import os
import sys
import random
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
RES = HERE.parent / "results"
RES.mkdir(exist_ok=True)

# Look for run_all_experiments.py in the same folder or standard locations
REF_PATH = HERE / "run_all_experiments.py"
if not REF_PATH.exists():
    REF_PATH = HERE.parent / "src" / "run_all_experiments.py"


def load_ref():
    if not REF_PATH.exists():
        raise FileNotFoundError(f"Cannot locate frozen reference pipeline at {REF_PATH}")
    spec = importlib.util.spec_from_file_location("ref_model", REF_PATH)
    m = importlib.util.module_from_spec(spec)
    sys.modules["ref_model"] = m
    spec.loader.exec_module(m)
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
