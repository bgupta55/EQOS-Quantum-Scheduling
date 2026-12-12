"""EXP-05d  Validate the estimator variance model sigma_est = sigma_pop/(F sqrt(s)) with Qiskit Aer.

Method (see dev_guide EXP-05d):
  * two estimator-like circuits (VQE-like 4q, QAOA-like 6q), transpiled to {rz, sx, x, cx} at optimization_level=0
  * noise: local depolarizing per gate (Aer) with average-gate-error eps (1q: p=2*eps, 2q: p=4*eps/3), symmetric readout flip eps_r
  * observable: Z-parity of the measured qubits (VQE: Z0Z1Z2Z3; QAOA: Z0Z1)
  * R=300 independent batches of s shots for s in {256..8192}; estimate = batch mean of parity / F_model
  * compare empirical SD with sigma_pop/(F*sqrt(s)) (sigma_pop=1) and with the exact binomial SD sqrt(1-m^2)/(F sqrt(s))
Shots are drawn once per (circuit, eps) as R*8192 memory records and chunked, which is equivalent to independent batches.
"""
import json, math, time
import numpy as np
from scipy.stats import chi2
from qiskit import QuantumCircuit, transpile
from qiskit.quantum_info import Statevector
from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel, depolarizing_error, ReadoutError
from common import save_json

R = 300
S_LIST = [256, 512, 1024, 2048, 4096, 8192]
EPS1 = 5e-5
EPSR = 5e-3
EPS2_LIST = [1e-3, 8e-3, 1.4e-2, 3e-2]
SEED_CIRC = 20260902
rng_c = np.random.default_rng(SEED_CIRC)

def vqe_like():
    n = 4; qc = QuantumCircuit(n)
    for layer in range(2):
        for q in range(n):
            qc.ry(float(rng_c.uniform(0.2, 1.0)), q); qc.rz(float(rng_c.uniform(0.2, 1.0)), q)
        for q in range(n - 1): qc.cx(q, q + 1)
    for q in range(n): qc.ry(float(rng_c.uniform(0.2, 1.0)), q)
    return qc, [0, 1, 2, 3]

def qaoa_like():
    n = 6; qc = QuantumCircuit(n); qc.h(range(n))
    edges = [(i, (i + 1) % n) for i in range(n)] + [(0, 3)]
    for (a, b) in edges:
        qc.cx(a, b); qc.rz(float(rng_c.uniform(0.2, 0.8)), b); qc.cx(a, b)
    for q in range(n): qc.rx(float(rng_c.uniform(0.2, 0.8)), q)
    return qc, [0, 1]

def parity_from_memory(mem, qubits):
    # memory strings are big-endian bitstrings (qubit n-1 ... qubit 0)
    arr = np.array([[int(ch) for ch in s.replace(" ", "")][::-1] for s in mem], dtype=np.int8)
    return 1 - 2 * (arr[:, qubits].sum(axis=1) % 2)

