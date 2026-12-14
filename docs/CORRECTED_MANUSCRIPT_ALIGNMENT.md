# Manuscript Alignment & Exact Headline Numbers

This document verifies the exact alignment of parameters, tables, and headline numbers between the codebase and the submitted *Journal of Grid Computing* (JGC) manuscript.

---

## 1. Publication Metadata
- **Journal**: *Journal of Grid Computing* (Springer Nature)
- **Document Class**: `\documentclass[pdflatex,sn-mathphys,Numbered]{sn-jnl}`
- **Article Title**: *EQOS: An Energy-Aware Resource Scheduling Framework for Hybrid Quantum–HPC Grid Environments*
- **Running Title**: *EQOS: Energy-Aware Resource Scheduling for Hybrid Quantum–HPC Grids*
- **Submission ID**: `1337e9d4-32aa-4c57-ac7f-59f27ad7030a`

---

## 2. Frozen Table 4 & Table 5 Parameter Matrix

### Backend Profiles (Table 4)
- **SC-A-fast**: $P=26,000\text{ W}$, $t_1=0.013\ \mu\text{s}$, $t_2=0.060\ \mu\text{s}$, $t_r=0.35\ \mu\text{s}$, $e_1=32.0\ \mu\text{J}$, $e_2=260.0\ \mu\text{J}$, $e_r=16.0\ \mu\text{J}$, $\epsilon_1=5\times 10^{-5}$, $\epsilon_2=8\times 10^{-3}$, $\epsilon_r=5\times 10^{-3}$, $w=45.0\text{ s}$, $c=\$0.00090$.
- **SC-B-lowpower**: $P=11,000\text{ W}$, $t_1=0.021\ \mu\text{s}$, $t_2=0.096\ \mu\text{s}$, $t_r=0.56\ \mu\text{s}$, $e_1=20.0\ \mu\text{J}$, $e_2=160.0\ \mu\text{J}$, $e_r=10.0\ \mu\text{J}$, $\epsilon_1=5\times 10^{-5}$, $\epsilon_2=1.4\times 10^{-2}$, $\epsilon_r=7\times 10^{-3}$, $w=20.0\text{ s}$, $c=\$0.00060$.
- **TI-C-precise**: $P=6,000\text{ W}$, $t_1=15.0\ \mu\text{s}$, $t_2=120.0\ \mu\text{s}$, $t_r=200.0\ \mu\text{s}$, $e_1=0.15\ \mu\text{J}$, $e_2=1.2\ \mu\text{J}$, $e_r=0.5\ \mu\text{J}$, $\epsilon_1=5\times 10^{-5}$, $\epsilon_2=1.0\times 10^{-3}$, $\epsilon_r=3\times 10^{-3}$, $w=90.0\text{ s}$, $c=\$0.00150$.
- **SIM-fallback**: $P=350\text{ W}$, $t_1=0.001\ \mu\text{s}$, $t_2=0.001\ \mu\text{s}$, $t_r=0.001\ \mu\text{s}$, $e_1=0.02\ \mu\text{J}$, $e_2=0.08\ \mu\text{J}$, $e_r=0.01\ \mu\text{J}$, $\epsilon=0$, $w=2.0\text{ s}$, $c=\$0.00002$.

### Benchmark Circuits (Table 5)
1. **QFT**: 5 qubits, $g_1=47$, $g_2=26$, $m=5$
2. **Grover**: 5 qubits, $g_1=186$, $g_2=72$, $m=4$
3. **VQE**: 4 qubits, $g_1=48$, $g_2=6$, $m=4$ (estimator)
4. **QAOA-wide**: 6 qubits, $g_1=55$, $g_2=14$, $m=6$ (estimator)
5. **QAOA-deep**: 4 qubits, $g_1=66$, $g_2=18$, $m=4$ (estimator)
6. **BV**: 6 qubits, $g_1=21$, $g_2=3$, $m=5$
7. **DJ**: 5 qubits, $g_1=27$, $g_2=4$, $m=4$
8. **GHZ**: 6 qubits, $g_1=3$, $g_2=5$, $m=6$
9. **Rep**: 5 qubits, $g_1=4$, $g_2=6$, $m=5$
10. **QFT-16q**: 16 qubits, $g_1=421$, $g_2=264$, $m=16$
11. **GHZ-20q**: 20 qubits, $g_1=3$, $g_2=19$, $m=20$

---

## 3. Verified Headline Results Matching the Manuscript

| Claim / Metric in Manuscript | Exact Value Reported in JGC Paper | Script / Source |
| :--- | :--- | :--- |
| **Mean per-job savings vs baselines** | **1.0%–78.9%** (energy-weighted: **0.007%–44%**) | `run_all_experiments.py` (Block R & A6) |
| **Cost & turnaround overhead** | **2.6%** over Cost-first, **2.3%** over Time-first | `run_all_experiments.py` (A6) |
| **IBM 2Q error scaling impact** | Cuts saving vs Fidelity-first **to 36%** | `run_all_experiments.py` (A6) |
| **Synthetic stress test (Config B)** | **45.9%** vs Cost-first, **29.8%** vs Time-first | `run_all_experiments.py` (A12) |
| **Predictive-EQOS noise sweep gap** | **0.1%, 2.1%, and 4.9%** at $\sigma \in \{10\%, 20\%, 35\%\}$ | `run_all_experiments.py` (A6) |
| **Marginal accounting facility impact** | **$\le 0.002\%$** on always-on fleet | `run_all_experiments.py` (A8) |
| **Hardware validation error (`ibm_kingston`)** | SC-A over-predicts success by **up to 24 points** | `results/anchor_test_results.json` |
| **Decision latency** | **$\approx 1\text{ ms}$** at 500 candidates | `results/a16_latency.csv` / Table 3 |
