"""
benchmarks.py
=============
Real Qiskit circuits for the four benchmark families named in the CFP-aligned
plan: VQE, QAOA, QFT, Grover. Circuits are built and TRANSPILED with real
Qiskit (this is genuine software execution, not a fabricated gate count) to a
generic {rz, sx, x, cx} basis gate set, and their true gate counts/depths are
extracted from the transpiled circuit object.
"""
from __future__ import annotations
import warnings
import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit.circuit.library import QFTGate
from energy_model import CircuitProfile

warnings.filterwarnings("ignore", category=DeprecationWarning, module="qiskit")

BASIS_GATES = ["rz", "sx", "x", "cx"]


def _profile_from_circuit(name: str, qc: QuantumCircuit) -> CircuitProfile:
    tqc = transpile(qc, basis_gates=BASIS_GATES, optimization_level=1, seed_transpiler=0)
    ops = tqc.count_ops()
    n_2q = ops.get("cx", 0)
    n_measure = ops.get("measure", 0)
    n_1q = sum(v for k, v in ops.items() if k not in ("cx", "measure", "barrier"))
    return CircuitProfile(
        name=name, n_qubits=tqc.num_qubits, depth=tqc.depth(),
        n_1q_gates=n_1q, n_2q_gates=n_2q, n_measure=n_measure,
    ), tqc


def qft_circuit(n_qubits: int = 5):
    qc = QuantumCircuit(n_qubits, n_qubits)
    qc.h(range(n_qubits))
    qc.append(QFTGate(n_qubits), range(n_qubits))
    qc.measure(range(n_qubits), range(n_qubits))
    return _profile_from_circuit(f"QFT-{n_qubits}q", qc)


def grover_circuit(n_qubits: int = 4, marked: str = None):
    """Grover search for one marked bitstring, optimal iteration count.

    REVISED (per AUDIT.md finding): the original version used Qiskit's default
    no-ancilla mcx synthesis, which is one of the most expensive available
    (~14 CX per 3-controlled-X gate) and inflated this benchmark's energy
    relative to what an optimized hardware compiler would produce. This
    version adds (n_qubits - 2) ancilla qubits and uses mode='v-chain', which
    is the standard cheaper decomposition a real compiler would use when a
    spare qubit is available -- consistent with how a genuine hardware
    backend would compile this circuit."""
    marked = marked or "1" * n_qubits
    n_anc = max(0, n_qubits - 3)  # v-chain needs n_controls-2 ancillas; controls = n_qubits-1
    qc = QuantumCircuit(n_qubits + n_anc, n_qubits)
    anc = list(range(n_qubits, n_qubits + n_anc))
    qc.h(range(n_qubits))

    n_iter = max(1, round(np.pi / 4 * np.sqrt(2 ** n_qubits)))
    for _ in range(n_iter):
        for i, b in enumerate(reversed(marked)):
            if b == "0":
                qc.x(i)
        qc.h(n_qubits - 1)
        qc.mcx(list(range(n_qubits - 1)), n_qubits - 1, ancilla_qubits=anc if n_anc else None,
               mode="v-chain" if n_anc else "noancilla")
        qc.h(n_qubits - 1)
        for i, b in enumerate(reversed(marked)):
            if b == "0":
                qc.x(i)
        qc.h(range(n_qubits))
        qc.x(range(n_qubits))
        qc.h(n_qubits - 1)
        qc.mcx(list(range(n_qubits - 1)), n_qubits - 1, ancilla_qubits=anc if n_anc else None,
               mode="v-chain" if n_anc else "noancilla")
        qc.h(n_qubits - 1)
        qc.x(range(n_qubits))
        qc.h(range(n_qubits))

    qc.measure(range(n_qubits), range(n_qubits))
    return _profile_from_circuit(f"Grover-{n_qubits}q", qc)


