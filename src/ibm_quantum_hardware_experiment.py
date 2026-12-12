"""
IBM Quantum Hardware Experiment — EQOS Validation
Targets real IBM Quantum superconducting hardware via Qiskit IBM Runtime.

Circuits submitted:
  - GHZ-3q   : 1H + 2 CNOT gates, 3-qubit measurement
  - GHZ-5q   : 1H + 4 CNOT gates, 5-qubit measurement
  - BV-4q    : Bernstein-Vazirani 4-qubit (secret = 101)
  - DJ-3q    : Deutsch-Jozsa 3-qubit (balanced oracle)
  - QFT-3q   : Quantum Fourier Transform on 3 qubits
  - Grover-2q: Grover's search on 2 qubits

Shots per job : 1,024
Backend       : Least-busy operational hardware backend (min 5 qubits)
Provider      : IBM Quantum (authenticated via environment variables)

Environment variables required:
  IBM_QUANTUM_TOKEN        : Your IBM Quantum API token (from quantum.ibm.com)
  IBM_QUANTUM_INSTANCE_CRN : (Optional) Cloud instance CRN if using ibm_cloud channel
  IBM_QUANTUM_CHANNEL      : (Optional) 'ibm_quantum' (default) or 'ibm_cloud'

Usage:
    export IBM_QUANTUM_TOKEN="<your_api_token>"
    python src/ibm_quantum_hardware_experiment.py
"""

import json
import os
import sys
import time
import datetime
from math import pi

try:
    from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2 as Sampler
    from qiskit_ibm_runtime import Session
    from qiskit import QuantumCircuit, transpile
except ImportError as e:
    sys.exit(
        f"[ERROR] Missing dependency: {e}\n"
        "Install with: pip install qiskit-ibm-runtime qiskit"
    )

TOKEN   = os.environ.get("IBM_QUANTUM_TOKEN", "")
CRN     = os.environ.get("IBM_QUANTUM_INSTANCE_CRN", "")
CHANNEL = os.environ.get("IBM_QUANTUM_CHANNEL", "ibm_cloud" if CRN else "ibm_quantum")

SHOTS   = 1024
OUTFILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "ibm_quantum_results.json")


def build_ghz3() -> QuantumCircuit:
    """GHZ state on 3 qubits: ideal output = |000> + |111>."""
    qc = QuantumCircuit(3, 3, name="GHZ-3q")
    qc.h(0)
    qc.cx(0, 1)
    qc.cx(0, 2)
    qc.measure([0, 1, 2], [0, 1, 2])
    return qc


def build_ghz5() -> QuantumCircuit:
    """GHZ state on 5 qubits: ideal output = |00000> + |11111>."""
    qc = QuantumCircuit(5, 5, name="GHZ-5q")
    qc.h(0)
    for i in range(4):
        qc.cx(i, i + 1)
    qc.measure(range(5), range(5))
    return qc


def build_bv4q() -> QuantumCircuit:
    """Bernstein-Vazirani on 4 data qubits + 1 ancilla (secret = 101)."""
    qc = QuantumCircuit(5, 4, name="BV-4q")
    qc.x(4)
    qc.h(4)
    qc.h([0, 1, 2, 3])
    qc.cx(0, 4)
    qc.cx(2, 4)
    qc.h([0, 1, 2, 3])
    qc.measure([0, 1, 2, 3], [0, 1, 2, 3])
    return qc


def build_dj3q() -> QuantumCircuit:
    """Deutsch-Jozsa on 3 data qubits + 1 ancilla (balanced oracle)."""
    qc = QuantumCircuit(4, 3, name="DJ-3q")
    qc.x(3)
    qc.h(3)
    qc.h([0, 1, 2])
    qc.cx(0, 3)
    qc.cx(1, 3)
    qc.h([0, 1, 2])
    qc.measure([0, 1, 2], [0, 1, 2])
    return qc


def build_qft3q() -> QuantumCircuit:
    """QFT on 3 qubits."""
    qc = QuantumCircuit(3, 3, name="QFT-3q")
    qc.h(0)
    qc.cp(pi / 2, 1, 0)
    qc.cp(pi / 4, 2, 0)
    qc.h(1)
    qc.cp(pi / 2, 2, 1)
    qc.h(2)
    qc.swap(0, 2)
    qc.measure([0, 1, 2], [0, 1, 2])
    return qc


def build_grover2q() -> QuantumCircuit:
    """Grover search on 2 qubits, target state |11>."""
    qc = QuantumCircuit(2, 2, name="Grover-2q")
    qc.h([0, 1])
    qc.cz(0, 1)
    qc.h([0, 1])
    qc.x([0, 1])
    qc.cz(0, 1)
    qc.x([0, 1])
    qc.h([0, 1])
    qc.measure([0, 1], [0, 1])
    return qc


def eqos_eq4_fidelity(n_1q: int, n_2q: int, n_meas: int,
                       f1q: float, f2q: float, f_spam: float) -> float:
    """EQOS Eq. 4 independent depolarising model."""
    return (f1q ** n_1q) * (f2q ** n_2q) * (f_spam ** n_meas)


