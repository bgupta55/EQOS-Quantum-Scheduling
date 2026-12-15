# Reproducibility

The step-by-step instructions, the seed table and the map of scripts to stored results are in [`REPRODUCE.md`](../REPRODUCE.md). This file summarizes what can and cannot be reproduced.

## Quick check

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
shasum -a 256 -c MANIFEST.sha256     # stored files unchanged since release
./reproduce_all.sh                   # about one minute
```

`reproduce_all.sh` writes the frozen-pipeline re-run and the figures to git-ignored folders (`results/frozen_pipeline_rerun/`, `figures/regenerated/`). It rebuilds the files in `results/tables/` in place from the stored experiment results.

## Environment

- `requirements.txt` lists minimum versions; `requirements-frozen.txt` lists the versions of the machine on which this release was assembled (Python 3.14.5, NumPy 2.5.3, SciPy 1.18.0, Matplotlib 3.11.1, scikit-learn 1.9.1, Qiskit 2.5.2, Qiskit Aer 0.17.2).
- The package metadata allows Python 3.10 or later; only 3.14.5 was tested.
- The latency measurements depend on the machine (Apple M4 Pro, Python 3.14.5, NumPy 2.5.3). A different machine gives different absolute times; the ratio between 3 and 500 backends (about 5×) is the quantity to compare.

## Determinism

Every stochastic step has a fixed seed (table in `REPRODUCE.md`). The frozen pipeline and the NumPy-only experiments give the same output on the same library versions. Floating-point differences in other versions may change the last printed digit.

## What was and was not re-run for this release

| Script group | Status |
|---|---|
| `src/run_all_experiments.py` (frozen pipeline) | Re-run; every file identical to `results/frozen_pipeline/` except the timestamp and `a16_latency.csv` (timing) |
| `exp00_counts`, `exp00_prop1_diff`, `exp02_regret_closedform`, `exp04_offline`, `verify_queue_idle` | Re-run; JSON identical to `results/experiments/` |
| `exp00_reconstruct`, `exp00_old_predictor_units`, `exp01`, `exp02_partB2_replication`, `exp03`, `exp05`, `exp05d`, `exp06`, `exp07`, `exp08`, `exp09_*`, `exp10_open_items` | Compile and use repository-relative paths; not executed again. The stored results are the reported ones |
| IBM and IonQ hardware jobs | Not re-runnable: they need accounts and queue time. The stored result files are analyzed offline by `exp04_offline.py` |

The Qiskit and Aer versions used for the original runs of `exp04`, `exp05d` and `exp09` were not recorded.

## Hardware data

`data/hardware/` holds the stored result files of the IBM runs (`ibm_fez_results.json`, `ibm_kingston_results.json`) and the IonQ noise-model simulation (`ionq_noise_model_results.json`). The IBM account identifier was removed from `ibm_kingston_results.json`. See `data/README.md`.

## Earlier model code

`data/legacy/` holds earlier model code and outputs (an earlier parameter set, 3,176 feasible instances). It is read-only input for three audit scripts and is not a source of any result reported in the README or `docs/EXPERIMENTAL_RESULTS.md`.
