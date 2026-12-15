# EQOS: An Energy-Aware Resource Scheduling Framework for Hybrid Quantum–HPC Grid Environments


This repository contains the frozen code, parameters and result files for the revised manuscript (major revision, `paper_v5`, clean version v55):

> **"EQOS: An Energy-Aware Resource Scheduling Framework for Hybrid Quantum–HPC Grid Environments"**  
> *Authors:* Bhanwar Gupta and Sanjeev Rana  

**What EQOS is.** QPUs are entering grid and cloud pools alongside HPC resources, yet none of the twelve quantum schedulers reviewed in the paper uses energy to select a backend. EQOS is a **single-job placement policy**: it picks the feasible (backend, shot-count) pair with the lowest **attributed energy** (active energy plus the backend's idle power shared by execution time), subject to fidelity and shot-precision constraints. Predictive-EQOS (P-EQOS) makes the same choice from a noisy or learned energy prediction and reports the true energy of the chosen candidate.

**What it is not.**
- *Attributed energy is not facility electricity.* It suits chargeback and carbon allocation. On a fixed, always-on fleet, placement changes facility energy by at most 0.002%.
- EQOS is **not** a deployed scheduler service, Slurm plugin or Qiskit Runtime integration. It is evaluated through a model and compiled circuits; the model is not validated per job against measured energy.
- By construction EQOS never uses more attributed energy than any policy that chooses from the same feasible set (Property 1). The savings below are therefore reported as measurements, not hypothesis tests.

---

## 🔬 Core Manuscript Results & Parameters

### 1. Headline Numbers

Evaluation: eleven compiled circuits (4–20 qubits), four backend profiles (SC-A-fast, SC-B-lowpower, TI-C-precise, SIM-fallback), three accuracy thresholds τ ∈ {0.5, 0.7, 0.85}, shot options S = {256, 512, 1024}, 100 jittered variants per circuit and threshold (3,300 instances per scenario; 3,143 precision-feasible in the hardware-only scenario).

- **Per-job attributed energy savings**: **1.0%–78.9%** against energy-blind baselines (energy-weighted: **0.007%–44%**).
- **Cost & turnaround overhead**: **2.6%** above Cost-first, **2.3%** above Time-first.
- **Hardware-calibrated error rates**: scaling two-qubit errors to measured IBM levels (×4) cuts the saving against Fidelity-first **to 36%**.
- **Synthetic stress benchmark (Config B, five backends)**: savings against Cost-first and Time-first reach **45.9%** and **29.8%**, at premiums of **165%** and **42%**.
- **Random fleets (1,000 fleets, 3–8 backends)**: the median saving against Cost-first is about **1%** when energy and price are strongly correlated (ρ = 0.9) and rises to 36%, 76% and 90% at ρ = 0.5, 0 and −0.5.
- **Predictive-EQOS robustness**: pooled hardware-only gap of **0.1%**, **2.1%** and **4.9%** at 10%, 20% and 35% prediction error. Gradient boosting trained on held-out families caused **no decision flips**; plain linear regression flips 38.5% of decisions because it extrapolates to negative energy.
- **Closely matched backends**: flips are frequent (26–46% at 5% separation), but each flip costs at most the separation. A closed form for the flip probability is given in the paper.
- **Facility view**: under marginal accounting the rankings change; on an always-on fleet placement alters facility energy by **at most 0.002%**.
- **Hardware cross-check**: on `ibm_kingston` the SC-A profile over-predicts success by **up to 24 points**.
- **Decision latency**: **≈ 1 ms** (1.01 ms) at 500 candidate machines; linear in pool size.

### 2. Table-by-Table Reference (hardware-only, N = 3,143)

| Baseline | Mean per-job saving (95% family-level CI) | Pooled saving |
| :--- | :--- | :--- |
| Fidelity-first | 78.94% (53.98–93.17) | 44.3% |
| Cost-first | 4.54% (0–10.28) | 8.3% |
| Time-first | 1.02% (0–2.28) | 0.007% |
| Balanced (= Cost-first here) | 4.54% (0–10.28) | 8.3% |
| MinQueueWait-Greedy (= Time-first here) | 1.02% (0–2.28) | 0.007% |
| RoundRobin-Feasible | 33.40% (21.91–40.85) | 19.5% |
| EDP (energy-aware) | 0.84% | 0.005% |

With a classical simulator available, every energy-aware policy selects SIM-fallback for these small circuits; EQOS saves 63.36% against RoundRobin-Feasible and ties all others.

---


## 📁 Repository Structure

```text
EQOS-Quantum-Scheduling/
├── README.md                      # Primary documentation & verification guide
├── CITATION.cff                   # Citation metadata (Journal of Grid Computing)
├── LICENSE                        # MIT
├── reproduce_all.sh               # Legacy end-to-end script (Layer 1–3 pipeline, see note below)
├── requirements.txt / pyproject.toml / setup.py
├── config/
│   ├── params.json                # Frozen backend (Table 4) and circuit (Table 5) parameters
│   └── backends.json
├── src/
│   ├── run_all_experiments.py     # Frozen reference model + Block R / A4–A17 experiments
│   ├── check_frozen_vs_submitted.py # Validates params.json against the submitted tables
│   ├── common.py                  # Self-contained import loader
│   ├── energy_model.py, scheduler.py, benchmarks.py   # Layered pipeline (Layer 1–3)
│   ├── run_experiments.py, stats_analysis.py, validate_energy_model.py
│   ├── experiment_e1…e4_*.py      # Marginal accounting, cluster-aware stats, close-energy, Cipollini baseline
│   ├── experiment_shot_*.py, scheduler_latency_experiment.py, learned_predictor_experiment.py
│   ├── ibm_quantum_hardware_experiment.py, ionq_hardware_experiment.py   # optional live runs
│   └── make_figures.py, make_revision_figures.py
├── experiments_r2/                # Revision experiments EXP-00 … EXP-10 (see map above)
├── tests/
│   └── test_validate.py           # Validation suite
├── latex/                         # Manuscript source = paper_v5 clean version (v55)
│   ├── main.tex, references.bib, rerun_values.tex
│   ├── sn-jnl.cls, sn-mathphys.bst
│   └── figures/                   # Manuscript figures (fig1, 5, 8–13)
├── figures/                       # Generated figures (PDF + PNG)
├── results/                       # Frozen result files (JSON / CSV) matching the manuscript
│   ├── master_results.json
│   ├── a4_*, a6_*, a7_*, a8_*, a9_*, a10_*, a12_*, a13_*, a16_*, a17_*   # revision experiments
│   ├── e1_* … e4_*                # marginal, cluster re-analysis, close-energy, Cipollini baseline
│   ├── layer1/2/3_*               # circuit-grounded, Monte Carlo, noise-sweep outputs
│   └── reproduction_scorecard.csv, AUDIT_ANSWERS_v2.md
└── docs/                          # ARCHITECTURE, CALIBRATION_GUIDE, REPRODUCIBILITY, manifests
```

---

## ⚡ Quick Start & Verification

### 0. Environment
```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt     # qiskit, qiskit-aer, numpy, scipy, pandas, matplotlib, requests
```
The revision experiments additionally use `scikit-learn` (EXP-01).

### 1. Verify Parameters Against the Manuscript Tables
```bash
python3 src/check_frozen_vs_submitted.py config/params.json
```
Expected output (abridged):
```text
== 1. Backend parameters: frozen vs submitted Table 4 ==
  SC-A-fast      P     submitted=26000     frozen=26000     ok
  ...
== 2. Circuit counts: frozen vs submitted Table 5 ==
  QFT        submitted=(5, 47, 26, 5)  frozen[QFT]=(5, 47, 26, 5)  ok
  ...
== 3. Implied ACTIVE power on SC-A-fast ==
  mean implied active power = 1534 W  -> PASS
== 4. Independent re-simulation of the frozen study (hardware-only) ==
RESULT: all checks passed
```
Section 4 of this check is an independent re-simulation and reports slightly different counts than the manuscript pipeline (3,140 vs 3,143 feasible instances); the manuscript numbers come from `run_all_experiments.py`.

### 2. Run the Frozen Reference Pipeline
```bash
python3 src/run_all_experiments.py
```
Outputs are written to `src/results_v5/`. The committed files in `results/` are the frozen copies used for the manuscript.

### 3. Run the Validation Suite
```bash
python3 tests/test_validate.py
```
`tests/test_validate.py` covers the layered pipeline (`src/energy_model.py`, `src/scheduler.py`), including EQOS reducing to the global minimum at τ = 0 and Qiskit Aer checks of Grover and QFT. The frozen reference pipeline writes its own 16-check log to `results/a17_validation_log.txt` (16/16 pass), including 0 violations of Property 1 in 7,735 per-instance comparisons and 0 Round-robin picks outside the precision-feasible set.

### 4. Revision Experiments (EXP-01 … EXP-10)
```bash
cd experiments_r2
python3 exp01_lofo.py              # leave-one-family-out predictors
python3 exp02_regret_closedform.py # noise-sweep regret, close-backend closed form
python3 exp06_accounting.py        # accounting conventions & facility simulation
python3 exp08_random_fleets.py     # 1,000 random fleets
python3 exp09_calibrate.py && python3 exp09_wide_shallow.py   # simulator comparison
```
Results are written to `results/`. `exp09_wide_shallow.py` needs the calibration file produced by `exp09_calibrate.py` first.

> **Reproducibility notes**
> - `exp00_*`, `exp02_partB2_replication.py`, `exp04_offline.py`, `exp10_open_items.py` and parts of `exp02_regret_closedform.py` read files from the authors' original working directories (`paper-v10_re`, `MAJOR_REVISION_JGC/pending_v5`), referenced through `WS` in `experiments_r2/common.py`. They are provided for audit and will not run on a bare clone unless those inputs are supplied. The stored hardware runs (IBM, IonQ noise-model) are re-analysed offline; no new hardware jobs are submitted.
> - `reproduce_all.sh` and `docs/EXPERIMENTAL_RESULTS.md` describe the earlier Layer 1–3 pipeline. Its figures (e.g. 93.4% vs. Fidelity-first) predate the frozen parameters and are **superseded** by the numbers in this README and the manuscript.

### 5. Build the Manuscript
```bash
cd latex
pdflatex main.tex && bibtex main && pdflatex main.tex && pdflatex main.tex
```

---

## ⚠️ Scope and Limitations (as stated in the paper)

- Energy and fidelity are **modelled, not measured per job**. Only the SC-A-fast idle power is anchored to a measurement; gate times, energies and error rates are illustrative inputs. The profile errors are 3.6–4.1× below measured IBM means, and savings against Fidelity-first depend strongly on them.
- The SC-A profile over-predicts success on `ibm_kingston` (up to 24 points). The hardware check uses single runs on two IBM devices and a noise-model simulation for IonQ, with device-wide mean error rates.
- The study places **one job at a time** with fixed queue waits. Multi-job admission, fairness, precedence constraints and reliability terms are future work.
- All benchmark circuits can be simulated classically; the stress configuration, random fleets and prediction-error levels are synthetic. Baselines are our own representatives of scheduling objectives (Fidelity-first, Cost-first, Time-first, Balanced, Round-robin), **not** reimplementations of MQT Predictor, Qonductor, DRLQ, QFOR, Pilot-Quantum, QSRA or CloudQC.
- Learned predictors are trained on labels from the same model, and feasibility is computed from true fidelity.
- Middleware integration (backend discovery, queue and calibration monitoring, authentication, availability) is not implemented or tested.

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
