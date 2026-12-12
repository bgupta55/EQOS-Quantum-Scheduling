"""
scheduler_latency_experiment.py
================================
Genuine, cheaply-reproducible measurement of EQOS/Predictive-EQOS's own
decision latency (Algorithm 1) as the candidate machine pool scales.

This directly supports Section 5 ("System Integration and Scheduler
Overhead") of the paper. It answers a narrow but honest question: how
long does the score-filter-select decision itself take, independent of
any deployed middleware, network calls, or queueing overhead (none of
which this paper attempts to measure)?

Method: replicate the paper's four real backend profiles (with small
+/-5% jitter on idle power) up to N candidate machines, and time
`N_REPS=200` repetitions of the full Algorithm-1 decision (score every
(machine, shot) pair, filter by fidelity >= 0.7, pick lowest energy)
using the SAME energy_model.EnergyModel.estimate() call used throughout
the rest of the paper -- no shortcuts or approximations for this
benchmark.
"""
import sys, os, json, time, dataclasses
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
import numpy as np
from energy_model import EnergyModel, CircuitProfile, BACKEND_PROFILES

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results")
SHOT_OPTIONS = [256, 1024, 4096]
N_REPS = 200
FIDELITY_THRESHOLD = 0.7
CANDIDATE_POOL_SIZES = [3, 4, 10, 50, 100, 500]


def make_candidate_pool(n_backends, seed=0):
    base_backends = list(BACKEND_PROFILES.values())
    rng = np.random.default_rng(seed)
    pool = []
    for i in range(n_backends):
        b = base_backends[i % len(base_backends)]
        jitter = 1 + rng.normal(0, 0.05)
        pool.append(dataclasses.replace(b, name=f"{b.name}-{i}", idle_power_w=b.idle_power_w * jitter))
    return pool


def main():
    circ = CircuitProfile("QFT-5q", 5, 37, 47, 26, 5)
    results = {}
    for n_backends in CANDIDATE_POOL_SIZES:
        pool = make_candidate_pool(n_backends)
        model = EnergyModel(profiles={b.name: b for b in pool})
        names = [b.name for b in pool]

        t0 = time.perf_counter()
        for _ in range(N_REPS):
            cands = [model.estimate(circ, bn, s) for bn in names for s in SHOT_OPTIONS]
            feas = [c for c in cands if c.est_fidelity >= FIDELITY_THRESHOLD]
            if feas:
                min(feas, key=lambda c: c.energy_j)
        t1 = time.perf_counter()

        per_decision_ms = (t1 - t0) / N_REPS * 1000
        n_pairs = n_backends * len(SHOT_OPTIONS)
        results[n_backends] = dict(n_pairs=n_pairs, mean_decision_ms=per_decision_ms)
        print(f"{n_backends:4d} candidate machines x {len(SHOT_OPTIONS)} shot options "
              f"= {n_pairs:5d} (machine,shot) pairs -> {per_decision_ms:.4f} ms/decision")

    os.makedirs(RESULTS_DIR, exist_ok=True)
    with open(os.path.join(RESULTS_DIR, "scheduler_latency_results.json"), "w") as f:
        json.dump(results, f, indent=2)


if __name__ == "__main__":
    main()
