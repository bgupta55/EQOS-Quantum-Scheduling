# EQOS: Energy-aware Quantum-resource Optimal Scheduling

![Python](https://img.shields.io/badge/python-3.14.5%20(tested)-blue)
![License](https://img.shields.io/badge/license-MIT-green)

Reference implementation, experiments, stored result files and validation suite for **EQOS**, a single-job placement policy for hybrid quantum–HPC environments. EQOS picks the feasible backend (a QPU or a classical simulator) and shot count with the lowest *attributed* energy, that is the job's active energy plus its share of the backend's idle power, subject to a fidelity threshold and a shot-precision constraint. **Predictive-EQOS** does the same from noisy energy predictions and measures how much of the advantage survives prediction error.

The repository contains everything needed to regenerate or check the numbers below. It does not contain a deployed scheduler service.

## Headline results

All values are produced by the code in this repository and are stored in `results/`. They are model-based: energy, time and cost are computed from the parameters in `config/backends.json`, not measured on a facility.

### Savings of EQOS against each baseline

Hardware-only scenario (SC-A-fast, SC-B-lowpower, TI-C-precise), N = 3,143 precision-feasible decisions. Stored in `results/tables/savings_vs_baselines_hardware_only.csv`.

| Baseline | Mean per-job saving, % (95% family-level bootstrap interval) | Pooled (energy-weighted) saving, % |
|---|---|---|
| Fidelity-first | 78.94 (53.98–93.17) | 44.3 |
| Cost-first | 4.54 (0–10.28) | 8.3 |
| Time-first | 1.02 (0–2.28) | 0.007 |
| Balanced (multi-goal) | 4.54 (0–10.28) | 8.3 |
| MinQueueWait-Greedy | 1.02 (0–2.28) | 0.007 |
| RoundRobin-Feasible | 33.40 (21.91–40.85) | 19.5 |
| EDP (energy-aware) | 0.84 (no interval) | 0.005 |

The sign of every saving is guaranteed by construction (Property 1: EQOS minimizes attributed energy over the same feasible set); only the size is measured. Balanced coincides with Cost-first and MinQueueWait-Greedy with Time-first on every instance of this configuration. EQOS selects SC-B-lowpower on 63.3% of instances (1,990), SC-A-fast on 16.0% (502) and TI-C-precise on 20.7% (651). With a classical simulator available, every energy-aware policy selects SIM-fallback, and EQOS saves 63.36% against RoundRobin-Feasible (N = 3,300) and 0% against the others.

### Robustness to prediction error

Pooled realized-energy gap of Predictive-EQOS relative to EQOS; hardware-only, family level (n = 11), 30 noise draws per instance. Stored in `results/tables/noise_sweep_hardware_only.csv`.

| Noise σ | Pooled gap, % [95% CI] | Flip rate, % | Family median / max, % | n_eff | Exact p |
|---|---|---|---|---|---|
| 5% | 0.0005 [0, 0.0016] | 0.0011 | 0 / 0.0059 | 1 | 0.5 |
| 10% | 0.0995 [0.035, 0.173] | 0.2715 | 0.0220 / 0.3496 | 9 | 0.00195 |
| 20% | 2.060 [0.843, 3.282] | 6.198 | 0.6035 / 4.5872 | 9 | 0.00195 |
| 35% | 4.923 [2.037, 7.813] | 14.848 | 1.4626 / 10.6725 | 9 | 0.00195 |

The exact p-value equals 2^(−n_eff); it shows only that the affected families move in one direction and is not used for inference. With a simulator the gap is exactly zero at every noise level (0 flips in 99,000 draws; 95% Clopper–Pearson upper limit 0.0037%).

### Decision latency

Median of 7 runs of 200 repetitions, one thread, Apple M4 Pro, Python 3.14.5, NumPy 2.5.3. Stored in `results/tables/decision_latency.csv`.

| Backends | (backend, shot) pairs scored | Median decision time |
|---|---|---|
| 3 | 9 | 0.0055 ms |
| 4 | 12 | 0.0084 ms |
| 10 | 30 | 0.0195 ms |
| 50 | 150 | 0.0978 ms |
| 100 | 300 | 0.1958 ms |
| 500 | 1,500 | 1.0077 ms |

Decision time grows linearly with the pool (5.15 times the 100-backend time at 500 backends). Network calls, authentication and telemetry are excluded. Absolute times depend on the machine.

### Other stored values

- Mean implied active power of SC-A-fast over the eleven benchmarks: **1,534.5 W** (per circuit 0.61–3.06 kW). This is a calibration target, not an independent validation.
- Five-backend stress configuration: savings 45.88% against Cost-first and 29.75% against Time-first, at cost and turnaround premiums of 165% and 42%.
- Scaling two-qubit errors to measured IBM levels (×4) cuts the saving against Fidelity-first to 36.49%.
- 1,000 random fleets: median saving against Cost-first 90.1 / 75.8 / 36.2 / 1.0% at rank correlation ρ = −0.5 / 0 / 0.5 / 0.9 between energy and price.
- Leave-one-family-out predictors: gradient boosting causes no decision flips (95% upper limit 0.117%); plain linear regression flips 38.47% (1,209 of 3,143).
- Wide-shallow suite: the simulator is selected in 105 of 105 decisions; the dense-circuit energy crossover is at 24 qubits.
- On a fixed, always-on fleet, facility energy differs by at most 0.002% across policies.

The full list is in [`docs/EXPERIMENTAL_RESULTS.md`](docs/EXPERIMENTAL_RESULTS.md).

## Repository layout

```
README.md, REPRODUCE.md, CITATION.cff, LICENSE, MANIFEST.sha256
requirements.txt, requirements-frozen.txt, pyproject.toml, reproduce_all.sh
config/        params.json (read by the code), backends.json (backend parameters, human-readable)
src/           run_all_experiments.py     reference pipeline (3,300 instances, 11 policies)
               build_summary_tables.py    rebuilds the summary tables in results/tables/ from stored results
               check_parameters.py        checks params.json against the reference parameters
experiments/   EXP-00 ... EXP-10, one script per experiment (see REPRODUCE.md)
results/
  frozen_pipeline/   outputs of src/run_all_experiments.py (a4 ... a17, master_results.json)
  experiments/       outputs of experiments/ (exp*.json)
  tables/            summary tables as CSV/JSON
data/
  hardware/          IBM (ibm_fez, ibm_kingston) and IonQ noise-model result files (credentials removed)
  legacy/            earlier model code and outputs, read-only inputs of two audit scripts
figure_scripts/  scripts that redraw six of the eight figures
figures/         the eight figures (PDF)
tests/           test_validate.py (18 tests)
docs/            ARCHITECTURE, CALIBRATION_GUIDE, EXPERIMENTAL_RESULTS, REPRODUCIBILITY
```

## Quick start

```bash
git clone https://github.com/bgupta55/EQOS-Quantum-Scheduling.git
cd EQOS-Quantum-Scheduling
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-frozen.txt       # Python 3.14.5, NumPy 2.5.3 and the versions listed there
./reproduce_all.sh                           # about one minute
python3 -m pytest -q tests                   # 18 tests
shasum -a 256 -c MANIFEST.sha256             # stored files unchanged
```

`reproduce_all.sh` re-runs the reference pipeline (outputs go to the git-ignored `results/frozen_pipeline_rerun/`; they are byte-identical to `results/frozen_pipeline/` apart from the timestamp and the timing-dependent `a16_latency.csv`), rebuilds the summary tables, runs the tests and redraws the figures into the git-ignored `figures/regenerated/`. The slower experiments in `experiments/`, some of which need Qiskit and Qiskit Aer, are run individually; `REPRODUCE.md` lists each result with its script, stored file and expected headline value.

## Validation

`tests/test_validate.py` checks:

- the design constants (τ ∈ {0.5, 0.7, 0.85}; shot grid {256, 512, 1024}; 11 families × 100 variants × 3 thresholds = 3,300 instances, 3,143 feasible on hardware only);
- Property 1 over **7,735 per-instance comparisons** (no policy uses less attributed energy than EQOS);
- the 16 checks of the reference pipeline (stored log: `results/frozen_pipeline/a17_validation_log.txt`);
- an independent NumPy re-implementation of the energy, fidelity and policy equations, which agrees with the main pipeline on **4,333 instances** (33 benchmark rows, 3,300 production instances and 1,000 random instances), re-run inside the test;
- that `config/backends.json` equals `config/params.json`, and that the stored summary tables contain the values listed above.

## Random seeds

Reference run 20260711 (instances and jitter); bootstrap 13 (also 7 and 42); close-pair Monte Carlo 20260902; leave-one-family-out predictors 777; random fleets 20261101; fleet-simulation arrivals 1101; benchmark-row analyses 20261120; differential test on fresh random instances 424242.

## Scope and limits

- Energy is **attributed** per-job energy (active energy plus idle power shared by execution time). It supports chargeback and carbon allocation; it is not facility electricity.
- Only the idle power of SC-A-fast is anchored to a published measurement; the other profiles, the two stress backends and the simulator power are illustrative.
- The hardware runs (two IBM Heron devices and an IonQ noise-model simulation) test the fidelity equation at small sizes; they are single runs per circuit.
- One job is placed at a time; there is no multi-job scheduling, no deployed service and no measurement of facility power.
- The baselines are representatives of scheduling objectives, not reimplementations of published schedulers.

## Citation and license

See `CITATION.cff`. License: MIT (`LICENSE`).
