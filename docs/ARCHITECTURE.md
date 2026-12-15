# Architecture and model

This document summarizes the model as it is implemented in `src/run_all_experiments.py` (the frozen reference pipeline, imported unchanged by every script in `experiments/`).

## Placement problem

A **circuit profile** is C = (n_q, d, g₁, g₂, m): qubits, compiled depth, single-qubit gates, two-qubit gates, measurements (gate counts from Qiskit compilation, `config/params.json`). A **backend profile** holds gate and measurement times t₁, t₂, t_r, energies e₁, e₂, e_r, error rates ε₁, ε₂, ε_r, idle power P, average queue wait w_b and price per shot c_b (`config/backends.json`). A **candidate** is a (backend, shot count) pair, with s ∈ S = {256, 512, 1024}.

```
T_active(C,b,s) = s · (g₁ t₁ + g₂ t₂ + m t_r)
Energy(C,b,s)   = s · (g₁ e₁ + g₂ e₂ + m e_r) + P · T_active   attributed energy
Fidelity(C,b)   = (1−ε₁)^g₁ · (1−ε₂)^g₂ · (1−ε_r)^m
Time(C,b,s)     = T_active + w_b
Cost(C,b,s)     = s · c_b
Energy^(C,b,s)  = Energy · max(0.05, 1+ε),  ε ~ N(0, σ²)       (noisy prediction, Predictive-EQOS)
```

Energy is *attributed* per-job energy: the active energy of the operations plus the backend's idle power shared in proportion to execution time. It supports chargeback and carbon allocation; it is not facility electricity. Idle power is 91–100% of attributed energy for every backend, so *which backend is chosen* decides the outcome.

## Feasibility

A candidate is **precision-feasible** when Fidelity ≥ τ, τ ∈ {0.5, 0.7, 0.85}, and the shot count satisfies the applicable precision rule:

- deterministic-outcome circuits (QFT, Grover, GHZ, Bernstein–Vazirani, Deutsch–Jozsa, repetition code, QFT-16q, GHZ-20q): s ≥ z² F (1−F) / (F−τ)², z = 1.645;
- estimator circuits (VQE, QAOA-wide, QAOA-deep): s ≥ (σ_pop / (δ F))², σ_pop = 1, δ = 0.05.

A candidate whose required s exceeds 1,024 is infeasible. All policies, EQOS included, choose from this set, except the original Round-robin baseline, which can pick outside it (19 of 3,143 hardware-only decisions).

## Selection algorithm

```
F ← ∅
for each backend b and shot count s:
    compute Energy(C,b,s), Fidelity(C,b)            (and Energy^ if σ > 0)
    if Fidelity ≥ τ and the precision rule holds:  add (b,s) to F
if F is empty: report "no feasible candidate"
return the (b,s) in F with the lowest true energy   (EQOS)
       or the lowest predicted energy               (Predictive-EQOS; scored on true energy)
```

Cost is O(|B|·|S|) per decision (median 1.0077 ms at 500 backends; see `docs/EXPERIMENTAL_RESULTS.md`).

## Property 1

For any rule π that picks from EQOS's feasible set by optimizing something other than energy, the attributed energy of EQOS is at most that of π on every instance. The same argument gives ρᵢ ≥ 0 for the regret of Predictive-EQOS. This follows from the definition of EQOS (argmin over the same set); it is a structural property, not an independent theorem, so the experiments report the size of the savings and do not test their sign. It is checked numerically in `tests/test_validate.py` (7,735 per-instance comparisons; independent re-implementation on 4,333 instances).

## Policies compared

EQOS; Predictive-EQOS; Fidelity-first; Cost-first; Time-first; Balanced (multi-goal); Round-robin (original); RoundRobin-Feasible; MinQueueWait-Greedy; WS-E (equal-weight sum of normalized energy, cost, turnaround); EDP (energy × turnaround); Min-Power; EQOS-C (cost and turnaround caps). They are representatives of scheduling objectives, not reimplementations of published systems.

## Code map

| Component | File |
|---|---|
| Backend and circuit definitions, energy/fidelity/time/cost model, policies, instance generator (`make_instances`), analyses A4–A17 | `src/run_all_experiments.py` |
| Parameter file read by the code (backends, circuits, study design) | `config/params.json` |
| Human-readable backend table (units explicit) | `config/backends.json` |
| Import of the frozen model, result paths, bootstrap and Clopper–Pearson helpers | `experiments/common.py` |
| Rebuild of the latency, savings and noise-sweep tables and the energy-model validation from stored results | `src/build_summary_tables.py` |
| Comparison of `params.json` with the reference parameter values | `src/check_parameters.py` |

## Scope

The model describes one job at a time. It does not model queueing between jobs, data locality, regulatory restrictions, error mitigation or fault tolerance, and it is not a deployed scheduler service.
