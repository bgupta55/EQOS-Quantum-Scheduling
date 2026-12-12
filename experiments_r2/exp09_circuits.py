"""EXP-09 circuit suite D3 (compile-only) and transpile helpers.
Families: GHZ, BV, RepCode (Clifford); QAOA-ring p=1; QAOA-3regular p=1; VQE-HEA (1 layer, linear CZ); Heisenberg-Trotter (1 step, 1D).
"""
import math, random
import numpy as np
import networkx as nx
from qiskit import QuantumCircuit, transpile

def ghz(n):
    qc = QuantumCircuit(n); qc.h(0)
    for i in range(n - 1): qc.cx(i, i + 1)
    qc.measure_all(); return qc

def bv(n):
    # n qubits = n-1 data + 1 ancilla; alternating secret 1010...
    qc = QuantumCircuit(n, n - 1); qc.x(n - 1); qc.h(range(n))
    for i in range(n - 1):
        if i % 2 == 0: qc.cx(i, n - 1)
    qc.h(range(n - 1)); qc.measure(range(n - 1), range(n - 1)); return qc

def repcode(n):
    d = n // 2                        # data qubits; d-1 ancillas  -> n_q = 2d-1 <= n
    qc = QuantumCircuit(2 * d - 1)
    for i in range(1, d): qc.cx(0, i)                 # encode |0>_L = |00..0> (|+>-free bit-flip code)
    for a in range(d - 1):
        anc = d + a; qc.cx(a, anc); qc.cx(a + 1, anc)  # one syndrome round
    qc.measure_all(); return qc

def qaoa_ring(n, gamma=0.7, beta=0.3):
    qc = QuantumCircuit(n); qc.h(range(n))
    for i in range(n): qc.rzz(2 * gamma, i, (i + 1) % n)
    qc.rx(2 * beta, range(n)); qc.measure_all(); return qc

def qaoa_3reg(n, seed=11, gamma=0.7, beta=0.3):
    G = nx.random_regular_graph(3, n, seed=seed)
    qc = QuantumCircuit(n); qc.h(range(n))
    for (u, v) in G.edges(): qc.rzz(2 * gamma, u, v)
    qc.rx(2 * beta, range(n)); qc.measure_all(); return qc

def vqe_hea(n, layers=1, seed=5):
    rng = np.random.default_rng(seed); qc = QuantumCircuit(n)
    for _ in range(layers):
        for i in range(n): qc.ry(float(rng.uniform(0, 2 * math.pi)), i); qc.rz(float(rng.uniform(0, 2 * math.pi)), i)
        for i in range(n - 1): qc.cz(i, i + 1)
    for i in range(n): qc.ry(float(rng.uniform(0, 2 * math.pi)), i)
    qc.measure_all(); return qc

def heis_trotter(n, dt=0.2):
    qc = QuantumCircuit(n)
    for i in range(0, n, 2): qc.x(i)                     # Neel initial state
    for i in range(n - 1):
        qc.rxx(dt, i, i + 1); qc.ryy(dt, i, i + 1); qc.rzz(dt, i, i + 1)
    qc.measure_all(); return qc

# family -> (builder, sizes, kind (estimator|deterministic), sim method)
SUITE = {
    "GHZ":        (ghz,          [10, 20, 30, 40, 60], "deterministic", "stabilizer"),
    "BV":         (bv,           [10, 20, 30, 40, 60], "deterministic", "stabilizer"),
    "RepCode":    (repcode,      [10, 20, 30, 40, 60], "deterministic", "stabilizer"),
    "QAOA-ring":  (qaoa_ring,    [10, 20, 30, 40, 50, 60], "estimator", "mps"),
    "QAOA-3reg":  (qaoa_3reg,    [10, 20, 30, 40], "estimator", "statevector"),
    "VQE-HEA":    (vqe_hea,      [10, 20, 30, 40], "estimator", "mps"),
    "Heis-Trot":  (heis_trotter, [10, 20, 30, 40, 50, 60], "estimator", "mps"),
}

def counts(tc):
    ops = tc.count_ops(); g1 = g2 = m = 0
    for k, v in ops.items():
        if k in ("measure",): m += v
        elif k in ("barrier", "delay"): continue
        elif k in ("cz", "cx", "ecr", "rzz", "rxx", "ryy", "swap"): g2 += v
        else: g1 += v
    g1p = sum(v for k, v in ops.items() if k in ("sx", "x"))
    return dict(g1=g1, g1_phys=g1p, g2=g2, m=m, depth=tc.depth(), ops={k: int(v) for k, v in ops.items()})

_FAKE = None
def fake_fez():
    global _FAKE
    if _FAKE is None:
        from qiskit_ibm_runtime.fake_provider import FakeFez
        _FAKE = FakeFez()
    return _FAKE

def compile_heavyhex(qc, opt):
    return transpile(qc, backend=fake_fez(), optimization_level=opt, seed_transpiler=0)

def compile_all2all(qc, opt):
    return transpile(qc, basis_gates=["cx", "rz", "sx", "x"], optimization_level=opt, seed_transpiler=0)
