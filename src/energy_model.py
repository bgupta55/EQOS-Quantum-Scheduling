"""
energy_model.py
================
A transparent, gate-count-based ENERGY PROXY MODEL for quantum circuit
execution on heterogeneous backends.

*** HONESTY NOTE (read first) ***
This is NOT a measurement of real quantum hardware energy consumption.
No real QPU or HPC power-counter telemetry was available in this
environment. The constants below are illustrative, order-of-magnitude
placeholders loosely motivated by publicly discussed superconducting-
qubit control-electronics power draws (dilution refrigerator + control
rack, O(10-25 kW) continuous, with per-shot/per-gate marginal energy on
the order of mJ-J depending on gate time and control pulse complexity).
They are NOT taken from a specific verified paper's calibrated table,
and MUST be replaced with site-specific calibration data (e.g. from a
real HPC facility's PDU/power-counter logs and a QPU vendor's published
or measured per-shot energy) before any number derived from this model
is reported as a real-world result in a manuscript.

Everything computed by this module is labeled "simulated" / "model-based"
throughout the pipeline. It is useful for:
  1. Giving the EQOS scheduler a consistent, structured objective to
     optimize against in simulation.
  2. Comparing scheduling POLICIES against each other under a shared,
     controlled model (fair, apples-to-apples comparison) -- this is
     valid even though the absolute Joule values are illustrative.
  3. Providing a ready-made calibration hook (`EnergyModel.calibrate`)
     for a human author to plug in real measured constants later.
"""
from __future__ import annotations
import dataclasses
from typing import Dict


@dataclasses.dataclass
class BackendProfile:
    """Static physical/operational characteristics of a simulated backend.

    All numeric fields are ILLUSTRATIVE PLACEHOLDERS (see module docstring).
    """
    name: str
    family: str                      # "superconducting" | "trapped_ion" | "simulator"
    n_qubits: int
    single_qubit_gate_time_ns: float
    two_qubit_gate_time_ns: float
    readout_time_ns: float
    idle_power_w: float               # continuous baseline draw (cryostat/control rack, or CPU/GPU node for simulator)
    single_qubit_gate_energy_uj: float   # marginal energy per 1q gate, microjoules
    two_qubit_gate_energy_uj: float      # marginal energy per 2q gate, microjoules
    readout_energy_uj: float
    single_qubit_error: float
    two_qubit_error: float
    readout_error: float
    queue_wait_s_mean: float          # mean cloud queue wait, seconds
    cost_per_shot_usd: float


BACKEND_PROFILES: Dict[str, BackendProfile] = {
    "SC-A-fast": BackendProfile(
        # TWO independent real-world anchors now inform this backend (see
        # docs/ENERGY_MODEL_VALIDATION.md and paper Sec. 5.1 for full detail):
        #   (1) idle_power_w = 26,000 W: Google's Sycamore processor measured this
        #       average power draw during its 2019 supremacy run (~10 kW dilution-
        #       refrigerator compressor + ~10-13 kW chilled-water cooling + ~3 kW
        #       classical control electronics), reported DIRECTLY in the paper's own
        #       supplementary information: Arute et al., "Quantum supremacy using a
        #       programmable superconducting processor," Nature 574, 505-510 (2019),
        #       Supplementary Information Sec. H. Cross-checked against two further
        #       independent sources that both report the same 20-30 kW order of
        #       magnitude for superconducting-QC idle/cooling power: a 20-qubit HPC
        #       integration case study (arXiv:2509.12949, ~30 kW peak) and a general
        #       quantum-HPC feasibility review (arXiv:2306.12346, "20-30 kW").
        #   (2) The per-gate active-energy constants below are scaled so that a
        #       typical circuit's IMPLIED active-power delta (energy spent actively
        #       executing gates, above the idle baseline) falls within the ~1-2 kW
        #       range independently reported by the same quantum-HPC feasibility
        #       review (arXiv:2306.12346: "when applications run they add, on
        #       average, 1-2 kW to the power budget") -- this is a second, separate
        #       calibration target from a different published source, not merely a
        #       rescaling of the idle-power anchor.
        name="SC-A-fast", family="superconducting", n_qubits=27,
        single_qubit_gate_time_ns=35, two_qubit_gate_time_ns=300,
        readout_time_ns=800,
        idle_power_w=26000.0,
        single_qubit_gate_energy_uj=32.0, two_qubit_gate_energy_uj=260.0,
        readout_energy_uj=1800.0,
        single_qubit_error=3.0e-4, two_qubit_error=8.0e-3, readout_error=1.5e-2,
        queue_wait_s_mean=45.0, cost_per_shot_usd=0.00090,
    ),
    "SC-B-lowpower": BackendProfile(
        # Illustrative variant scaled down from the SC-A anchors (~42% on idle
        # power) to represent a smaller/more efficient cryostat -- NOT an
        # independent measurement of any specific named device. Active-energy
        # constants are scaled by the same factor used to calibrate SC-A-fast
        # against the ~1-2 kW active-power literature figure.
        name="SC-B-lowpower", family="superconducting", n_qubits=16,
        single_qubit_gate_time_ns=60, two_qubit_gate_time_ns=450,
        readout_time_ns=1200,
        idle_power_w=11000.0,
        single_qubit_gate_energy_uj=20.0, two_qubit_gate_energy_uj=160.0,
        readout_energy_uj=1200.0,
        single_qubit_error=5.0e-4, two_qubit_error=1.4e-2, readout_error=2.2e-2,
        queue_wait_s_mean=20.0, cost_per_shot_usd=0.00060,
    ),
    "TI-C-precise": BackendProfile(
        # Trapped-ion archetype: much slower gates, much better fidelity, and
        # different (vacuum+laser, not dilution-fridge) cooling overhead.
        # Illustrative, loosely motivated by the general trapped-ion-vs-
        # superconducting speed/fidelity trade-off discussed in Webber et al. 2022
        # (AVS Quantum Science 4, 013801). No independently-verified public power
        # measurement for a trapped-ion system was located this session, so unlike
        # SC-A-fast/SC-B-lowpower, none of this backend's constants are
        # real-anchored -- stated explicitly here and in the paper's Limitations.
        name="TI-C-precise", family="trapped_ion", n_qubits=20,
        single_qubit_gate_time_ns=15000, two_qubit_gate_time_ns=120000,
        readout_time_ns=300000,
        idle_power_w=6000.0,
        single_qubit_gate_energy_uj=0.15, two_qubit_gate_energy_uj=1.2,
        readout_energy_uj=8.0,
        single_qubit_error=5.0e-5, two_qubit_error=1.0e-3, readout_error=3.0e-3,
        queue_wait_s_mean=90.0, cost_per_shot_usd=0.00150,
    ),
    "SIM-fallback": BackendProfile(
        name="SIM-fallback", family="simulator", n_qubits=32,
        single_qubit_gate_time_ns=5, two_qubit_gate_time_ns=15,
        readout_time_ns=5,
        idle_power_w=350.0,   # HPC node (CPU) draw
        single_qubit_gate_energy_uj=0.02, two_qubit_gate_energy_uj=0.08,
        readout_energy_uj=0.01,
        single_qubit_error=0.0, two_qubit_error=0.0, readout_error=0.0,
        queue_wait_s_mean=2.0, cost_per_shot_usd=0.00002,
    ),
}


