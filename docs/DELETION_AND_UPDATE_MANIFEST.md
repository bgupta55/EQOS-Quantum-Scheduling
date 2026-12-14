# EQOS Manifest: Root Cause Analysis, New Files, and Deletions

This document details the root causes of discrepancy between the previous draft folder and the submitted revision manuscript, lists all newly prepared files in this update package, and provides the exact file cleanup/deletion instructions.

---

## 1. Root Cause Debug Analysis

| Dimension | Previous Repository Artifact (`paper-v10_re`) | Submitted JGC Revision Package (`MAJOR_REVISION_JGC` / `paper_v5`) | Root Cause of Failure |
| :--- | :--- | :--- | :--- |
| **Target Journal** | *Future Generation Computer Systems* (Elsevier `elsarticle`) | *Journal of Grid Computing* (Springer Nature `sn-jnl`) | The repository was using an obsolete Elsevier template instead of the active Springer Nature submission format. |
| **Manuscript Title** | "EQOS: Energy-Aware Quantum Orchestration and Scheduling for Hybrid Quantum–HPC Workloads" | "EQOS: An Energy-Aware Resource Scheduling Framework for Hybrid Quantum–HPC Grid Environments" | Old working title was retained in `README.md`, `CITATION.cff`, and LaTeX files. |
| **Hardware & Gate Parameters (Table 4 & 5)** | Legacy unscaled values (e.g., $t_1=35\text{ ns}, t_2=300\text{ ns}, e_r=1800\ \mu\text{J}$) | Calibrated frozen values ($t_1=13\text{ ns}, t_2=60\text{ ns}, e_r=16\ \mu\text{J}$, active power $\approx 1534\text{ W}$) | The old `energy_model.py` used placeholder values that violated the paper's $1,000–2,000\text{ W}$ active power validation target. |
| **Headline Result Numbers** | Old un-reconciled numbers (e.g., 93.4% vs Fidelity-first, 59.3% vs Time-first) | Verified JGC revision numbers (1.0–78.9% per-job savings; 0.007–44% energy-weighted; 0.1%, 2.1%, 4.9% noise gaps) | Schedulers and results in the old folder were computed with disparate parameters and unconstrained shot grids. |
| **Script Import Failures** | `common.py` hardcoded `REF_PATH = WS / "MAJOR_REVISION_JGC" / ...` | Self-contained package loading relative to the repository | Standalone clones failed with `FileNotFoundError` / `ImportError` on any machine without the absolute local directory path. |

---

## 2. Contents of this Update Folder (`EQOS-JGC-Submission-Update/`)

This folder contains ONLY the updated, corrected, and self-contained files that must be placed in the final repository:

```
EQOS-JGC-Submission-Update/
├── config/
│   └── params.json               # Full frozen parameter specifications (Table 4 & Table 5)
├── src/
│   ├── run_all_experiments.py    # Master frozen reference pipeline (Block R + A4-A17)
│   ├── check_frozen_vs_submitted.py # Automated parameter verification against Table 4/5
│   └── common.py                 # Self-contained import loader (zero external path dependencies)
├── latex/
│   ├── main.tex                  # Clean JGC Springer Nature manuscript source
│   ├── references.bib            # Bibliography database
│   ├── rerun_values.tex          # Macro values matching manuscript tables
│   ├── sn-jnl.cls                # Springer Nature LaTeX document class
│   └── sn-mathphys.bst           # Springer Nature bibliography style
├── results/                      # Exact JGC revision results (results_v5)
│   ├── master_results.json
│   ├── anchor_test_results.json
│   ├── a4_precision_full_rerun.csv
│   ├── a6_family_level_tables.csv
│   ├── a6_wilcoxon_results.json
│   ├── a7_e85_results.json
│   ├── a8_accounting_sensitivity.csv
│   ├── a8_idle_share.csv
│   ├── a9_queue_idle_savings.csv
│   ├── a12_configB.csv
│   ├── a13_close_pairs.csv
│   ├── a16_latency.csv
│   └── PARAM_CHANGELOG.csv
└── docs/
    ├── DELETION_AND_UPDATE_MANIFEST.md
    └── CORRECTED_MANUSCRIPT_ALIGNMENT.md
```

---

## 3. Files to Delete / Clean Up from Previous Repository

To ensure a pristine, conflict-free repository matching the manuscript, remove the following legacy files from the old repo:

1. **Delete Obsolete Elsevier LaTeX Files:**
   - `latex/elsarticle.cls`
   - `latex/elsarticle-num.bst`
   - `latex/main.aux`, `latex/main.bbl`, `latex/main.log`, etc.
2. **Delete Old Parameters & Script:**
   - `src/energy_model.py` (legacy uncalibrated parameters)
   - `src/scheduler.py` (legacy unconstrained policy)
   - `src/run_experiments.py` (legacy simulation loop)
3. **Delete External-Path-Dependent Modules:**
   - Old `experiments_r2/common.py` (contained hardcoded `WS / "MAJOR_REVISION_JGC"` path)
4. **Update Documentation & Metadata:**
   - Replace old `README.md`, `CITATION.cff`, and `docs/` with the JGC-aligned versions provided here.
