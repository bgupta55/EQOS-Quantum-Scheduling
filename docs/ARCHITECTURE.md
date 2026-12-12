# EQOS System Architecture & Scheduling Formulations

This document describes the architectural design, formal model definitions, and algorithmic guarantees underpinning **EQOS** (Energy-aware Quantum Orchestration and Scheduling) and **Predictive-EQOS**.

---

## 1. System Overview

In hybrid quantum–HPC cloud environments, users submit quantum circuits with a target accuracy or fidelity requirement $\tau \in (0, 1]$. The orchestration system must select:
1. A candidate execution backend $b \in \mathcal{B}$ (e.g., superconducting QPU, trapped-ion QPU, or classical HPC state-vector simulator).
2. An optimal shot allocation $S \in \mathcal{S}$ (e.g., 256, 512, 1024, 2048, 4096, 8192 shots).

```
                      +-----------------------------+
                      | User Circuit & Threshold    |
                      |  - Circuit DAG / OpenQASM   |
                      |  - Fidelity Constraint: tau |
                      +--------------+--------------+
                                     |
                                     v
                      +-----------------------------+
                      |       EQOS Orchestrator     |
                      |                             |
                      |  1. Candidate Generator     |
                      |  2. Fidelity & Precision    |
                      |     Feasibility Filter      |
                      |  3. Attributed Energy Min.  |
                      +--------------+--------------+
                                     |
             +-----------------------+-----------------------+
             |                       |                       |
             v                       v                       v
     +---------------+       +---------------+       +---------------+
     | Superconduct. |       | Trapped-Ion   |       | Classical HPC |
     |   SC-A / SC-B |       |     TI-C      |       |  SIM-fallback |
     +---------------+       +---------------+       +---------------+
```

---

## 2. Energy Formulation

### Total Attributed Energy
For a backend $b$ running a circuit $c$ with $S$ shots:

$$E_{\text{total}}(c, b, S) = E_{\text{idle\_attributed}}(c, b, S) + E_{\text{active}}(c, b, S)$$

where:
- **Attributed Idle Energy**: Dilution refrigerator, cryostat, and baseline control electronics power apportioned over execution wall time:
  $$E_{\text{idle\_attributed}} = P_{\text{idle}}(b) \cdot T_{\text{wall}}(c, b, S)$$
- **Active Gate Energy**: Dynamic energy consumed during microwave pulse generation and readout:
  $$E_{\text{active}} = S \cdot \left( n_{1q} \cdot E_{1q}(b) + n_{2q} \cdot E_{2q}(b) + n_{\text{meas}} \cdot E_{\text{meas}}(b) \right)$$
- **Wall Time**:
  $$T_{\text{wall}}(c, b, S) = S \cdot \left( d_{1q} \cdot t_{1q}(b) + d_{2q} \cdot t_{2q}(b) + t_{\text{meas}}(b) \right)$$

---

## 3. Scheduling Policies

### Feasible Set $\mathcal{F}(c, \tau)$
A candidate tuple $(b, S)$ is feasible if the predicted circuit fidelity $F(c, b)$ meets or exceeds the required threshold $\tau$:
$$\mathcal{F}(c, \tau) = \left\{ (b, S) \in \mathcal{B} \times \mathcal{S} \;\middle|\; F(c, b) \ge \tau \right\}$$

### EQOS (Exact Optimization)
$$\pi_{\text{EQOS}}(c, \tau) = \arg\min_{(b, S) \in \mathcal{F}(c, \tau)} E_{\text{total}}(c, b, S)$$

### Predictive-EQOS (Imperfect Energy Estimation)
In real-world settings, the exact energy consumption is subject to estimation error $\eta \sim \mathcal{N}(0, \sigma^2)$:
$$\tilde{E}_{\text{total}} = E_{\text{total}} \cdot (1 + \eta)$$
$$\pi_{\text{PEQOS}}(c, \tau) = \arg\min_{(b, S) \in \mathcal{F}(c, \tau)} \tilde{E}_{\text{total}}(c, b, S)$$

### Baseline Policies (Objective Representatives)
- **Fidelity-first**: $\arg\max_{(b, S) \in \mathcal{F}} F(c, b)$ (favors highest fidelity, e.g., MQT-Predictor / QFOR heuristic).
- **Cost-first**: $\arg\min_{(b, S) \in \mathcal{F}} \text{Cost}(c, b, S)$.
- **Time-first**: $\arg\min_{(b, S) \in \mathcal{F}} T_{\text{wall}}(c, b, S)$.
- **Balanced**: Multi-objective harmonic normalization across fidelity, cost, and time.
- **MinQueueWait-Greedy**: $\arg\min_{(b, S) \in \mathcal{F}} \bar{W}_{\text{queue}}(b)$.
- **RoundRobin-Feasible**: Feasibility-constrained round-robin distribution.

---

## 4. Theoretical Guarantees

### Property 1 (Energy Dominance by Construction)
Because EQOS minimizes attributed energy directly over the feasible set $\mathcal{F}(c, \tau)$, for any alternative policy $\pi$ defined over the same candidate space:
$$E_{\text{total}}(\pi_{\text{EQOS}}(c, \tau)) \le E_{\text{total}}(\pi(c, \tau)) \quad \forall (c, \tau) \text{ where } \mathcal{F}(c, \tau) \neq \emptyset$$

This property establishes that EQOS's energy superiority under perfect information is a structural guarantee. The empirical research focus is thus the robustness of **Predictive-EQOS** under estimation error $\sigma \in [0.05, 0.35]$.
