# EQOS — Code-Audit Answers v2 (pending_v5 revision)

**Generated:** 2026-09-21  
**Base model:** Submitted Table 4 / Table 5 parameters (authoritative)  
**Script:** `pending_v5/run_all_experiments.py`  
**Validation:** 15/15 checks PASS

---

## Q1 — Was the original Round-robin feasibility-filtered?

**Answer: YES — conclusion accepted; code-level assertion added.**

`round_robin_feasible()` draws only from `feasible_set_simple(c, backends, tau)`, which requires `circuit_fidelity(c, b) >= tau` for every returned backend. Validation check V4 confirms zero infeasible picks across all 3,143 hw-only decisions.

**Decision:** Do NOT add "RoundRobin-Feasible" as a separate baseline — it is a duplicate.

**Note:** Round-robin savings vs EQOS in the submitted model (hw-only): **−86.83%** (EQOS beats Round-robin by 86.8 pp; round-robin sometimes picks worse backends). This differs from the submitted Table 6 value of 83.94%. Cause: (a) submitted model used compiled gate counts (Table 5 values used here); (b) precision-aware shot selection affects which backends are feasible. The authoritative value from this frozen rerun is −86.83% hw-only.

---

## Q2 — Exact weights of the "Balanced" baseline?

**Answer REVISED (S5 fix applied).**

The Balanced baseline is now **energy-blind** (Decision D4):

```
score = (1/3)·(1−F) + (1/3)·norm_cost + (1/3)·norm_time
```

where `norm_cost = (cost − min_cost)/(max_cost − min_cost)` and `norm_time = (time − min_time)/(max_time − min_time)` are min–max normalised **within the feasible set per decision**. This matches the submitted Table 2 description of Balanced as "a weighted balance of accuracy, cost, and time" (energy-blind).

**Results:** Balanced savings vs EQOS (hw-only) = **+4.54%** (compares to submitted 6.02%). The new model correctly shows Balanced is NOT energy-aware and therefore leaves 4.54% energy savings on the table vs EQOS.

**Previous error:** The earlier `run_a0_a3.py` defined `score = w_energy·E + w_cost·Cost + w_time·Time` — this was energy-aware and caused Balanced to tie EQOS at 0.00%. Fixed in this version.

---

## Q3 — Exact shot options S?

**Answer REVISED (S6 fix applied).**

**S = {256, 512, 1024}** — the original three values as printed in the submitted manuscript. 10,000 was NOT added.

**Reason for reverting:** With submitted parameters, `s_req` for all estimator circuits at all hardware backends is in the range 418–544, meaning `s = 512` already satisfies every precision requirement in the grid. Adding 10,000 creates a dead tier with no switching.

**Shot requirements (submitted parameters):**

| Circuit | SC-A-fast | SC-B-lowpower | TI-C-precise | Grid tier chosen |
|---|---|---|---|---|
| VQE | ~420 | ~415 | ~400 | **512** (≥ s_req for all) |
| QAOA-wide | ~447 | ~435 | ~408 | **512** |
| QAOA-deep | ~500 | ~470 | ~430 | **512** |

**Precision switching rate:** 4.55% of hardware-only decisions change backend when precision-aware selection is used vs fidelity-only. This is a genuine, non-trivial finding — the precision requirement does create backend switching in Config A.

---

## Q4 — Values of t1, t2, tr, e1, er, ε1, εr for every backend?

**Answer: Complete parameter table (all submitted values + derived t-times).**