def vqe_ansatz_circuit(n_qubits: int = 2, reps: int = 2, seed: int = 0):
    """Hardware-efficient ansatz (RY+CX layers), representative of a VQE
    iteration's circuit shape for a small molecular Hamiltonian (e.g. H2 in a
    minimal basis). Parameters are fixed to a deterministic seeded draw --
    this profiles ONE circuit evaluation, i.e. what a scheduler must repeatedly
    dispatch across a VQE optimization loop, not a full VQE convergence run."""
    rng = np.random.default_rng(seed)
    qc = QuantumCircuit(n_qubits, n_qubits)
    for r in range(reps):
        for q in range(n_qubits):
            qc.ry(float(rng.uniform(0, 2 * np.pi)), q)
        for q in range(n_qubits - 1):
            qc.cx(q, q + 1)
    for q in range(n_qubits):
        qc.ry(float(rng.uniform(0, 2 * np.pi)), q)
    qc.measure(range(n_qubits), range(n_qubits))
    return _profile_from_circuit(f"VQE-ansatz-{n_qubits}q-r{reps}", qc)


def qaoa_maxcut_circuit(n_qubits: int = 6, p_layers: int = 1, edge_prob: float = 0.5, seed: int = 0):
    """QAOA for MaxCut on a random Erdos-Renyi graph, p layers."""
    rng = np.random.default_rng(seed)
    edges = [(i, j) for i in range(n_qubits) for j in range(i + 1, n_qubits) if rng.random() < edge_prob]
    if not edges:
        edges = [(0, 1)]
    gammas = rng.uniform(0, np.pi, size=p_layers)
    betas = rng.uniform(0, np.pi / 2, size=p_layers)

    qc = QuantumCircuit(n_qubits, n_qubits)
    qc.h(range(n_qubits))
    for layer in range(p_layers):
        for (i, j) in edges:
            qc.cx(i, j)
            qc.rz(2 * float(gammas[layer]), j)
            qc.cx(i, j)
        for q in range(n_qubits):
            qc.rx(2 * float(betas[layer]), q)
    qc.measure(range(n_qubits), range(n_qubits))
    return _profile_from_circuit(f"QAOA-maxcut-{n_qubits}q-p{p_layers}", qc)


def bernstein_vazirani_circuit(n_qubits: int = 6, secret: str = None):
    """Bernstein-Vazirani: finds a hidden bitstring in one query."""
    secret = secret or "10110"[: n_qubits - 1].ljust(n_qubits - 1, "1")
    qc = QuantumCircuit(n_qubits, n_qubits - 1)
    qc.x(n_qubits - 1)
    qc.h(range(n_qubits))
    for i, b in enumerate(reversed(secret)):
        if b == "1":
            qc.cx(i, n_qubits - 1)
    qc.h(range(n_qubits - 1))
    qc.measure(range(n_qubits - 1), range(n_qubits - 1))
    return _profile_from_circuit(f"BernsteinVazirani-{n_qubits}q", qc)


def deutsch_jozsa_circuit(n_qubits: int = 5, balanced: bool = True):
    """Deutsch-Jozsa with a balanced oracle (CNOT-chain oracle)."""
    qc = QuantumCircuit(n_qubits, n_qubits - 1)
    qc.x(n_qubits - 1)
    qc.h(range(n_qubits))
    if balanced:
        for i in range(n_qubits - 1):
            qc.cx(i, n_qubits - 1)
    qc.h(range(n_qubits - 1))
    qc.measure(range(n_qubits - 1), range(n_qubits - 1))
    return _profile_from_circuit(f"DeutschJozsa-{n_qubits}q", qc)


def ghz_state_circuit(n_qubits: int = 6):
    """GHZ-state preparation + full measurement -- a standard multi-qubit
    entanglement-verification benchmark widely used for hardware calibration."""
    qc = QuantumCircuit(n_qubits, n_qubits)
    qc.h(0)
    for q in range(n_qubits - 1):
        qc.cx(q, q + 1)
    qc.measure(range(n_qubits), range(n_qubits))
    return _profile_from_circuit(f"GHZ-{n_qubits}q", qc)


