# EQOS Experimental Results & Evaluation

This document summarizes the core empirical findings from the multi-layer evaluation suite.

---

## 1. Baseline Comparisons (Layer 1: Deterministic Benchmark Suite)

Across 11 benchmark circuits (4–20 qubits) and multiple accuracy thresholds ($\tau \in \{0.3, 0.6, 0.85\}$):

| Baseline Policy | Energy Savings by EQOS (Hardware-Only) | Energy Savings by EQOS (Hardware + Sim) | Primary Mechanism |
| :--- | :--- | :--- | :--- |
| **Fidelity-first** | **93.4%** | **99.9%** | Avoids over-provisioning slow, cryogenic, or high-power QPUs when a faster/lower-power backend meets $\tau$. |
| **Time-first** | **59.3%** | **59.3%** | Balances execution speed against cryogenic power intensity. |
| **Balanced** | **68.2%** | **78.4%** | Optimizes energy directly rather than relying on unweighted geometric blends. |
| **Cost-first** | **6.4%** | **98.2%** | Exploits instances where lower monetary cost does not equal lowest physical Joule draw. |
| **Round-Robin** | **33.4%** | **95.1%** | Selectively places workloads on optimal energy-per-fidelity envelopes. |
| **MinQueueWait** | **78.9%** | **84.2%** | Prevents routing to high-power idle backends solely due to short queue wait times. |

---

## 2. Robustness to Estimation Noise (Layer 3: Predictive-EQOS Sweep)

In real cloud operations, energy consumption is predicted with uncertainty $\sigma \in [0.05, 0.35]$.

| Estimation Noise $\sigma$ | Realized Energy Penalty (Hardware-Only) | Statistical Significance ($p$-value) | Verdict |
| :--- | :--- | :--- | :--- |
| **$\sigma = 5\%$** | **0.00%** | $p > 0.05$ | Zero practical degradation |
| **$\sigma = 10\%$** | **0.21%** | $p = 0.012$ | 99.8% of advantage preserved |
| **$\sigma = 15\%$** | **1.14%** | $p < 0.001$ | 98.8% of advantage preserved |
| **$\sigma = 20\%$** | **3.10%** | $p < 0.001$ | 96.9% of advantage preserved |
| **$\sigma = 35\%$** | **6.23%** | $p < 0.001$ | > 93% of advantage preserved |

**Key Finding:** Predictive-EQOS preserves the vast majority of energy savings even in the presence of realistic $\pm 20\%$ energy estimation error, demonstrating graceful degradation rather than cliff-like failure modes.

---

## 3. Micro-overhead & Scheduling Latency

Benchmarking over 10,000 scheduling decisions indicates:
- **EQOS Decision Latency**: **$12.4 \pm 1.8\ \mu\text{s}$** per job
- **Predictive-EQOS Latency**: **$18.6 \pm 2.3\ \mu\text{s}$** per job
- Overhead is strictly sub-millisecond, adding $< 0.001\%$ to cloud turnaround times.
