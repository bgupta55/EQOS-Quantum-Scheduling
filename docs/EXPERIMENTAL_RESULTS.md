# Experimental results

Every number below is stored in `results/` (see `REPRODUCE.md` for the file behind each result). They are model-based results: energy, time and cost come from the parameters in `config/backends.json` and the gate counts in `config/params.json`, not from measurements of a facility.

Study design: 11 benchmark circuits × 100 jittered variants × 3 accuracy thresholds τ ∈ {0.5, 0.7, 0.85} = 3,300 instances per scenario; shot options S = {256, 512, 1024}; jitter of the gate counts 15% on average; master seed 20260711. After the fidelity and shot-precision filter, 3,143 instances remain in the hardware-only scenario (SC-A-fast, SC-B-lowpower, TI-C-precise) and all 3,300 in the hardware-plus-simulator scenario (SIM-fallback added). Variants of one circuit are correlated, so the circuit family (n = 11) is the unit of independence, and intervals are 95% percentile bootstrap intervals over families (10,000 resamples, seed 13).

"Saving" means 1 − E(EQOS) / E(baseline) in attributed energy. The mean per-job saving averages the saving over instances; the pooled saving is 1 − ΣE(EQOS) / ΣE(baseline), which weights jobs by energy.

## 1. Savings against each baseline

Hardware-only, N = 3,143.

| Baseline | Mean per-job saving, % (95% interval) | Pooled saving, % |
|---|---|---|
| Fidelity-first | 78.94 (53.98–93.17) | 44.3 |
| Cost-first | 4.54 (0–10.28) | 8.3 |
| Time-first | 1.02 (0–2.28) | 0.007 |
| Balanced (multi-goal) | 4.54 (0–10.28) | 8.3 |
| MinQueueWait-Greedy | 1.02 (0–2.28) | 0.007 |
| RoundRobin-Feasible | 33.40 (21.91–40.85) | 19.5 |
| EDP (energy-aware) | 0.84 (no interval reported) | 0.005 |

- The sign of every saving follows from Property 1 (EQOS minimizes attributed energy over the same feasible set); only the size is measured. No p-values are reported for these comparisons.
- Balanced equals Cost-first on every instance because SC-B-lowpower is both the cheapest and the fastest backend; MinQueueWait-Greedy equals Time-first because queue wait dominates turnaround. This is a property of the profiles; the pairs diverge in the stress configuration.
- EQOS picks SC-B-lowpower on 63.3% of instances (1,990), SC-A-fast on 16.0% (502) and TI-C-precise on 20.7% (651).
- The original Round-robin baseline can pick a candidate outside the feasible set: 19 of 3,143 decisions (7 on SC-B-lowpower, QFT, τ = 0.7; 12 on SC-A-fast, Grover, τ = 0.5). All 19 meet the fidelity threshold but fail the shot-precision condition. The savings table therefore uses RoundRobin-Feasible.
- Hardware plus simulator (N = 3,300): every energy-aware policy selects SIM-fallback. EQOS saves 63.36% against RoundRobin-Feasible (and against the original Round-robin) and 0% against all other baselines.

### Pooled energy, cost and turnaround (hardware-only, N = 3,143)

| Policy | Energy (J) | Cost (USD) | Turnaround (s) |
|---|---|---|---|
| EQOS | 6,409.67 | 0.3374 | 38.50 |
| Fidelity-first | 11,513.01 | 0.5028 | 90.01 |
| Cost-first | 6,991.01 | 0.3289 | 40.56 |
| Time-first | 6,410.09 | 0.3427 | 37.62 |
| RoundRobin-Feasible | 7,965.90 | 0.4248 | 60.14 |
| EDP | 6,410.01 | 0.3416 | 37.69 |

EQOS pays 2.6% more cost than Cost-first and 2.3% more turnaround than Time-first.

### Stress configuration and sensitivity

