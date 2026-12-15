# Reproducing the results

"Stored result" is the file in this repository that holds a reported number. "Script" is the code that wrote it.

## Environment

- Verified with Python 3.14.5, NumPy 2.5.3, SciPy 1.18.0, Matplotlib 3.11.1, scikit-learn 1.9.1, Qiskit 2.5.2, Qiskit Aer 0.17.2 (`requirements-frozen.txt`). The decision-latency table was measured with Python 3.14.5 and NumPy 2.5.3 on an Apple M4 Pro.
- The Qiskit and Aer versions used for the original runs of `exp04`, `exp05d` and `exp09` were not recorded in their result files.
- Run scripts from any directory; all paths are relative to the repository root.

## Three levels of reproduction

| Level | Command | Time | What it shows |
|---|---|---|---|
| 0. Integrity | `shasum -a 256 -c MANIFEST.sha256` | seconds | the stored files are unchanged since release |
| 1. Fast path | `./reproduce_all.sh` | about 1 min | frozen pipeline re-run, summary tables rebuilt, 18 tests, figure scripts |
| 2. Experiments | `cd experiments && python3 exp0X_*.py` | seconds to hours | regenerates one `results/experiments/exp*.json` (written to `results/rerun/`, never over the stored file) |

Set `EQOS_RESULTS_DIR=/some/dir` to choose where the `experiments/` scripts write.

What was checked when this repository was assembled: the frozen pipeline reproduces every `results/frozen_pipeline/` file byte for byte, apart from the timestamp and `a16_latency.csv`, which is timing-dependent. `exp00_counts`, `exp00_prop1_diff`, `exp02_regret_closedform`, `exp04_offline` and `verify_queue_idle` reproduce the stored JSON exactly. The remaining experiment scripts (`exp00_reconstruct`, `exp00_old_predictor_units`, `exp01`, `exp02_partB2`, `exp03`, `exp05`, `exp05d`, `exp06`, `exp07`, `exp08`, `exp09_*`, `exp10`) compile but were not re-run for this release; their stored results are the ones reported in this repository.

## Seeds

| Use | Seed |
|---|---|
| Frozen run (instances, jitter) | 20260711 |
| Bootstrap intervals | 13 (also 7 and 42) |
| Close-pair Monte Carlo (5,000 draws per cell) | 20260902 |
| Leave-one-family-out predictors | 777 |
| Random fleets | 20261101 |
| Fleet-simulation arrivals | 1101 |
| Latency pools | 0 and 42 |
| Circuit compilation / benchmark parameters | 0; 0, 1, 2 |
| SC-B-lowpower Latin-Hypercube sweep (N = 500) | 20260711 |
| Differential test, fresh random instances | 424242 |

## Result map