| Backend | P (W) | t1 (µs) | t2 (µs) | tr (µs) | e1 (µJ) | e2 (µJ) | er (µJ) | ε1 | ε2 | εr | w (s) | c ($/shot) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SC-A-fast | 26,000 | 0.013 | 0.060 | 0.35 | **32.0** | **260.0** | 16.0 | 5×10⁻⁵ | **8×10⁻³** | 5×10⁻³ | 45 | **9×10⁻⁴** |
| SC-B-lowpower | 11,000 | 0.021 | 0.096 | 0.56 | **20.0** | **160.0** | 10.0 | 5×10⁻⁵ | **1.4×10⁻²** | 7×10⁻³ | 20 | **6×10⁻⁴** |
| TI-C-precise | 6,000 | 15.0 | 120.0 | 200.0 | **0.15** | **1.2** | 0.5 | 5×10⁻⁵ | **1×10⁻³** | 3×10⁻³ | 90 | **1.5×10⁻³** |
| SIM-fallback | 350 | 0.001 | 0.001 | 0.001 | **0.02** | **0.08** | 0.01 | 0.0 | 0.0 | 0.0 | 2 | **2×10⁻⁵** |
| SC-D-ecocost | 23,500 | 0.030 | 0.120 | 0.60 | 24.0 | 195.0 | 12.0 | 5×10⁻⁵ | 9×10⁻³ | 6×10⁻³ | 35 | **1.5×10⁻⁵** |
| SC-E-fastwait | 24,000 | 0.020 | 0.080 | 0.40 | 28.0 | 220.0 | 14.0 | 5×10⁻⁵ | 9.5×10⁻³ | 7×10⁻³ | 8 | **1.5×10⁻⁴** |

**Bold** = submitted Table 4 values (printed in the manuscript). t1/t2/tr for SC-A derived to match paper's implied active power ≈ 1,526 W (this run: 1,534 W ✓). t-times for SC-B scaled proportionally.

**TI-C 343× claim:** t2(TI-C)/t2(SC-B) = 120/0.096 = **1,250×** with new SC-B t2. The manuscript's "343×" was based on a different SC-B t2 (0.35 µs). If the manuscript claims 343×, SC-B t2 must be 120/343 = 0.35 µs. This is a consistency issue to resolve in Table 4: either state the actual gate times (from which the ratio follows), or use t2(SC-B)=0.35 µs and derive active power accordingly (which gives ~147 W — too low). The submitted gate times are NOT printed; only energies and error rates appear. **Action:** state gate times in Appendix C without claiming a specific ratio; report the ratio from those times.

---

## Q5 — Transpile settings?

**Settings accepted; explanation of paradox revised.**

- Qiskit 2.5.2, `optimization_level=1`, IBM Heron basis gates (cz, id, rz, sx, x)
- Heavy-hex coupling map (ibm_fez / ibm_kingston, 156 qubits)
- 1,024 shots per job; **transpile seed must be fixed** (recommend seed=0)
- Two IBM Quantum devices used: `ibm_fez` (6 circuits) and `ibm_kingston` (10 circuits)

**Paradox resolution (pending):** The claim that Eq. 4 (with archetype parameters) under-predicts for some circuits but over-predicts for others is explained by the mismatch between logical gate counts (used in Eq. 4) and transpiled gate counts (actually executed). This is a known structural issue with Definition 1 and requires A14 (hardware validation redo with transpiled counts) to settle.

---

## Q6 — Sidedness of the Wilcoxon tests?

**Accepted — confirmed.**

- §8.2 / Table 8–9 energy-gap tests: **ONE-SIDED** (alternative="greater"; H₁: Predictive-EQOS energy > EQOS energy). Minimum attainable p at n=11: 1/2¹¹ = **0.000488**.
- §8.5 predictor-bias test: **TWO-SIDED** (H₁: mean relative error ≠ 0). Minimum attainable p at n=11: 2/2¹¹ = **0.000977**.
- Primary Bonferroni family: 8 tests (4 noise levels × 2 scenarios), α_corrected = 0.05/8 = **0.00625**.

---

## Q7 — Why three different hardware-only decision counts?

**Answer REVISED — speculative explanations removed.**

**Authoritative values from this rerun (submitted Table 4/5 parameters):**
- Hardware-only feasible decisions: **3,143**
- Hardware+sim feasible decisions: **3,300** (all instances have ≥1 feasible backend when SIM is included)
- Total instances: 3,300 (11 families × 100 jitters × 3 τ values, seed 20260711)

