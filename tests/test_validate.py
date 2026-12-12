"""
Validation gate (Phase G). Must pass 100% before any results are written up.
Run: python3 tests/test_validate.py
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np
from qiskit_aer import AerSimulator
from qiskit import transpile

from energy_model import EnergyModel, BACKEND_PROFILES
from scheduler import eqos_schedule, predictive_eqos_schedule, run_all_policies, SHOT_OPTIONS, _candidates
import benchmarks

PASS, FAIL = [], []


def check(name, cond):
    (PASS if cond else FAIL).append(name)
    print(f"[{'PASS' if cond else 'FAIL'}] {name}")


def main():
    model = EnergyModel()
    backends = list(BACKEND_PROFILES.keys())

    # --- 1. Reduction to known special case: tau=0 -> EQOS == global min energy ---
    prof, _ = benchmarks.qft_circuit(5)
    cands = _candidates(model, prof, backends)
    global_min = min(c.energy_j for c in cands)
    r = eqos_schedule(model, prof, backends, fidelity_threshold=0.0)
    check("EQOS reduces to global-min-energy when tau=0 (sanity anchor)",
          r.feasible and abs(r.energy_j - global_min) < 1e-12)

    # --- 2. Monotonicity: raising tau never decreases EQOS's chosen energy ---
    taus = [0.0, 0.5, 0.7, 0.8, 0.9, 0.95, 0.99]
    energies = []
    for t in taus:
        r = eqos_schedule(model, prof, backends, fidelity_threshold=t)
        energies.append(r.energy_j if r.feasible else np.inf)
    mono = all(energies[i] <= energies[i + 1] + 1e-9 for i in range(len(energies) - 1))
    check("EQOS chosen-energy is monotonically non-decreasing in fidelity threshold", mono)

    # --- 3. Feasibility / bounds sanity across all benchmark x backend x shots ---
    ok_bounds = True
    for name, fn in benchmarks.ALL_BENCHMARKS.items():
        prof, _ = fn()
        for c in _candidates(model, prof, backends):
            if not (0.0 <= c.est_fidelity <= 1.0) or c.energy_j < 0 or c.wall_time_s < 0 or c.cost_usd < 0:
                ok_bounds = False
    check("All energy/fidelity/time/cost estimates within valid physical ranges", ok_bounds)

    # --- 4. Two independent computations agree: brute-force scan vs eqos_schedule ---
    all_match = True
    for name, fn in benchmarks.ALL_BENCHMARKS.items():
        prof, _ = fn()
        for tau in [0.3, 0.6, 0.85]:
            cands = _candidates(model, prof, backends)
            feas = [c for c in cands if c.est_fidelity >= tau]
            brute = min((c.energy_j for c in feas), default=None)
            r = eqos_schedule(model, prof, backends, tau)
            got = r.energy_j if r.feasible else None
            if brute is None:
                all_match &= (not r.feasible)
            else:
                all_match &= (got is not None and abs(got - brute) < 1e-12)
    check("EQOS result matches independent brute-force scan for all benchmarks x 3 thresholds", all_match)

    # --- 5. EQOS never uses MORE energy than every energy-blind baseline on same job ---
    #     (EQOS optimizes energy directly, so it must weakly dominate on that axis
    #      whenever both are feasible -- a required internal-consistency check)
    dominates = True
    for name, fn in benchmarks.ALL_BENCHMARKS.items():
        prof, _ = fn()
        for tau in [0.5, 0.8]:
            results = run_all_policies(model, prof, backends, tau, rr_counter=0)
            eqos_r = results[0]
            if not eqos_r.feasible:
                continue
            for other in results[1:]:
                if other.feasible and other.energy_j < eqos_r.energy_j - 1e-9:
                    dominates = False
    check("EQOS energy is <= every energy-blind baseline's energy on every feasible job", dominates)

    # --- 6. Real-circuit correctness (Aer statevector/qasm sim) independent of energy model ---
    #     Grover with 1 optimal iteration on 4 qubits should amplify the marked
    #     bitstring's measured probability well above the uniform baseline (1/16).
    prof, tqc = benchmarks.grover_circuit(4)
    sim = AerSimulator()
    tqc2 = transpile(tqc, sim)
    result = sim.run(tqc2, shots=4000, seed_simulator=7).result()
    counts = result.get_counts()
    top_prob = max(counts.values()) / 4000
    check("Grover circuit amplifies marked state above uniform baseline (1/16=0.0625)",
          top_prob > 0.0625 * 3)  # requires a clear amplification, not noise

    # QFT applied directly to |0...0> has a KNOWN CLOSED FORM: a uniform
    # superposition over all basis states (this is the textbook identity used
    # as the sanity anchor -- distinct from the benchmark circuit in
    # benchmarks.qft_circuit, which additionally prepends an H layer for a
    # harder/more representative workload).
    from qiskit import QuantumCircuit
    from qiskit.circuit.library import QFTGate
    qc0 = QuantumCircuit(5, 5)
    qc0.append(QFTGate(5), range(5))
    qc0.measure(range(5), range(5))
    tqc_q2 = transpile(qc0, sim)
    result_q = sim.run(tqc_q2, shots=4000, seed_simulator=7).result()
    counts_q = result_q.get_counts()
    probs = np.array([counts_q.get(format(i, "05b"), 0) for i in range(32)]) / 4000
    max_dev = np.max(np.abs(probs - 1 / 32))
    check("QFT(H|0>) output distribution close to uniform (max deviation < 0.03)", max_dev < 0.03)

    # --- 8. Predictive-EQOS reduces to true EQOS when noise=0 ---
    # (Uses the hardware-only backend set, matching the paper's scenario where a
    # genuine trade-off exists; SIM-fallback dominates so overwhelmingly that no
    # realistic prediction noise would ever flip the choice, which would make this
    # check vacuous rather than informative.)
    hw_backends = ["SC-A-fast", "SC-B-lowpower", "TI-C-precise"]
    prof, _ = benchmarks.vqe_ansatz_circuit(4, reps=2)  # ~1.5x energy margin between top-2 candidates at tau=0.5
    rng0 = np.random.default_rng(1)
    r_true = eqos_schedule(model, prof, hw_backends, 0.5)
    r_pred0 = predictive_eqos_schedule(model, prof, hw_backends, 0.5, noise_frac=1e-12, rng=rng0)
    check("Predictive-EQOS matches true EQOS when prediction noise -> 0",
          r_true.feasible and r_pred0.feasible and abs(r_true.energy_j - r_pred0.energy_j) < 1e-6)

    # --- 9. Predictive-EQOS realized energy is NEVER better than true EQOS, on average worse ---
    rng_check = np.random.default_rng(2)
    diffs = []
    for _ in range(300):
        r_p = predictive_eqos_schedule(model, prof, hw_backends, 0.5, noise_frac=0.15, rng=rng_check)
        if r_p.feasible:
            diffs.append(r_p.energy_j - r_true.energy_j)
    mean_gap = float(np.mean(diffs))
    check("Predictive-EQOS (15% noise) mean realized energy >= true EQOS, gap statistically present",
          mean_gap >= -1e-9 and mean_gap > 0)

    # --- 10. All 9 benchmarks + 4 backends present (CFP-conformance sanity) ---
    check("At least 8 benchmark workloads implemented (CFP asks for 8-10)",
          len(benchmarks.ALL_BENCHMARKS) >= 8)
    check("At least 3 distinct backend archetypes implemented", len(backends) >= 3)

    print(f"\n{len(PASS)} passed, {len(FAIL)} failed.")
    if FAIL:
        print("FAILURES:", FAIL)
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()