@dataclasses.dataclass
class CircuitProfile:
    """Gate-level summary of a compiled circuit (from a real transpile pass)."""
    name: str
    n_qubits: int
    depth: int
    n_1q_gates: int
    n_2q_gates: int
    n_measure: int


@dataclasses.dataclass
class ExecutionEstimate:
    backend: str
    circuit: str
    shots: int
    energy_j: float
    energy_active_j: float
    energy_idle_j: float
    wall_time_s: float
    est_fidelity: float
    cost_usd: float
    predicted_energy_j: float = None  # set when a noisy pre-execution prediction is requested


class EnergyModel:
    """Composable energy/fidelity estimator: circuit x backend x shots -> estimate."""

    def __init__(self, profiles: Dict[str, BackendProfile] = None):
        self.profiles = profiles or BACKEND_PROFILES

    def calibrate(self, backend_name: str, **overrides):
        """Hook for a human author to inject real measured constants."""
        p = self.profiles[backend_name]
        self.profiles[backend_name] = dataclasses.replace(p, **overrides)

    def estimate(self, circ: CircuitProfile, backend_name: str, shots: int,
                 predicted_energy_noise_frac: float = 0.0, rng=None) -> ExecutionEstimate:
        """Compute a ground-truth ExecutionEstimate. If predicted_energy_noise_frac > 0,
        also attaches a NOISY energy prediction (ExecutionEstimate.predicted_energy_j)
        representing what an imperfect real-world energy model would estimate BEFORE
        execution (multiplicative log-normal-ish noise via Gaussian relative error).
        The true `energy_j` field is always the ground-truth value; policies that must
        choose blind (i.e. without oracle access to ground truth) use predicted_energy_j
        for their decision, and realized cost is read off the ground-truth field
        afterward -- this is what makes the EQOS-vs-Predictive-EQOS comparison a
        genuine stochastic question rather than one decided by construction."""
        p = self.profiles[backend_name]

        gate_time_s = (
            circ.n_1q_gates * p.single_qubit_gate_time_ns
            + circ.n_2q_gates * p.two_qubit_gate_time_ns
            + circ.n_measure * p.readout_time_ns
        ) * 1e-9
        wall_time_s = gate_time_s * shots + p.queue_wait_s_mean

        active_energy_j = (
            circ.n_1q_gates * p.single_qubit_gate_energy_uj
            + circ.n_2q_gates * p.two_qubit_gate_energy_uj
            + circ.n_measure * p.readout_energy_uj
        ) * shots * 1e-6
        idle_energy_j = p.idle_power_w * (gate_time_s * shots)
        total_energy_j = active_energy_j + idle_energy_j

        est_fidelity = (
            (1 - p.single_qubit_error) ** circ.n_1q_gates
            * (1 - p.two_qubit_error) ** circ.n_2q_gates
            * (1 - p.readout_error) ** circ.n_measure
        )

        cost = shots * p.cost_per_shot_usd

        predicted_energy_j = total_energy_j
        if predicted_energy_noise_frac > 0:
            if rng is None:
                raise ValueError("rng required when predicted_energy_noise_frac > 0")
            noise_factor = max(0.05, 1.0 + rng.normal(0, predicted_energy_noise_frac))
            predicted_energy_j = total_energy_j * noise_factor

        return ExecutionEstimate(
            backend=backend_name, circuit=circ.name, shots=shots,
            energy_j=total_energy_j, energy_active_j=active_energy_j,
            energy_idle_j=idle_energy_j, wall_time_s=wall_time_s,
            est_fidelity=est_fidelity, cost_usd=cost,
            predicted_energy_j=predicted_energy_j,
        )
