"""EXP-09 step 1: calibrate the simulator-time model by timing Qiskit Aer on THIS machine (Apple M4 Pro, 12 cores, 24 GB, no RAPL).
Times are Aer's own result.time_taken (seconds, wall clock inside Aer) for 1,024 shots, ideal (noise-free) simulation.
"""
import json, math, time, sys, platform
import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit_aer import AerSimulator
from common import save_json
from exp09_circuits import *

out = {"machine": {"platform": platform.platform(), "python": sys.version.split()[0], "note": "Apple M4 Pro, 12 cores, 24 GB; macOS exposes no RAPL; power not measured"}}

def run_time(qc, method, shots=1024, reps=3):
    sim = AerSimulator(method=method)
    tc = transpile(qc, basis_gates=["cx", "rz", "sx", "x"], optimization_level=1, seed_transpiler=0)
    ts = []
    for _ in range(reps):
        t0 = time.perf_counter(); r = sim.run(tc, shots=shots).result(); wall = time.perf_counter() - t0
        assert r.success, r.status
        ts.append((r.time_taken, wall))
    c = counts(tc)
    return float(min(t[0] for t in ts)), float(min(t[1] for t in ts)), c, tc

def fit(x, y):
    lx, ly = np.log(x), np.log(y); A = np.vstack([lx, np.ones_like(lx)]).T
    (b, a), *_ = np.linalg.lstsq(A, ly, rcond=None); pred = A @ np.array([b, a]); ss = ((ly - ly.mean()) ** 2).sum()
    return float(b), float(a), float(1 - ((ly - pred) ** 2).sum() / ss)

# ---------------- statevector: fixed-structure circuit (3-regular QAOA p=1 + extra rx layer) n = 10..27
sv = []
for n in range(10, 29, 2):
    qc = qaoa_3reg(n, seed=11)
    t_aer, t_wall, c, tc = run_time(qc, "statevector", reps=1 if n >= 25 else 3)
    g = c["g1"] + c["g2"]
    sv.append({"n": n, "g1": c["g1"], "g2": c["g2"], "T_aer_s": t_aer, "T_wall_s": t_wall, "gates": g, "T_per_gate_over_2n": t_aer / (g * 2 ** n)})
    print("SV", n, g, round(t_aer, 4), flush=True)
    if t_aer > 60: break
out["statevector"] = sv
big = [r for r in sv if r["n"] >= 18]
x = np.array([r["gates"] * 2.0 ** r["n"] for r in big]); y = np.array([r["T_aer_s"] for r in big])
b, a, r2 = fit(x, y)
out["statevector_fit_n>=18"] = {"model": "T = alpha_sv * gates * 2^n", "loglog_slope": b, "R2_loglog": r2,
                                  "alpha_sv_fixed_slope1_median": float(np.median(y / x)), "alpha_sv_fixed_slope1_geomean": float(np.exp(np.mean(np.log(y / x))))}
print("SV fit", out["statevector_fit_n>=18"], flush=True)

# ---------------- stabilizer: GHZ / BV / Repcode, n = 10..400
st = []
for fam, bld in (("GHZ", ghz), ("BV", bv), ("RepCode", repcode)):
    for n in (10, 20, 40, 80, 160, 320):
        qc = bld(n); t_aer, t_wall, c, tc = run_time(qc, "stabilizer", reps=3)
        st.append({"family": fam, "n": qc.num_qubits, "g1": c["g1"], "g2": c["g2"], "m": c["m"], "gates": c["g1"] + c["g2"] + c["m"], "T_aer_s": t_aer, "T_wall_s": t_wall})
    print("ST", fam, flush=True)
out["stabilizer"] = st
x = np.array([r["gates"] * r["n"] ** 2 for r in st]); y = np.array([max(r["T_aer_s"], 1e-6) for r in st])
b, a, r2 = fit(x, y)
# free exponents: ln T = c0 + p ln n + q ln gates
A = np.vstack([np.log([r["n"] for r in st]), np.log([r["gates"] for r in st]), np.ones(len(st))]).T
coef, *_ = np.linalg.lstsq(A, np.log(y), rcond=None); pred = A @ coef; ss = ((np.log(y) - np.log(y).mean()) ** 2).sum()
out["stabilizer_fit"] = {"model": "T = alpha_s * gates * n^2 (guide)", "loglog_slope": b, "R2_loglog": r2, "alpha_s_median": float(np.median(y / x)),
                         "free_fit": {"exp_n": float(coef[0]), "exp_gates": float(coef[1]), "R2": float(1 - ((np.log(y) - pred) ** 2).sum() / ss)},
                         "note": "values near the timer floor (~1e-5 s) dominate small n; Aer overhead is not polynomial-law"}
print("ST fit", out["stabilizer_fit"], flush=True)

# ---------------- MPS: low-entanglement families; record actual bond dimension
def bond_dims(qc):
    tc = transpile(qc.remove_final_measurements(inplace=False), basis_gates=["cx", "rz", "sx", "x"], optimization_level=1, seed_transpiler=0)
    tc2 = tc.copy(); tc2.save_matrix_product_state(label="mps")
    r = AerSimulator(method="matrix_product_state").run(tc2, shots=1).result()
    mps = r.data(0)["mps"]
    return int(max([len(l) for l in mps[1]] + [1]))

ms = []
for fam, bld, sizes in (("QAOA-ring", qaoa_ring, (10, 20, 40, 80, 160)), ("Heis-Trot", heis_trotter, (10, 20, 40, 80, 160)), ("VQE-HEA", vqe_hea, (10, 20, 40, 80, 160))):
    for n in sizes:
        qc = bld(n); t_aer, t_wall, c, tc = run_time(qc, "matrix_product_state", reps=3)
        try: chi = bond_dims(qc)
        except Exception as e: chi = None
        ms.append({"family": fam, "n": n, "g2": c["g2"], "g1": c["g1"], "chi_max": chi, "T_aer_s": t_aer, "T_wall_s": t_wall})
        print("MPS", fam, n, chi, round(t_aer, 4), flush=True)
out["mps"] = ms
okm = [r for r in ms if r["chi_max"]]
if len(okm) > 3:
    x = np.array([r["g2"] * r["chi_max"] ** 3 for r in okm]); y = np.array([r["T_aer_s"] for r in okm])
    b, a, r2 = fit(x, y)
    out["mps_fit"] = {"model": "T = alpha_m * g2 * chi^3", "loglog_slope": b, "R2_loglog": r2, "alpha_m_median": float(np.median(y / x)),
                      "chi_values": sorted({r["chi_max"] for r in okm})}
    print("MPS fit", out["mps_fit"], flush=True)
save_json("exp09_calibration.json", out)
