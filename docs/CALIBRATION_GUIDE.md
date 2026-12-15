# Calibration guide

How the backend parameters are stored, what they mean, where each value comes from, and how to change them.

## Files

| File | Role |
|---|---|
| `config/backends.json` | Human-readable backend table (four profiles of the primary configuration) plus the two synthetic stress backends |
| `config/params.json` | Machine-readable copy read by `src/run_all_experiments.py`: backends, the 11-circuit gate-count table and the study design |
| `src/check_parameters.py` | Checks `params.json` against the reference values and the 1,534.5 W calibration target |
| `tests/test_validate.py` | Also compares `backends.json` with `params.json` (test `test_backends_json_matches_params_json`) |

The two JSON files must carry the same numbers. `params.json` is what the code executes; `backends.json` is for readers.

## Units

| Symbol | Meaning | Unit |
|---|---|---|
| `P_idle_w` | Idle (always-on) facility power | W |
| `t1_us`, `t2_us`, `tr_us` | Duration of a one-qubit gate, a two-qubit gate, a readout | µs |
| `e1_uJ`, `e2_uJ`, `er_uJ` | Active energy per one-qubit gate, two-qubit gate, readout | µJ |
| `eps1`, `eps2`, `epsr` | Error probability per one-qubit gate, two-qubit gate, readout | probability |
| `queue_wait_s` | Mean queue wait per job | s |
| `cost_per_shot_usd` | Price per shot | US dollars |

## Primary configuration

| Profile | P_idle (W) | t1 / t2 / tr (µs) | e1 / e2 / er (µJ) | ε1 / ε2 / εr | Queue (s) | Cost / shot (USD) |
|---|---|---|---|---|---|---|
| SC-A-fast | 26,000 | 0.013 / 0.060 / 0.35 | 32 / 260 / 16 | 5e-5 / 8e-3 / 5e-3 | 45 | 0.00090 |
| SC-B-lowpower | 11,000 | 0.021 / 0.096 / 0.56 | 20 / 160 / 10 | 5e-5 / 1.4e-2 / 7e-3 | 20 | 0.00060 |
| TI-C-precise | 6,000 | 15 / 120 / 200 | 0.15 / 1.2 / 0.5 | 5e-5 / **1e-3** / 3e-3 | 90 | 0.00150 |
| SIM-fallback | 350 | 0.001 / 0.001 / 0.001 | 0.02 / 0.08 / 0.01 | 0 / 0 / 0 | 2 | 0.00002 |

The TI-C two-qubit error is 1e-3 (earlier versions of this repository used 2e-3).

## Provenance of the values

- **Only the idle power of SC-A-fast is anchored to a measurement** (the power budget reported with Google's Sycamore processor, Arute et al. 2019; consistent with Mansfield et al. 2025 at about 30 kW and the 20–30 kW range of Davenport et al. 2023). The other idle powers, the gate times, the per-operation energies, the error rates, the queue waits and the prices are illustrative. They are chosen to be plausible in order of magnitude, not measured on a facility.
- **Calibration target.** The gate energies of SC-A-fast are chosen so that the circuit-mean implied active power equals 1,534.5 W (1.5345 kW) over the 11 benchmark circuits. This is a calibration target, not an independent validation of the model. The per-circuit implied active power ranges from 0.61 to 3.06 kW (`results/tables/energy_model_validation.json`). The per-primitive implied power spans 46–4,333 W.
- **TI-C-precise** idle power is cross-checked against an order-of-magnitude figure from the literature, not measured.
- **SIM-fallback** is a classical simulator node; a 250–400 W band is checked in the sensitivity analysis.
- **Stress backends** (SC-D-ecocost, SC-E-fastwait) are synthetic and appear only in the five-backend stress configuration. Tabulated values:

| Profile | P_idle (W) | t2 (µs) | 2-qubit fidelity | Queue (s) | Cost / shot (USD) |
|---|---|---|---|---|---|
| SC-D-ecocost | 23,500 | 0.25 | 0.994 | 35 | 0.000015 |
| SC-E-fastwait | 24,000 | 0.15 | 0.993 | 8 | 0.00015 |

`config/backends.json` lists these tabulated t2 and ε₂ (0.006 / 0.007). The code and the stored stress results use the values in `config/params.json` (t2 0.12 / 0.08 µs, ε₂ 0.009 / 0.0095); every other field is identical in the two files, and the stored stress savings were not recomputed with the tabulated values.

## Changing a parameter

1. Edit the value in `config/params.json` (this is what the code reads).
2. Mirror it in `config/backends.json`.
3. Run `python3 src/check_parameters.py config/params.json`. It reports every value that no longer equals the reference set, which is the expected outcome of an intentional change.
4. Run `python3 src/run_all_experiments.py` to write new outputs to `results/frozen_pipeline_rerun/`. The stored files in `results/frozen_pipeline/` are not touched.
5. Expect `tests/test_validate.py` to flag the changed parameters and the changed result values. Those tests encode the reference numbers on purpose.

Any result obtained with changed parameters is a new result and not one of the stored results.

## Rough procedure for a real facility

1. Measure or obtain the idle power of the facility (cryogenics, control electronics, host) and enter it as `P_idle_w`.
2. Take gate and readout durations from the calibration data of the device and enter them in µs.
3. Choose per-operation energies so that the implied active power for a representative circuit is consistent with the measured wall power.
4. Enter error rates from the device's calibration data, queue waits from observed queue statistics, and the price from the provider's price list.
5. State in your own work which values are measured and which are assumed.