| Result | Script | Stored result | Expected headline value |
|---|---|---|---|
| Decision latency | `experiments/exp10_open_items.py` | `results/experiments/exp10_latency.json` → `results/tables/decision_latency.csv` | 0.0055 ms at 3 backends; 1.0077 ms at 500 |
| Shot escalation | `exp05_precision.py` | `exp05_precision.json` | VQE 461/504/417; QAOA-wide 535/650/429; QAOA-deep 560/708/428 |
| Backend profiles | (inputs) | `config/backends.json`, `config/params.json` | SC-A-fast 26,000 W, t₂ 0.060 µs, e₂ 260 µJ |
| Idle share | `exp03_parameters.py`; `src/run_all_experiments.py` (A8) | `exp03_parameters.json`; `frozen_pipeline/a8_idle_share.csv` | 94.52 / 94.98 / 100.00 / 91.13 % |
| Energy separation | `exp03_parameters.py` | `exp03_parameters.json` (03c) | 252–470×, median 305; pair ratios 1.48, 0.0048, 0.0033 |
| Gate counts | (inputs) | `config/params.json` (`circuits`) | 11 circuits; QFT-16: 421 / 264 / 16 |
| Savings, hardware-only | `exp07_tradeoffs.py`; `src/run_all_experiments.py` (A4) | `exp07_tradeoffs.json` → `results/tables/savings_vs_baselines_hardware_only.csv`; `frozen_pipeline/master_results.json` | Fidelity-first 78.94, Cost-first 4.54, Time-first 1.02, RoundRobin-Feasible 33.40, EDP 0.84 |
| Pooled energy, cost, turnaround | `exp07_tradeoffs.py` | `exp07_tradeoffs.json` | EQOS 6,409.67 J, 0.3374 USD, 38.50 s |
| Stress configuration (five backends) | `src/run_all_experiments.py` (A12); `exp07_tradeoffs.py` | `frozen_pipeline/a12_configB.csv`; `exp07_tradeoffs.json` (`configB_5QPU`) | 45.88 % vs Cost-first, 29.75 % vs Time-first |
| Random fleets | `exp08_random_fleets.py` | `exp08_random_fleets.json`, `exp08_fleets.csv` | median saving 90.1 / 75.8 / 36.2 / 1.0 % |
| Noise sweep | `exp02_regret_closedform.py` (part A) | `exp02_partA.json` → `results/tables/noise_sweep_hardware_only.csv` | pooled gap 0.0005 / 0.0995 / 2.060 / 4.923 % |
| Close backends | `exp02_regret_closedform.py` (part B); `exp02_partB2_replication.py` | `exp02_partB.json`, `exp02_partB2_replication.json` | 5 % separation, σ = 35 %: flip 46.3 %, regret 2.12 % |
| Wide-shallow suite | `exp09_calibrate.py`, `exp09_circuits.py`, `exp09_wide_shallow.py` | `exp09_calibration.json`, `exp09_wide_shallow.json` | simulator selected in 105 of 105; crossover 24 qubits |
| Learned predictors | `exp01_lofo.py` | `exp01_lofo_regret.json` | linear 38.47 % (1,209 of 3,143); gradient boosting 0 flips |
| Accounting by convention | `exp06_accounting.py`; `verify_queue_idle.py` | `exp06_accounting.json`, `verify_queue_idle.json` | marginal-only: 74.12 % vs Cost-first, 78.69 % vs Time-first |
| Utilization | `exp06_accounting.py` (part B) | `exp06_accounting.json` | 43.91 / 55.83 / 6.67 % |
| Fleet simulation | `exp06_accounting.py` (part C) | `exp06_accounting.json` | −25.6 / +89.9 % (Time-first), −86.05 / −64.1 % (Fidelity-first) |
| Implied active power | `src/build_summary_tables.py` | `results/tables/energy_model_validation.json` | 1,534.5 W; per circuit 0.61–3.06 kW |
| Hardware cross-check | `exp04_offline.py` | `exp04_offline.json`; raw data in `data/hardware/` | ibm_fez −8.7 pp; ibm_kingston −1.7 pp |
| Property 1 (7,735 comparisons); independent implementation (4,333 instances) | `src/run_all_experiments.py` (A17, V1); `exp00_prop1_diff.py` | `frozen_pipeline/a17_validation_log.txt`; `exp00_prop1_diff.json` | 16 of 16 checks; 4,333 instances agree |
| Counts (3,300 / 3,143 / 19 infeasible Round-robin picks) | `exp00_counts.py` | `exp00_counts.json` | – |
| Learned-predictor error units | `exp00_old_predictor_units.py`, `exp00_reconstruct.py` | `exp00_old_predictor_units.json`, `exp00_reconstruct.json` | – |
| Modal backend choice | `exp10_open_items.py` | `exp10_fig6.json` | SC-B-lowpower in 20 of 27 cells |
| Latin-Hypercube sweep | `exp10_open_items.py` | `exp10_lhs.json` | mean selection rate 60.4 % |
| Latency, feasible-pool variant | `exp10_open_items.py` | `exp10_latency.json` (`frozen_method`) | 0.2245 ms at 500 backends |
| Gate-time sensitivity | `exp03_parameters.py` | `exp03_parameters.json` (03b, 03d) | – |
| Error-rate scaling | `exp04_offline.py` (04c) | `exp04_offline.json` (`04c_realism_sensitivity`) | saving vs Fidelity-first 65.99 / 36.49 / 22.08 % |
| Alternative precision rules; Aer check of the variance model | `exp05_precision.py`, `exp05d_aer.py` | `exp05_precision.json`, `exp05d_aer.json` | – |
| Weight sweeps, constrained EQOS | `exp07_tradeoffs.py` | `exp07_tradeoffs.json` (07b, 07d) | – |

## Figures

| File in `figures/` | Script in `figure_scripts/` |
|---|---|
| `model_validation.pdf` | `model_validation.py` |
| `noise_sweep.pdf` | `noise_sweep.py` |
| `closed_form_flip_probability.pdf` | `closed_form_flip_probability.py` |
| `green_boundary.pdf`, `large_benchmark_scalability.pdf` | `green_boundary_and_scalability.py` |
| `backend_choice_heatmap.pdf` | `backend_choice_heatmap.py` |
| `architecture.pdf`, `tradeoffs.pdf` | stored copies only; no script in this repository |

Running a figure script writes to `figures/regenerated/` (git-ignored), not over the stored PDF.