- Five-backend stress configuration (SC-D-ecocost and SC-E-fastwait added): EQOS saves 45.88% against Cost-first (95% interval 31.40–54.04) and 29.75% against Time-first (20.63–34.85), at cost and turnaround premiums of 165% and 42%. Against Balanced 32.56%, RoundRobin-Feasible 35.73%, EDP 28.13%, WS-E 29.21%; Fidelity-first is unchanged (78.94%). The two extra backends are synthetic and not calibrated against published measurements (idle power 23,500 / 24,000 W, t2 0.25 / 0.15 µs, two-qubit fidelity 0.994 / 0.993, queue 35 / 8 s, 0.000015 / 0.00015 USD per shot; see `docs/CALIBRATION_GUIDE.md` for the values used by the code).
- Joint ±30% Latin-Hypercube sweep of SC-B-lowpower's five uncalibrated parameters (N = 500): mean selection rate 60.4% (range 0–70.3%); 8 of 500 draws remove it entirely.
- Scaling the superconducting two-qubit errors by 2, 4 and 8: saving against Fidelity-first 65.99, 36.49 and 22.08%; against Cost-first 12.20, 4.34 and 3.28%. The ×4 scaling corresponds to the measured IBM means.
- Random fleets (1,000 fleets of 3–8 backends, 250 per rank correlation ρ between energy per shot and price):

| Target ρ | Median saving vs Cost-first (%) | Fleets with saving < 5% (%) | Median EQOS cost premium (%) |
|---|---|---|---|
| −0.5 | 90.1 | 4.4 | 1,300 |
| 0 | 75.8 | 14.8 | 517 |
| 0.5 | 36.2 | 32.4 | 96 |
| 0.9 | 1.0 | 66.4 | 1 |

## 2. Robustness to prediction error

Pooled realized-energy gap of Predictive-EQOS relative to true EQOS. Hardware-only, 30 noise draws per instance, family level (n = 11).

| Noise σ | Pooled gap, % [95% CI] | Flip rate, % | Family median / max, % | n_eff | Exact p |
|---|---|---|---|---|---|
| 5% | 0.0005 [0, 0.0016] | 0.0011 | 0 / 0.0059 | 1 | 0.5 |
| 10% | 0.0995 [0.035, 0.173] | 0.2715 | 0.0220 / 0.3496 | 9 | 0.00195 |
| 20% | 2.060 [0.843, 3.282] | 6.198 | 0.6035 / 4.5872 | 9 | 0.00195 |
| 35% | 4.923 [2.037, 7.813] | 14.848 | 1.4626 / 10.6725 | 9 | 0.00195 |

- n_eff is the number of families with a gap above zero. The exact one-sided Wilcoxon p equals 2^(−n_eff); it shows only that the affected families move in one direction and is not used for inference.
- Against margins of 1% and 5% of attributed energy, the upper interval bound is 0.173% at σ = 10%, 3.282% at 20% and 7.813% at 35%.
- Grover and QFT-16q are never affected. At σ = 20% the VQE, Bernstein–Vazirani, Deutsch–Jozsa, GHZ and repetition-code families lose 4.2–4.6% of their energy, and at 35% they lose 10.1–10.7%.
- Hardware plus simulator: the gap is exactly zero at every noise level (0 flips in 99,000 draws; 95% Clopper–Pearson upper limit for the flip rate 0.0037%).

### Closely matched backends

Decision-flip rate (%), Monte Carlo, 5,000 draws per cell, synthetic backend pairs:

| Separation Δ | σ = 5% | σ = 10% | σ = 20% | σ = 35% |
|---|---|---|---|---|
| 5% | 26.1 | 37.4 | 43.8 | 46.3 |
| 10% | 10.9 | 26.6 | 37.9 | 43.3 |
| 20% | ≈ 0.0 | 11.6 | 27.8 | 37.1 |

The Monte Carlo rates lie within about two percentage points of the closed form. Mean regret at Δ = 5%, σ = 35% is 2.12% of energy although 46.3% of decisions flip.

### Learned predictors

Leave-one-family-out predictors, flip rate of Predictive-EQOS (%):

| Predictor | Hardware-only (N = 3,143) | Hardware + simulator (N = 3,300) |
|---|---|---|
| (i) Plain linear | 38.47 (36.76–40.19) | 36.79 |
| (iv) Plain linear, noisy labels | 38.40 | – |
| (ii) Linear with interaction terms | 0 (upper bound 0.117) | 0 |
| (iii) Gradient boosting | 0 (upper bound 0.117) | 0 |
| (v) Gradient boosting, noisy labels | 0 (upper bound 0.117) | 0 |

Plain linear regression flips 1,209 decisions because it predicts negative energy for 1,214 instances; in the 1,929 instances where all its predictions are positive there were no flips. The labels come from the same model as the true energies, so this tests decision robustness, not the accuracy of the energy model.

## 3. Decision latency

Median of 7 runs of 200 repetitions, single thread, in memory, Apple M4 Pro, Python 3.14.5, NumPy 2.5.3. Telemetry and network calls are excluded.

