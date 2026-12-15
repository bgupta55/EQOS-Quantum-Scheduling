# Data

## `hardware/`

Stored result files of the hardware and noise-model runs used in the hardware cross-check. They are read by `experiments/exp04_offline.py`; nothing in this repository submits a job or reads a credential.

| File | Content |
|---|---|
| `ibm_fez_results.json` | Run 1, ibm_fez: 6 circuits, device characterization, model comparison |
| `ibm_kingston_results.json` | Run 2, ibm_kingston: 10 circuits, device characterization. The IBM Cloud account identifier was replaced by `"<removed>"` |
| `ionq_noise_model_results.json` | IonQ noise-model simulation results (no IonQ hardware job) |

## `legacy/`

Earlier model code and outputs (an earlier parameter set; 3,176 feasible hardware-only instances; a Layer 2 Monte Carlo; the first learned predictor). They are **not** results of the current model.

They are read, never modified, by three audit scripts:

- `experiments/exp00_old_predictor_units.py` (re-derives the units of the earlier predictor experiment)
- `experiments/exp02_partB2_replication.py` (re-runs the close-pair Monte Carlo with the original code)
- `experiments/exp00_reconstruct.py` (reads `learned_predictor_results.json`)

Do not quote numbers from these files as current results.
