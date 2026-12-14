# EQOS: An Energy-Aware Resource Scheduling Framework for Hybrid Quantum–HPC Grid Environments

[![Journal: Journal of Grid Computing](https://img.shields.io/badge/Journal-Journal%20of%20Grid%20Computing-orange.svg)](https://www.springer.com/journal/10723)
[![Publisher: Springer Nature](https://img.shields.io/badge/Publisher-Springer%20Nature-blue.svg)](https://link.springer.com/)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%20%7C%203.10%20%7C%203.11%20%7C%203.12-blue.svg)](https://www.python.org/downloads/)
[![Validation](https://img.shields.io/badge/Validation-Table%204%2F5%20Verified-brightgreen.svg)](src/check_frozen_vs_submitted.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## 📌 Overview

This repository contains the authoritative, frozen code, parameters, and experimental results for the revised manuscript:

> **"EQOS: An Energy-Aware Resource Scheduling Framework for Hybrid Quantum–HPC Grid Environments"**  
> *Authors:* Bhanwar Gupta and Sanjeev Rana  
> *Target Journal:* **Journal of Grid Computing** (Springer Nature)  
> *Submission ID:* `1337e9d4-32aa-4c57-ac7f-59f27ad7030a`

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
