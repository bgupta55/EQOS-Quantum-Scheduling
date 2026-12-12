# EQOS Energy & Hardware Calibration Guide

This document specifies the empirical literature calibration and physical grounding of the four backend archetypes evaluated in EQOS.

---

## 1. Physical Backend Profiles

| Parameter | SC-A-fast | SC-B-lowpower | TI-C-precise | SIM-fallback | Empirical Anchor / Source |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Technology** | Superconducting | Superconducting | Trapped-Ion | Classical HPC Node | — |
| **Qubit Count** | 27 qubits | 16 qubits | 32 qubits | 30 qubits | Physical hardware limits |
| **Idle Power ($P_{\text{idle}}$)** | 26,000 W (26 kW) | 11,000 W (11 kW) | 6,000 W (6 kW) | 350 W | Google Sycamore & IonQ Forte |
| **Active Power Additive** | ~1.5 kW | ~0.8 kW | < 1 W | ~150 W | arXiv:2306.12346 |
| **1-Qubit Gate Time ($t_{1q}$)** | 35 ns | 60 ns | 10,000 ns (10 $\mu$s) | 500 ns | Measured gate durations |
| **2-Qubit Gate Time ($t_{2q}$)** | 300 ns | 450 ns | 200,000 ns (200 $\mu$s) | 2,000 ns | Measured 2Q pulse times |
| **Readout Time ($t_{\text{meas}}$)** | 800 ns | 1,200 ns | 50,000 ns (50 $\mu$s) | 100 ns | Dispersive / fluorescence |
| **1-Qubit Gate Error ($\epsilon_{1q}$)** | $3.0 \times 10^{-4}$ | $6.0 \times 10^{-4}$ | $5.0 \times 10^{-5}$ | 0.0 (ideal) | Randomized benchmarking |
| **2-Qubit Gate Error ($\epsilon_{2q}$)** | $8.0 \times 10^{-3}$ | $1.4 \times 10^{-2}$ | $2.0 \times 10^{-3}$ | 0.0 (ideal) | Cross-resonance / Molmer-Sorensen |
| **Readout Error ($\epsilon_{\text{meas}}$)** | $1.5 \times 10^{-2}$ | $2.5 \times 10^{-2}$ | $5.0 \times 10^{-3}$ | 0.0 (ideal) | SPAM error rate |
| **Cost per Shot** | $0.00090 | $0.00045 | $0.01500 | $0.00005 | Cloud provider pricing models |

---

## 2. Empirical Validation Anchors

1. **Google Sycamore Dilution Refrigerator Baseline (Arute et al., Nature 2019, SI Sec. H)**
   - Measured electrical power draw of the continuous cryogenic cooling infrastructure: ~10 kW compressor + ~10–13 kW water chiller + ~3 kW control rack $\approx$ **26 kW**.
2. **HPC-QPU Co-Location Case Studies (arXiv:2509.12949, arXiv:2306.12346)**
   - Confirms steady-state 20–30 kW cryogenic baseline for sub-Kelvin superconducting QPUs.
   - Confirms active dynamic pulse generation adds ~1–2 kW over the idle baseline during gate execution.
3. **IonQ Forte Trapped-Ion Empirical Audit (Knitter et al., 2026)**
   - Measured average power draw of ~5 kW for trapped-ion vacuum, laser, and RF trapping infrastructure, validating the 6 kW order-of-magnitude parameter for TI-C-precise.

---

## 3. Custom Calibration Hooks

To calibrate EQOS for custom hardware backends in your own facility:

```python
from eqos import EnergyModel, BackendProfile

my_custom_qpu = BackendProfile(
    name="Custom-QPU-40q",
    family="superconducting",
    n_qubits=40,
    single_qubit_gate_time_ns=25.0,
    two_qubit_gate_time_ns=180.0,
    readout_time_ns=600.0,
    idle_power_w=22500.0,              # Measured steady-state cryostat power
    single_qubit_gate_energy_uj=28.0,
    two_qubit_gate_energy_uj=210.0,
    readout_energy_uj=1500.0,
    single_qubit_error=2.0e-4,
    two_qubit_error=5.0e-3,
    readout_error=1.0e-2,
    queue_wait_s_mean=30.0,
    cost_per_shot_usd=0.00100
)

model = EnergyModel(custom_profiles={"Custom-QPU-40q": my_custom_qpu})
```
