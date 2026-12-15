# EQOS: An Energy-Aware Resource Scheduling Framework for Hybrid Quantum–HPC Grid Environments

---

## 📌 Overview

This repository contains the authoritative, frozen code, parameters, and experimental results for the revised manuscript:

> **"EQOS: An Energy-Aware Resource Scheduling Framework for Hybrid Quantum–HPC Grid Environments"**  
> *Authors:* Bhanwar Gupta and Sanjeev Rana  
---

## 🔬 Core Manuscript Results & Parameters

### 1. Headline Numbers
- **Per-Job Attributed Energy Savings**: **1.0%–78.9%** against energy-blind baselines (energy-weighted: **0.007%–44%**).
- **Cost & Turnaround Overhead**: **2.6%** premium over Cost-first, **2.3%** premium over Time-first.
- **Hardware-Calibrated Error Rates**: Scaling two-qubit errors to measured IBM levels cuts savings against Fidelity-first **to 36%**.
- **Synthetic Stress Benchmark (Config B)**: Savings vs Cost-first and Time-first reach **45.9%** and **29.8%**, at premiums of **165%** and **42%**.
- **Predictive-EQOS Uncertainty Robustness**: Pooled hardware-only degradation gap is **0.1%**, **2.1%**, and **4.9%** under 10%, 20%, and 35% estimation noise.
- **Decision Latency**: **$\approx 1\text{ ms}$** at 500 candidate machines.

---

## 📁 Repository Structure

```text
EQOS-JGC-Submission-Update/
├── README.md                      # Primary documentation & verification guide
├── CITATION.cff                   # Citation metadata (Journal of Grid Computing)
├── config/
│   └── params.json                # Authoritative Table 4 & Table 5 parameters
├── src/
│   ├── run_all_experiments.py     # Master frozen reference pipeline (Block R + A4-A17)
│   ├── check_frozen_vs_submitted.py # Parameter validation script against Table 4/5
│   └── common.py                  # Self-contained import loader (zero external path dependencies)
├── latex/
│   ├── main.tex                   # Clean JGC Springer Nature manuscript source
│   ├── references.bib             # Bibliography
│   ├── rerun_values.tex           # Parameter and result macros
│   ├── sn-jnl.cls                 # Springer Nature LaTeX document class
│   └── sn-mathphys.bst            # Springer Nature bibliography style
├── results/                       # Master frozen result files matching manuscript
│   ├── master_results.json
│   ├── a6_family_level_tables.csv
│   ├── a8_accounting_sensitivity.csv
│   ├── a12_configB.csv
│   └── a16_latency.csv
└── docs/
    ├── DELETION_AND_UPDATE_MANIFEST.md
    └── CORRECTED_MANUSCRIPT_ALIGNMENT.md
```

---

## ⚡ Quick Start & Verification

### 1. Verify Parameters Against Manuscript Table 4 & Table 5
```bash
python3 src/check_frozen_vs_submitted.py config/params.json
```
Expected output:
```text
== 1. Backend parameters: frozen vs submitted Table 4 ==
  SC-A-fast      P     submitted=26000     frozen=26000     ok
  ...
== 2. Circuit counts: frozen vs submitted Table 5 ==
  QFT        submitted=(5, 47, 26, 5)  frozen[QFT]=(5, 47, 26, 5)  ok
  ...
== 3. Implied ACTIVE power on SC-A-fast ==
  mean implied active power = 1534 W  -> PASS
RESULT: all checks passed
```

### 2. Run the Full Frozen Reference Pipeline
```bash
python3 src/run_all_experiments.py
```

---

## 📜 Citation

```bibtex
@article{gupta2026eqos,
  title={EQOS: An Energy-Aware Resource Scheduling Framework for Hybrid Quantum--HPC Grid Environments},
  author={Gupta, Bhanwar and Rana, Sanjeev},
  journal={Journal of Grid Computing},
  year={2026},
  publisher={Springer Nature}
}
```