CIRCUIT_META = {
    "GHZ-3q":  dict(n_1q=1, n_2q=2, n_meas=3,
                    ideal_fn=lambda c, s: (c.get("000", 0) + c.get("111", 0)) / s,
                    description="GHZ 3-qubit entanglement"),
    "GHZ-5q":  dict(n_1q=1, n_2q=4, n_meas=5,
                    ideal_fn=lambda c, s: (c.get("00000", 0) + c.get("11111", 0)) / s,
                    description="GHZ 5-qubit entanglement"),
    "BV-4q":   dict(n_1q=7, n_2q=2, n_meas=4,
                    ideal_fn=lambda c, s: (c.get("1010", 0) + c.get("1011", 0)) / s,
                    description="Bernstein-Vazirani (secret=101)"),
    "DJ-3q":   dict(n_1q=6, n_2q=2, n_meas=3,
                    ideal_fn=lambda c, s: (1.0 - c.get("000", 0) / s),
                    description="Deutsch-Jozsa (balanced oracle)"),
    "QFT-3q":  dict(n_1q=3, n_2q=3, n_meas=3,
                    ideal_fn=lambda c, s: 1.0 - c.get("000", 0) / s,
                    description="Quantum Fourier Transform 3q (non-trivial output)"),
    "Grover-2q": dict(n_1q=6, n_2q=3, n_meas=2,
                      ideal_fn=lambda c, s: c.get("11", 0) / s,
                      description="Grover search (target=|11>)"),
}

CIRCUITS = {
    "GHZ-3q":    build_ghz3(),
    "GHZ-5q":    build_ghz5(),
    "BV-4q":     build_bv4q(),
    "DJ-3q":     build_dj3q(),
    "QFT-3q":    build_qft3q(),
    "Grover-2q": build_grover2q(),
}