results = []
t0 = time.time()
for name, builder in (("VQE-like(4q)", vqe_like), ("QAOA-like(6q)", qaoa_like)):
    qc0, obs = builder()
    n = qc0.num_qubits
    # ideal expectation of the parity observable
    sv = Statevector.from_instruction(qc0)
    zmask = sum(1 << q for q in obs)
    probs = sv.probabilities()
    ideal = sum(p * (1 - 2 * (bin(i & zmask).count("1") % 2)) for i, p in enumerate(probs))
    qcm = qc0.copy(); qcm.measure_all()
    tqc = transpile(qcm, basis_gates=["rz", "sx", "x", "cx"], optimization_level=0, seed_transpiler=1)
    ops = tqc.count_ops()
    g2 = ops.get("cx", 0); m = ops.get("measure", 0)
    g1 = sum(v for k, v in ops.items() if k in ("rz", "sx", "x"))
    for eps2 in EPS2_LIST:
        nm = NoiseModel(basis_gates=["rz", "sx", "x", "cx"])
        nm.add_all_qubit_quantum_error(depolarizing_error(2 * EPS1, 1), ["sx", "x"])   # rz is virtual / noiseless in this check
        nm.add_all_qubit_quantum_error(depolarizing_error(4 * eps2 / 3, 2), ["cx"])
        nm.add_all_qubit_readout_error(ReadoutError([[1 - EPSR, EPSR], [EPSR, 1 - EPSR]]))
        n_sx = ops.get("sx", 0) + ops.get("x", 0)
        # model fidelity: only noisy 1q gates (sx,x) count in the simulator; the frozen model counts g1 incl. rz.
        F_model_aer = (1 - EPS1) ** n_sx * (1 - eps2) ** g2 * (1 - EPSR) ** m
        F_model_frozen = (1 - EPS1) ** g1 * (1 - eps2) ** g2 * (1 - EPSR) ** m
        sim = AerSimulator(noise_model=nm, seed_simulator=int(SEED_CIRC % 2**31))
        job = sim.run(tqc, shots=R * max(S_LIST), memory=True)
        mem = job.result().get_memory()
        par = parity_from_memory(mem, obs)
        m_noisy = float(par.mean())
        row = {"circuit": name, "n_qubits": n, "g1_total": g1, "g1_noisy_sx_x": n_sx, "g2": g2, "m": m, "eps2": eps2,
               "ideal_expectation": float(ideal), "noisy_expectation_(R*8192 shots)": m_noisy,
               "noisy_expectation_SE": float(par.std(ddof=1) / math.sqrt(len(par))),
               "F_model_frozen_formula": F_model_frozen, "F_model_aer_matched": F_model_aer,
               "effective_attenuation_noisy_over_ideal": m_noisy / ideal if abs(ideal) > 1e-9 else None,
               "per_s": []}
        for s in S_LIST:
            est_raw = par[: R * s].reshape(R, s).mean(axis=1)
            for Flabel, F in (("F_frozen", F_model_frozen), ("F_effective", m_noisy / ideal)):
                est = est_raw / F
                sd = float(est.std(ddof=1))
                pred_pop = 1.0 / (F * math.sqrt(s))                          # sigma_pop = 1
                pred_bin = math.sqrt(max(1e-12, 1 - m_noisy ** 2)) / (F * math.sqrt(s))   # exact binomial SD
                lo = sd * math.sqrt((R - 1) / chi2.ppf(0.975, R - 1)); hi = sd * math.sqrt((R - 1) / chi2.ppf(0.025, R - 1))
                row["per_s"].append({"s": s, "F_used": Flabel, "F": F, "empirical_sd": sd, "sd_CI95": [lo, hi],
                                     "pred_sd_sigma_pop1": pred_pop, "ratio_emp_over_pop1": sd / pred_pop,
                                     "pred_sd_binomial": pred_bin, "ratio_emp_over_binomial": sd / pred_bin,
                                     "ratio_binomial_CI95": [lo / pred_bin, hi / pred_bin],
                                     "bias_mean_est_minus_ideal": float(est.mean() - ideal),
                                     "meets_sigma_est_le_0.05_empirically": bool(sd <= 0.05)})
        results.append(row)
        print(name, eps2, "F_frozen=%.4f F_aer=%.4f eff=%.4f ideal=%.4f noisy=%.4f" % (
            F_model_frozen, F_model_aer, m_noisy / ideal, ideal, m_noisy), f"{time.time()-t0:.0f}s", flush=True)

# coverage at the shot count prescribed by shots_estimator(F): P(|est - E[est]| <= delta)
cov = []
for row in results:
    F = row["F_model_frozen_formula"]
    s_req = math.ceil((1 / (0.05 * F)) ** 2)
    s_use = next((s for s in S_LIST if s >= s_req), None)
    cov.append({"circuit": row["circuit"], "eps2": row["eps2"], "F": F, "s_req": s_req, "s_grid": s_use})

# summary: ratios (F_effective) and (F_frozen)
summ = {}
for lab in ("F_frozen", "F_effective"):
    rs = [p["ratio_emp_over_pop1"] for r in results for p in r["per_s"] if p["F_used"] == lab]
    rb = [p["ratio_emp_over_binomial"] for r in results for p in r["per_s"] if p["F_used"] == lab]
    summ[lab] = {"ratio_emp_over_pop1": {"min": min(rs), "median": float(np.median(rs)), "max": max(rs)},
                 "ratio_emp_over_binomial": {"min": min(rb), "median": float(np.median(rb)), "max": max(rb)}}
# 1/sqrt(s) scaling: slope of log sd vs log s
slopes = []
for r in results:
    for lab in ("F_frozen",):
        x = np.log([p["s"] for p in r["per_s"] if p["F_used"] == lab]); y = np.log([p["empirical_sd"] for p in r["per_s"] if p["F_used"] == lab])
        slopes.append({"circuit": r["circuit"], "eps2": r["eps2"], "slope": float(np.polyfit(x, y, 1)[0])})
out = {"R": R, "S_LIST": S_LIST, "eps1": EPS1, "epsr": EPSR, "eps2_list": EPS2_LIST, "seed_circuits": SEED_CIRC,
       "rows": results, "summary_ratios": summ, "loglog_slopes": slopes, "required_shots": cov,
       "wall_s": time.time() - t0}
save_json("exp05d_aer.json", out)
print(json.dumps(summ, indent=1)); print(json.dumps(slopes)); print(json.dumps(cov))