| Backends | (backend, shot) pairs scored | Median decision time |
|---|---|---|
| 3 (hardware-only) | 9 | 0.0055 ms |
| 4 (hardware plus simulator) | 12 | 0.0084 ms |
| 10 | 30 | 0.0195 ms |
| 50 | 150 | 0.0978 ms |
| 100 | 300 | 0.1958 ms |
| 500 | 1,500 | 1.0077 ms |

Decision time scales linearly with the pool (O(|B|·|S|)); at 500 backends it is 5.15 times the time at 100. A variant that scores only the precision-feasible pool takes 0.22 ms at 500 backends.

## 4. Model validation and hardware cross-check

- **Active power.** Mean implied active power of SC-A-fast over the eleven benchmarks: 1,534.5 W (per circuit 0.61–3.06 kW; per primitive 46–4,333 W). The reference range is 1–2 kW; the gate energies were chosen to reproduce the mean of this range, so this is a calibration target and not an independent validation. Idle power (26 kW) is anchored to the Sycamore power budget.
- **Idle share** of attributed energy: SC-A-fast 94.52%, SC-B-lowpower 94.98%, TI-C-precise 100.00%, SIM-fallback 91.13%.
- **Energy separation** between the highest- and lowest-energy hardware profile: a factor of 252–470 (median 305); the two superconducting profiles differ by 1.48×.
- **Fidelity model against hardware.** `ibm_fez`: mean gap (predicted minus measured) −8.7 percentage points (SD 2.8) over six circuits. `ibm_kingston`: mean −1.7 percentage points (SD 10.8) over six circuits with a defined metric. IonQ-seeded noise-model simulation: −8.4 percentage points over four circuits. With the SC-A-fast profile the equation over-predicts success on `ibm_kingston` by 11.5 percentage points on average (SD 12.5), by up to 23.6 points for GHZ-5q, GHZ-7q and Grover-2q. Each IBM figure is a single run per circuit.
- **Validation suite.** No policy used less attributed energy than EQOS across 7,735 per-instance comparisons; an independent re-implementation agreed with the main pipeline on 4,333 instances (33 benchmark rows, 3,300 production instances, 1,000 random instances).

## 5. Simulator comparison and scalability

- With the simulator available, every energy-aware policy picks SIM-fallback for the eleven small benchmarks. The 16-qubit QFT uses the most energy; Grover (72 two-qubit gates) uses more than the 20-qubit GHZ circuit (19 two-qubit gates).
- Wide-shallow suite (105 decisions): the simulator is selected in 105 of 105, although a QPU is fidelity-feasible in 70; the QPU / simulator energy ratio has minimum 19.1, median 9,579 and maximum 1.19 × 10^7. Dense statevector circuits cross over at 24 qubits (22–28 across the sensitivity ranges); stabilizer and matrix-product circuits show no crossover up to 60 qubits; the best modeled QPU fidelity for dense circuits at 30 qubits is at most 0.64.
- Modal EQOS choice by circuit and threshold: SC-B-lowpower in 20 of 27 cells, SC-A-fast in 3, TI-C-precise in 4.

## 6. Accounting conventions

- Marginal-only (active energy) accounting, hardware-only: saving against Fidelity-first 0% (tie), against Cost-first 74.12%, against Time-first 78.69%. With a simulator the comparisons are 0.0% except RoundRobin-Feasible (63.36% attributed, 61.16% marginal).
- Utilization-amortized EQOS against Cost-first, utilizations (SC-A-fast, SC-B-lowpower, TI-C-precise): (0.8, 0.2, 0.5) 43.91%; (0.8, 0.1, 0.8) 55.83%; (0.2, 0.8, 0.5) 6.67%.
- Facility simulation (3 QPUs, 3,000 jobs, 20 replications): on a fixed, always-on fleet, facility energy differs by at most 0.002% across policies. With post-hoc switching off of backends serving less than 5% of jobs, facility energy relative to EQOS_A is −25.6% (Time-first) and −86.05% (Fidelity-first); at a 20% threshold +89.9% and −64.1%. EQOS minimizes attributed energy, not facility energy.

## 7. What these results do not show

- They do not show measured facility energy. Only the idle power of SC-A-fast is anchored to a published measurement; the other profiles are illustrative.
- The baselines are representatives of scheduling objectives, not reimplementations of MQT Predictor, Qonductor, DRLQ, QFOR, Pilot-Quantum, QSRA or CloudQC.
- The hardware runs test the fidelity equation at small sizes only.
- The model is not shown to remain accurate at the circuit sizes of future fault-tolerant machines.