def main():
    print("=" * 70)
    print("EQOS IBM Quantum Hardware Validation Experiment")
    print("=" * 70)

    if not TOKEN:
        print("[ERROR] Please set the IBM_QUANTUM_TOKEN environment variable.")
        print("Example: export IBM_QUANTUM_TOKEN='<your-api-token>'")
        sys.exit(1)

    print("\n[1/5] Authenticating with IBM Quantum Runtime...")
    try:
        service_kwargs = {"token": TOKEN, "channel": CHANNEL}
        if CRN and CHANNEL == "ibm_cloud":
            service_kwargs["instance"] = CRN
        service = QiskitRuntimeService(**service_kwargs)
        print("      Connected successfully.")
    except Exception as e:
        print(f"[ERROR] Authentication failed: {e}")
        sys.exit(1)

    print("\n[2/5] Selecting least-busy operational backend...")
    try:
        backends = service.backends(simulator=False, operational=True, min_num_qubits=5)
        if not backends:
            print("[WARNING] No 5-qubit+ operational backends found; querying all operational...")
            backends = service.backends(simulator=False, operational=True)
        backend = service.least_busy(backends)
        bname = backend.name
        n_qubits = backend.num_qubits
        print(f"      Selected backend: {bname} ({n_qubits} qubits)")
    except Exception as e:
        print(f"[ERROR] Could not select backend: {e}")
        sys.exit(1)

    print("\n[3/5] Fetching backend calibration properties...")
    props = None
    hw_info = {"backend_name": bname, "num_qubits": n_qubits}
    try:
        props = backend.properties()
        if props:
            gate_errors_1q = []
            gate_errors_2q = []
            t1_vals, t2_vals = [], []
            for qubit_idx in range(min(n_qubits, 10)):
                t1 = props.t1(qubit_idx)
                t2 = props.t2(qubit_idx)
                if t1 is not None: t1_vals.append(t1)
                if t2 is not None: t2_vals.append(t2)
            for gate in props.gates:
                if gate.gate in ("sx", "x", "id", "rz"):
                    for p in gate.parameters:
                        if p.name == "gate_error" and p.value is not None:
                            gate_errors_1q.append(p.value)
                elif gate.gate in ("cx", "ecr", "cz"):
                    for p in gate.parameters:
                        if p.name == "gate_error" and p.value is not None:
                            gate_errors_2q.append(p.value)

            hw_info.update({
                "basis_gates": backend.basis_gates,
                "mean_1q_error": round(sum(gate_errors_1q) / len(gate_errors_1q), 6) if gate_errors_1q else None,
                "mean_2q_error": round(sum(gate_errors_2q) / len(gate_errors_2q), 6) if gate_errors_2q else None,
                "mean_1q_fidelity": round(1 - sum(gate_errors_1q) / len(gate_errors_1q), 6) if gate_errors_1q else None,
                "mean_2q_fidelity": round(1 - sum(gate_errors_2q) / len(gate_errors_2q), 6) if gate_errors_2q else None,
                "mean_T1_us": round(sum(t1_vals) / len(t1_vals) * 1e6, 1) if t1_vals else None,
                "mean_T2_us": round(sum(t2_vals) / len(t2_vals) * 1e6, 1) if t2_vals else None,
                "characterisation_date": str(props.last_update_date) if props.last_update_date else "unknown",
            })
            print(f"      1q fidelity: {hw_info.get('mean_1q_fidelity')} | 2q fidelity: {hw_info.get('mean_2q_fidelity')}")
    except Exception as e:
        print(f"      [WARNING] Could not fetch complete characterisation: {e}")

    print(f"\n[4/5] Transpiling and executing {len(CIRCUITS)} circuits ({SHOTS} shots each)...")
    results_raw = {}
    t_start_global = time.time()

    for circ_name, qc in CIRCUITS.items():
        print(f"      -> {circ_name} ...", end=" ", flush=True)
        t0 = time.time()
        try:
            qc_t = transpile(qc, backend=backend, optimization_level=1)
            with Session(backend=backend) as session:
                sampler = Sampler(mode=session)
                job = sampler.run([qc_t], shots=SHOTS)
                result = job.result()

            elapsed = round(time.time() - t0, 2)
            pub_result = result[0]
            counts_dict = {}
            try:
                bit_arr = pub_result.data.c
                raw_counts = bit_arr.get_counts()
                counts_dict = {k: v for k, v in raw_counts.items()}
            except AttributeError:
                for cr_name in vars(pub_result.data):
                    try:
                        ba = getattr(pub_result.data, cr_name)
                        counts_dict = ba.get_counts()
                        break
                    except Exception:
                        pass

            meta = CIRCUIT_META[circ_name]
            fidelity_measured = meta["ideal_fn"](counts_dict, SHOTS)
            top3 = sorted(counts_dict.items(), key=lambda x: -x[1])[:3]
            top3_fmt = {k: round(v / SHOTS, 4) for k, v in top3}

            results_raw[circ_name] = {
                "status": "completed",
                "job_id": str(job.job_id()),
                "shots": SHOTS,
                "turnaround_s": elapsed,
                "measured_fidelity": round(fidelity_measured, 4),
                "top3_outcomes": top3_fmt,
                "raw_counts_partial": dict(top3),
            }
            print(f"done ({elapsed}s) fidelity={fidelity_measured:.4f}")
        except Exception as e:
            elapsed = round(time.time() - t0, 2)
            print(f"FAILED ({elapsed}s): {e}")
            results_raw[circ_name] = {
                "status": "failed",
                "error": str(e),
                "elapsed_s": elapsed,
            }

    t_total = round(time.time() - t_start_global, 1)
    print(f"\n      All circuits finished in {t_total}s.")

    print("\n[5/5] Comparing against EQOS Eq. 4 theoretical model...")
    f1q = hw_info.get("mean_1q_fidelity") or 0.9990
    f2q = hw_info.get("mean_2q_fidelity") or 0.9900
    f_sp = 0.990

    eq4_predictions = {}
    for cname, meta in CIRCUIT_META.items():
        pred = eqos_eq4_fidelity(meta["n_1q"], meta["n_2q"], meta["n_meas"], f1q, f2q, f_sp)
        meas = results_raw.get(cname, {}).get("measured_fidelity")
        err_pp = round((pred - meas) * 100, 2) if meas is not None else None
        err_rel = round((pred - meas) / meas * 100, 2) if meas else None
        eq4_predictions[cname] = {
            "n_1q": meta["n_1q"],
            "n_2q": meta["n_2q"],
            "n_meas": meta["n_meas"],
            "eq4_prediction": round(pred, 4),
            "measured_fidelity": meas,
            "error_pp": err_pp,
            "error_relative_pct": err_rel,
        }

    output = {
        "experiment": "EQOS IBM Quantum Hardware Validation",
        "timestamp": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "platform": f"IBM Quantum ({CHANNEL})",
        "api_target": f"real hardware — {bname}",
        "shots_per_job": SHOTS,
        "total_jobs": len(CIRCUITS),
        "total_elapsed_s": t_total,
        "backend_characterisation": hw_info,
        "circuits": results_raw,
        "eq4_model_comparison": eq4_predictions,
    }

    os.makedirs(os.path.dirname(OUTFILE), exist_ok=True)
    with open(OUTFILE, "w") as f:
        json.dump(output, f, indent=2, default=str)

    print(f"\n[OK] Results saved -> {OUTFILE}")

    print("\n" + "=" * 70)
    print(f"{'Circuit':<14} {'Meas. Fidelity':>15} {'Eq.4 Pred.':>12} {'Error (pp)':>11}")
    print("-" * 70)
    for cname in CIRCUITS:
        r = results_raw.get(cname, {})
        p = eq4_predictions.get(cname, {})
        mf = f"{r.get('measured_fidelity', 'N/A'):.4f}" if r.get("measured_fidelity") is not None else "FAIL"
        eq4 = f"{p.get('eq4_prediction', 0):.4f}"
        err = f"{p.get('error_pp', 'N/A'):+.1f}" if p.get("error_pp") is not None else "-"
        print(f"{cname:<14} {mf:>15} {eq4:>12} {err:>11}")
    print("=" * 70)


if __name__ == "__main__":
    main()