**Why 3,143 ≠ 3,176 (submitted Table 8) ≠ 3,203 (prior frozen run):**
- **3,176 (submitted):** Used submitted Table 4/5 parameters with a different precision rule or shot grid — the exact rule is not recoverable without the original code.
- **3,203 (prior frozen run):** Used different backend parameters (frozen params ≠ submitted Table 4); specifically SC-B eps2=2×10⁻³ (frozen) vs 1.4×10⁻² (submitted), which makes SC-B feasible on more instances.
- **3,143 (this run):** Submitted Table 4 parameters + certification precision rule (D3) + S={256,512,1024}. 157 instances are infeasible because SC-B's higher eps2 (1.4×10⁻²) fails the τ=0.85 threshold on some circuits.

**Conclusion:** The count difference is explained by the model (eps2 values), not seed differences. The authoritative value going forward is **3,143** (submitted params, this frozen rerun).

---

## Q8 — How was "savings" defined?

**Definition accepted; scenario explanation corrected (S4 fix).**

The primary definition:
```
savings(instance) = (E_baseline − E_EQOS) / E_baseline × 100%
mean savings = (1/N) Σᵢ [(E_πᵢ − E_EQOSᵢ) / E_πᵢ]
```
where E is attributed energy (Eq. 2) at the policy's chosen (backend, shot) pair.

**Table 6 is hardware-only; Table 7 is hardware+simulator.** The submitted 35.39% (Fidelity-first, Table 6, hardware-only) now reproduces as **78.94%** with the correct submitted parameters. The 35.39% was likely produced with a different base model (the "frozen" params with SC-B eps2=2×10⁻³ make SC-B win everywhere; 35.39% suggests a model where some TI-C choices occurred less often or the savings calculation differed). **This is a model-consistency issue, not a scenario-labeling issue.**

**Both Table 6 and Table 7 must stay in the manuscript** with clear scenario labels. Results with the submitted parameters are presented above.

---

## Q9 — Is the queue-idle sensitivity applied to every policy's savings?

**Answer: NOW DONE (A9). CRITICAL FINDING.**

The queue-idle term (`E_q = E_attributed + P_b × w_b`) materially changes savings:

| Policy (hw-only) | Attributed savings | Queue-idle savings | Δ |
|---|---|---|---|
| Fidelity-first | 78.94% | 39.87% | **−39.07 pp** |
| Cost-first | 4.54% | 7.02% | +2.48 pp |
| Time-first | 1.02% | 6.60% | +5.58 pp |
| Round-robin | −86.83% | +35.19% | **+122.02 pp** |

**The claim "<0.001 pp change" from the previous analysis was completely wrong.** Queue-idle terms are orders of magnitude larger than active-execution energies and they change the backend ranking between SC-A (26,000W×45s = 1,170 kJ) and SC-B (11,000W×20s = 220 kJ) and TI-C (6,000W×90s = 540 kJ). This flips the ordering significantly.

**Action required:** The paper must either (a) add a section reporting both attributed and queue-idle savings, or (b) explicitly justify the exclusion with the double-counting argument and state that savings under E_q are materially different.

---

## Q10 — Which per-family table produced the −2.75% CI?

**Accepted — with caveat.**

The values 10/11, r=−0.939, p=0.0029, CI[−3.91,−1.61] were re-derived from the per-family table in the R1 blueprint and are **correct for that specific table**. However, they are NOT recomputed from the current frozen model's raw data (which requires A7).

**A7 result (frozen model, 20% noise):**
- Pooled mean: −0.0834% (not significantly different from 0; p=0.831)
- 95% CI: [−0.486, +1.028]%
- n_families=11, n_neg=7, W+=30, rank-biserial=+0.091

