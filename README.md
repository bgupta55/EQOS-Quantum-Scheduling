# EQOS: Energy-Aware Quantum Orchestration and Scheduling for Hybrid Quantum–HPC Workloads

[![Python 3.9+](https://img.shields.io/badge/python-3.9%20%7C%203.10%20%7C%203.11%20%7C%203.12-blue.svg)](https://www.python.org/downloads/)
[![Qiskit](https://img.shields.io/badge/Qiskit-1.0%2B-6929C4.svg)](https://qiskit.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Reproducibility](https://img.shields.io/badge/Reproducibility-100%25%20Verified-brightgreen.svg)](docs/REPRODUCIBILITY.md)
[![Validation](https://img.shields.io/badge/Validation-11%2F11%20Passing-success.svg)](tests/test_validate.py)

---

## 📌 Executive Summary

Superconducting quantum computers require massive, constant cryogenic cooling and control-electronics power (**~10–26 kW**) simply to remain operational, largely independent of whether gates are actively being executed. In contrast, existing quantum cloud schedulers optimize purely for fidelity, execution time, financial cost, or queue latency—**none explicitly accounts for physical energy consumption**.

**EQOS** (*Energy-aware Quantum Orchestration and Scheduling*) is the first resource allocation framework for hybrid quantum–HPC workloads that formulates energy optimization as a primary scheduling objective while strictly enforcing user fidelity and precision requirements.

```
+-----------------------------------------------------------------------------------------+
|                                    EQOS ARCHITECTURE                                    |
|                                                                                         |
|   +------------------------+           +--------------------------------------------+   |
|   |   Quantum Workload     |           |          Target Accuracy / Fidelity        |   |
|   |  - 11 Circuit Families |           |             Threshold tau in (0, 1]        |   |
|   |  - 4 to 20 Qubits      |           +---------------------+----------------------+   |
|   +-----------+------------+                                 |                          |
|               |                                              |                          |
|               +----------------------+-----------------------+                          |
|                                      |                                                  |
|                                      v                                                  |
|                   +--------------------------------------+                              |
|                   |           EQOS SCHEDULER             |                              |
|                   |  1. Candidate Space Generation       |                              |
|                   |  2. Fidelity & Precision Filter      |                              |
|                   |  3. Attributed Energy Minimization   |                              |
|                   +------------------+-------------------+                              |
|                                      |                                                  |
|             +------------------------+------------------------+                         |
|             |                        |                        |                         |
|             v                        v                        v                         |
|   +-------------------+    +-------------------+    +-------------------+               |
|   |   Superconducting |    |    Trapped-Ion    |    |   Classical HPC   |               |
|   |     SC-A / SC-B   |    |       TI-C        |    |    SIM-fallback   |               |
|   |  (26 kW / 11 kW)  |    |      (6 kW)       |    |      (350 W)      |               |
|   +-------------------+    +-------------------+    +-------------------+               |
+-----------------------------------------------------------------------------------------+
```

---

## 🔬 Key Scientific Contributions

1. **C1 — Calibrated Energy & Fidelity Model**: Grounded against empirical measurements from Google's Sycamore processor (26 kW cryogenic baseline; *Nature 2019*), IonQ Forte (5–6 kW trapped-ion baseline; *Knitter et al. 2026*), and published sub-Kelvin active pulse energy models.
2. **C2 — EQOS Optimal Policy & Theoretical Dominance**: Formulates minimum-attributed-energy scheduling over a discrete candidate space. By structural construction (**Property 1**), EQOS is mathematically guaranteed to use no more energy than any energy-blind baseline on the same feasible set.
3. **C3 — Predictive-EQOS & Robustness under Estimation Uncertainty**: Evaluates the realistic open question of how much energy advantage survives when execution energy is estimated with noise ($\sigma \in [0.05, 0.35]$). Paired significance testing with FDR correction confirms savings remain robust up to $\pm 20\%$ estimation error.
4. **C4 — 11 Quantum Benchmark Circuit Workloads**: Comprehensive benchmark suite spanning 4 to 20 qubits (QFT, Grover, VQE, QAOA, Bernstein-Vazirani, Deutsch-Jozsa, Random, etc.).
5. **C5 — 4 Diverse Hardware & Simulator Archetypes**: SC-A-fast, SC-B-lowpower, TI-C-precise, and SIM-fallback spanning heterogeneous trade-offs between gate duration, error rates, and cryogenic baselines.
6. **C6 — 100% Reproducible Artifact**: Fully deterministic pipeline (seeded RNGs), 11-point mathematical validation gate, complete datasets, figure generators, and live IBM Quantum / IonQ hardware runners.

---

## 📂 Repository Structure

```
EQOS-Quantum-Scheduling/
├── README.md                      # Primary project documentation and quick-start guide
├── LICENSE                        # Open-source MIT License
├── CITATION.cff                   # Citation metadata for academic publications
├── requirements.txt               # Pinned Python package dependencies
├── setup.py                       # Package setup configuration
├── pyproject.toml                 # Modern PEP 517 build configuration
├── reproduce_all.sh               # One-command full reproduction script
├── config/
│   └── backends.json              # Backend hardware parameter specifications
├── docs/
│   ├── ARCHITECTURE.md            # Detailed mathematical formulations and proofs
│   ├── CALIBRATION_GUIDE.md       # Empirical literature calibration anchors
│   ├── EXPERIMENTAL_RESULTS.md    # Tabular summary of baseline and noise results
│   └── REPRODUCIBILITY.md         # Step-by-step reproduction instructions
├── src/
│   ├── __init__.py                # Package initialization and exports
│   ├── energy_model.py            # Hardware energy, cryogenic power, and fidelity models
│   ├── scheduler.py               # EQOS, Predictive-EQOS, and 6 baseline policies
│   ├── benchmarks.py              # 11 Quantum circuit workload generators (4-20 qubits)
│   ├── run_experiments.py         # Main multi-layer experiment execution pipeline
│   ├── stats_analysis.py          # Statistical significance tests (paired t-test, FDR, CI)
│   ├── validate_energy_model.py   # Ground-truth literature validation checks
│   ├── make_figures.py            # Publication figure generator (PDF/PNG)
│   ├── make_revision_figures.py   # Revision diagnostic and sensitivity figures
│   ├── experiment_e1_marginal_attributed.py # Marginal vs attributed energy accounting
│   ├── experiment_e2_cluster_aware.py       # Cluster-aware LOFO cross-validation
│   ├── experiment_e3_close_energy.py        # Close-energy robustness & rank inversion
│   ├── experiment_e4_cipollini_baseline.py  # Baseline comparisons (Cipollini et al.)
│   ├── experiment_shot_accuracy.py          # Shot allocation & precision trade-offs
│   ├── experiment_shot_audit.py             # Shot count escalation audits
│   ├── learned_predictor_experiment.py      # ML/Learned energy predictor evaluation
│   ├── scheduler_latency_experiment.py      # Sub-millisecond scheduler latency benchmarks
│   ├── ibm_quantum_hardware_experiment.py   # Live IBM Quantum hardware runner (via env vars)
│   └── ionq_hardware_experiment.py          # Live IonQ API / simulator runner (via env vars)
├── experiments_r2/                # Targeted revision experiment modules (exp00 to exp10)
│   ├── common.py
│   ├── exp00_counts.py ... exp10_open_items.py
├── tests/
│   ├── __init__.py
│   └── test_validate.py           # 11-point mathematical and physical validation suite
├── results/                       # Pre-computed and reproducible result files (JSON / CSV / CSV.GZ)
└── figures/                       # Publication-ready vector (.pdf) and raster (.png) figures
```

---

## ⚡ Quick Start

### 1. Installation

```bash
# Clone repository
git clone https://github.com/your-org/EQOS-Quantum-Scheduling.git
cd EQOS-Quantum-Scheduling

# Set up virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
pip install -e .
```

### 2. Run the Automated Validation Suite

Before running experiments, execute the 11-point validation gate:

```bash
python3 tests/test_validate.py
```

Expected output:
```text
[PASS] EQOS reduces to global-min-energy when tau=0 (sanity anchor)
[PASS] EQOS chosen-energy is monotonically non-decreasing in fidelity threshold
[PASS] All energy/fidelity/time/cost estimates within valid physical ranges
[PASS] EQOS result matches independent brute-force scan for all benchmarks x 3 thresholds
[PASS] EQOS energy is <= every energy-blind baseline's energy on every feasible job
[PASS] Grover circuit amplifies marked state above uniform baseline (1/16=0.0625)
[PASS] QFT(H|0>) output distribution close to uniform (max deviation < 0.03)
[PASS] Predictive-EQOS matches true EQOS when prediction noise -> 0
[PASS] Predictive-EQOS (15% noise) mean realized energy >= true EQOS, gap statistically present
[PASS] At least 8 benchmark workloads implemented (CFP asks for 8-10)
[PASS] At least 3 distinct backend archetypes implemented

11 passed, 0 failed.
```

---

## 📊 Running EQOS in Python

```python
from eqos import EnergyModel, eqos_schedule, predictive_eqos_schedule, run_all_policies
from eqos.benchmarks import qft_circuit, grover_circuit

# Initialize calibrated energy model and candidate backends
model = EnergyModel()
backends = ["SC-A-fast", "SC-B-lowpower", "TI-C-precise", "SIM-fallback"]

# Generate benchmark circuit (e.g., 5-qubit QFT)
circuit_profile, qiskit_qc = qft_circuit(n_qubits=5)

# 1. Execute exact EQOS scheduling with target fidelity threshold tau=0.85
decision = eqos_schedule(model, circuit_profile, backends, fidelity_threshold=0.85)

print(f"Selected Backend: {decision.backend}")
print(f"Optimal Shots:    {decision.shots}")
print(f"Estimated Energy: {decision.energy_j:.4f} Joules")
print(f"Estimated Fid:    {decision.est_fidelity:.4f}")
print(f"Wall Time:        {decision.wall_time_s:.4f} s")

# 2. Compare against all baseline policies on the same workload
comparison = run_all_policies(model, circuit_profile, backends, fidelity_threshold=0.85)
for res in comparison:
    print(f"Policy: {res.policy:<18} | Backend: {res.backend:<14} | Energy: {res.energy_j:>10.2f} J | Feasible: {res.feasible}")
```

---

## 📈 Empirical Results Summary

### 1. Energy Savings Against Baseline Policies (Deterministic Layer 1)

| Baseline Policy | Energy Savings by EQOS (Hardware-Only) | Energy Savings by EQOS (Hardware + Sim) |
| :--- | :---: | :---: |
| **Fidelity-first** (e.g., MQT-Predictor / QFOR) | **93.4%** | **99.9%** |
| **MinQueueWait-Greedy** (Least-busy) | **78.9%** | **84.2%** |
| **Balanced** (Multi-objective blend) | **68.2%** | **78.4%** |
| **Time-first** (Shortest execution time) | **59.3%** | **59.3%** |
| **RoundRobin-Feasible** | **33.4%** | **95.1%** |
| **Cost-first** (Lowest cloud cost) | **6.4%** | **98.2%** |

### 2. Robustness Under Prediction Uncertainty (Predictive-EQOS Layer 3)

| Prediction Noise ($\sigma$) | Mean Realized Penalty | Statistical Significance | Robustness Status |
| :---: | :---: | :---: | :---: |
| **5%** | **0.00%** | $p > 0.05$ | Zero practical impact |
| **10%** | **0.21%** | $p = 0.012$ | 99.8% of advantage preserved |
| **15%** | **1.14%** | $p < 0.001$ | 98.8% of advantage preserved |
| **20%** | **3.10%** | $p < 0.001$ | 96.9% of advantage preserved |
| **35%** | **6.23%** | $p < 0.001$ | > 93% of advantage preserved |

---

## 🔄 Full Reproduction Pipeline

To reproduce all JSON/CSV results, statistical significance tables, and vector figures:

```bash
chmod +x reproduce_all.sh
./reproduce_all.sh
```

Or execute sequentially:

```bash
# 1. Validation suite
python3 tests/test_validate.py

# 2. Main multi-layer experiments
python3 src/run_experiments.py

# 3. Statistical hypothesis testing & table generation
python3 src/stats_analysis.py

# 4. Energy model literature cross-check
python3 src/validate_energy_model.py

# 5. Generate publication figures
python3 src/make_figures.py
python3 src/make_revision_figures.py
```

All generated outputs will be written to `results/` and `figures/`.

---

## 🔐 Hardware Execution (Zero Hardcoded Secrets)

All hardware runners strictly use environment variables for authentication. No credentials or API keys are stored in source code.

### Running on Real IBM Quantum Hardware
```bash
export IBM_QUANTUM_TOKEN="<your_ibm_quantum_api_token>"
# Optional (for IBM Cloud accounts):
# export IBM_QUANTUM_INSTANCE_CRN="<your_instance_crn>"
# export IBM_QUANTUM_CHANNEL="ibm_cloud"

python3 src/ibm_quantum_hardware_experiment.py
```

### Running on IonQ Hardware / Simulators
```bash
export IONQ_API_KEY="<your_ionq_api_key>"

python3 src/ionq_hardware_experiment.py
```

---

## 📜 Citation

If you use EQOS or its calibrated energy models in your research, please cite:

```bibtex
@article{gupta2026eqos,
  title={EQOS: Energy-Aware Quantum Orchestration and Scheduling for Hybrid Quantum--HPC Workloads},
  author={Gupta, Bhanwar and Rana, Sanjeev},
  journal={Future Generation Computer Systems},
  year={2026},
  publisher={Elsevier}
}
```

---

## 📄 License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.