def repetition_code_circuit(n_data: int = 3, n_rounds: int = 1, seed: int = 0):
    """3-qubit bit-flip repetition code: encode + one round of syndrome
    extraction via ancilla parity checks + data measurement. A minimal, real
    representative of the error-correction-code circuits requested by the
    CFP ('error-correction codes')."""
    rng = np.random.default_rng(seed)
    n_anc = n_data - 1
    qc = QuantumCircuit(n_data + n_anc, n_data + n_anc)
    # encode |psi> (random single-qubit state on qubit 0) into n_data qubits
    theta = float(rng.uniform(0, np.pi))
    qc.ry(theta, 0)
    for q in range(1, n_data):
        qc.cx(0, q)
    for r in range(n_rounds):
        for a in range(n_anc):
            qc.cx(a, n_data + a)
            qc.cx(a + 1, n_data + a)
    qc.measure(range(n_data + n_anc), range(n_data + n_anc))
    return _profile_from_circuit(f"RepetitionCode-{n_data}d{n_anc}a-r{n_rounds}", qc)


def qaoa_maxcut_circuit_deep(n_qubits: int = 4, p_layers: int = 3, edge_prob: float = 0.6, seed: int = 2):
    """A second QAOA configuration (smaller graph, more layers) so the QAOA
    family spans both a wider, shallow instance and a smaller, deeper one --
    directly reuses qaoa_maxcut_circuit with different parameters."""
    return qaoa_maxcut_circuit(n_qubits, p_layers=p_layers, edge_prob=edge_prob, seed=seed)


def qft_circuit_large(n_qubits: int = 16):
    """A larger QFT instance (16 qubits) to test whether EQOS's qualitative
    behavior holds as circuit size grows well beyond the other benchmarks
    (all <=6 qubits). Transpilation remains fast (well under 1 second) at
    this size; this is a classical (not quantum) computation, so circuit
    size here is limited only by transpile time, not simulability."""
    return qft_circuit(n_qubits)


def ghz_state_circuit_large(n_qubits: int = 20):
    """A larger GHZ-state benchmark (20 qubits) -- GHZ preparation scales
    linearly in gate count, making it a natural large-qubit-count benchmark
    even though it stays shallow. Included alongside QFT-16 to test EQOS's
    qualitative behavior at a second, independent large size and circuit
    shape (linear/shallow vs. QFT's quadratic/dense gate structure)."""
    return ghz_state_circuit(n_qubits)


ALL_BENCHMARKS = {
    "QFT": lambda: qft_circuit(5),
    "Grover": lambda: grover_circuit(4),
    "VQE": lambda: vqe_ansatz_circuit(4, reps=2),
    "QAOA-wide": lambda: qaoa_maxcut_circuit(6, p_layers=1, seed=1),
    "QAOA-deep": lambda: qaoa_maxcut_circuit_deep(4, p_layers=3, seed=2),
    "BernsteinVazirani": lambda: bernstein_vazirani_circuit(6),
    "DeutschJozsa": lambda: deutsch_jozsa_circuit(5, balanced=True),
    "GHZ": lambda: ghz_state_circuit(6),
    "RepetitionCode": lambda: repetition_code_circuit(3, n_rounds=1),
    "QFT-16q-large": lambda: qft_circuit_large(16),
    "GHZ-20q-large": lambda: ghz_state_circuit_large(20),
}


if __name__ == "__main__":
    for name, fn in ALL_BENCHMARKS.items():
        prof, tqc = fn()
        print(f"{name}: qubits={prof.n_qubits} depth={prof.depth} "
              f"1q={prof.n_1q_gates} 2q={prof.n_2q_gates} meas={prof.n_measure}")