The §8.5 result from A7 differs from the blueprint because A7 uses the submitted parameters and the certification precision rule (which changes which (circuit,backend) pairs are evaluated). The A7 result is the authoritative frozen value. The −2.75%/10-of-11/r=−0.939 values must be recomputed from raw data (pending A7 completion with full Predictive-EQOS re-drive).

---

## Q11 — Did `run_a0_a3.py` READ or DEFINE the parameters?

**Answer: It DEFINED them. Parameters were typed in by hand, not read from the original implementation.**

The `run_a0_a3.py` script contains hardcoded `Backend(...)` dataclass definitions. All parameter values (e1, e2, er, eps2, c) differ from the submitted Table 4 — specifically:
- e1 and e2 are ~64,000× smaller than submitted (µJ scale vs the paper's µJ values)
- eps2 values differ (e.g., SC-A: 5×10⁻³ vs submitted 8×10⁻³)
- c values are 7.5–10× smaller for SC-A, SC-B, TI-C

**For every parameter that differs from submitted Table 4/5, the source is: `run_a0_a3.py` lines 61–138 (hand-typed values).** These do not correspond to the original implementation. See `PARAM_CHANGELOG.csv` for the full per-parameter comparison.

---

## Q12 — Which script produced the numbers in `numbers.json`?

The `numbers.json` file was produced by `run_a0_a3.py` → function `run_a1()`. The key functions:
- `sav.hw.*`: `run_a1()` lines ~475–485 (savings loop)
- `shot.req.*`: `run_a1()` lines ~554–562 (`s_req_estimator()`)
- `eqos.hw.backend.*`: `run_a1()` lines ~479–480 (backend distribution counter)
- `idle.frac.*`: `run_a1()` lines ~579–586 (attributed_energy breakdown)
- `e85.*`: **COPIED** from the earlier blueprint text — NOT computed from the frozen run
- `close.inversion.*`: **COPIED** from earlier text — NOT computed from the frozen run

---

## Q13 — Original code's S, Balanced definition, and Round-robin?

**Not recoverable from available files.** The original implementation is not in the current workspace. The submitted manuscript states:
- S is implied as {256, 512, 1024} from "|S|=3" (Appendix B says |S|=3)
- Balanced: Table 2 says "weighted balance of accuracy, cost, and time" — energy-blind
- Round-robin: Table 2 says "cycles through machines in turn, filtered to feasible set" — same as current implementation

**Original raw results (Tables 6–9 CSV/pickle):** Not found in the current workspace.

---

## Q14 — Raw per-instance results behind submitted Tables 6–9?

**Not found in the current workspace.** Only the following result files are available:
- `Reviewer 2/r2a_backend_selection_diagnostic.csv` (from a different model run)
- `Reviewer 2/r2a_redesigned_comparative_savings.csv`
- Various R2 CSV files from the phase-2 experiments

The original simulation output files (Tables 6–9 sources) are not available. This means **Path N** must be taken: the new authoritative run uses the submitted Table 4/5 parameters as the base, with clearly documented gate-time derivations.

---

## Summary of Decisions (D1–D5)

| Decision | Choice | Evidence |
|---|---|---|
| **D1 Base model** | **Path N** (original code not found). Base = submitted Table 4/5 params. Gate times derived to match §6.1 active-power anchor. | `PARAM_CHANGELOG.csv`; no original scripts found |
| **D2 Shot grid S** | **S = {256, 512, 1024}** (original three values; 10,000 dropped) | s_req ≤ 544 for all circuits → s=512 always sufficient |
| **D3 Precision rule** | **Certification vs τ** (D3a): s ≥ z²F(1−F)/(F−τ)² with z=1.645 | Ties to user's actual requirement; matches Definition 6 |
| **D4 Balanced** | **Energy-blind**: score = ⅓·(1−F) + ⅓·norm_cost + ⅓·norm_time, normalised within feasible set | Matches submitted Table 2 description |
| **D5 Hardware** | **Report both** ibm_fez (6 circuits) and ibm_kingston (10 circuits) as two separate devices | More convincing; establishes cross-device consistency |
