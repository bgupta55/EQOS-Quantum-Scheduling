"""
experiment_shot_accuracy.py
=============================
Resolves R1-2 (Path A): Shot-Dependent Statistical Accuracy Model.

Introduces a statistical-accuracy (precision) constraint that is genuinely
shot-dependent, separate from the existing hardware-fidelity constraint.

For estimator-type circuits (VQE, QAOA-wide, QAOA-deep):
  sigma_est(C, b, s) = sigma_pop / sqrt(s)
  where sigma_pop = 1 (conservative default for normalized Pauli observables)
  Feasibility: sigma_est <= delta  <=>  s >= (sigma_pop / delta)^2

For deterministic-outcome circuits (QFT, Grover, GHZ, BV, DJ, RepCode):
  P_success(s) = 1 - (1 - p_hw)^s
  where p_hw = hardware fidelity (= Eq. 4's est_fidelity for these circuits)
  Feasibility: P_success(s) >= tau_stat

Under this joint constraint, EQOS must genuinely trade off shots vs. energy.
"""
import os, sys, json
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results")

from energy_model import EnergyModel, BACKEND_PROFILES, CircuitProfile
from scheduler import SHOT_OPTIONS
import benchmarks

# ─── Parameters ───────────────────────────────────────────────────────────────
SHOT_OPTIONS_EXTENDED = [100, 1000, 10000, 100000]  # log-spaced extended set
DELTA_VALUES = [0.10, 0.05, 0.01]                   # precision targets (estimator circuits)
TAU_STAT_VALUES = [0.90, 0.99, 0.999]               # success-prob targets (deterministic circuits)
FIDELITY_THRESHOLDS = [0.5, 0.7, 0.85]
SIGMA_POP = 1.0  # conservative default

# Circuit names from benchmarks have suffixes, e.g. "VQE-ansatz-4q-r2"
# Use prefix matching for classification
ESTIMATOR_PREFIXES = ("VQE", "QAOA")      # expectation-value semantics
DETERMINISTIC_PREFIXES = (
    "QFT", "Grover", "BernsteinVazirani", "DeutschJozsa",
    "GHZ", "RepetitionCode",
)

def _circuit_type(circuit_name: str) -> str:
    """Classify a circuit name (with suffix) as 'estimator' or 'deterministic'."""
    if circuit_name.startswith(ESTIMATOR_PREFIXES):
        return "estimator"
    return "deterministic"

SCENARIOS = {
    "hardware_only": ["SC-A-fast", "SC-B-lowpower", "TI-C-precise"],
    "hardware_plus_sim": ["SC-A-fast", "SC-B-lowpower", "TI-C-precise", "SIM-fallback"],
}


# ─── Precision functions ──────────────────────────────────────────────────────

def sigma_est(shots: int, sigma_pop: float = SIGMA_POP) -> float:
    """Standard error of a Pauli-expectation estimator from s shots."""
    return sigma_pop / np.sqrt(shots)


def p_success_binomial(p_hw: float, shots: int) -> float:
    """Probability of observing correct outcome at least once in s shots."""
    return 1.0 - (1.0 - p_hw) ** shots if p_hw > 0 else 0.0


def is_precision_feasible(circuit_name: str, p_hw: float, shots: int,
                           delta: float, tau_stat: float) -> bool:
    """Combined precision feasibility for a (circuit_name, hardware-fidelity, shots) triple."""
    if _circuit_type(circuit_name) == "estimator":
        return sigma_est(shots) <= delta
    else:
        return p_success_binomial(p_hw, shots) >= tau_stat


def required_shots_estimator(delta: float, sigma_pop: float = SIGMA_POP) -> int:
    """Minimum shots to achieve sigma_est <= delta for estimator circuits."""
    return int(np.ceil((sigma_pop / delta) ** 2))


def required_shots_deterministic(p_hw: float, tau_stat: float) -> int:
    """Minimum shots to achieve P_success >= tau_stat for deterministic circuits."""
    if p_hw <= 0:
        return int(1e9)
    if p_hw >= tau_stat:
        return 1
    # 1 - (1-p_hw)^s >= tau_stat  <=>  s >= log(1-tau_stat) / log(1-p_hw)
    return int(np.ceil(np.log(1 - tau_stat) / np.log(1 - p_hw)))


# ─── EQOS with joint (fidelity + precision) constraint ───────────────────────

def eqos_joint_schedule(model: EnergyModel, circ: CircuitProfile,
                         backend_names, tau_hw: float,
                         delta: float, tau_stat: float):
    """EQOS with combined hardware-fidelity AND precision constraint."""
    best_energy = float("inf")
    best = None
    for b in backend_names:
        for s in SHOT_OPTIONS_EXTENDED:
            est = model.estimate(circ, b, s)
            if est.est_fidelity < tau_hw:
                continue
            if not is_precision_feasible(circ.name, est.est_fidelity, s, delta, tau_stat):
                continue
            if est.energy_j < best_energy:
                best_energy = est.energy_j
                best = dict(
                    backend=b, shots=s, energy_j=est.energy_j,
                    est_fidelity=est.est_fidelity, cost_usd=est.cost_usd,
                    wall_time_s=est.wall_time_s,
                    precision_metric=(sigma_est(s) if _circuit_type(circ.name) == "estimator"
                                      else p_success_binomial(est.est_fidelity, s)),
                )
    return best


# ─── Main experiment ──────────────────────────────────────────────────────────

def run():
    model = EnergyModel()
    base_profiles = {name: fn()[0] for name, fn in benchmarks.ALL_BENCHMARKS.items()}

    results = []
    min_shots_audit = []  # track shot selection under original vs new constraint

    print("\n[Shot Accuracy] Running joint-constraint EQOS...")
    for scen_name, backend_names in SCENARIOS.items():
        print(f"\n  Scenario: {scen_name}")
        for bname, circ in base_profiles.items():
            for tau_hw in FIDELITY_THRESHOLDS:
                for delta in DELTA_VALUES:
                    for tau_stat in TAU_STAT_VALUES:
                        choice = eqos_joint_schedule(
                            model, circ, backend_names, tau_hw, delta, tau_stat
                        )
                        circuit_type = _circuit_type(circ.name)
                        feasible = choice is not None

                        if feasible:
                            # Check: is the chosen shot count > min available?
                            chose_min = (choice["shots"] == SHOT_OPTIONS_EXTENDED[0])
                        else:
                            chose_min = None

                        results.append(dict(
                            scenario=scen_name, circuit=bname, circuit_type=circuit_type,
                            tau_hw=tau_hw, delta=delta, tau_stat=tau_stat,
                            feasible=feasible,
                            chosen_backend=choice["backend"] if feasible else None,
                            chosen_shots=choice["shots"] if feasible else None,
                            energy_j=choice["energy_j"] if feasible else None,
                            precision_metric=choice["precision_metric"] if feasible else None,
                            chose_min_shots=chose_min,
                        ))

    df = pd.DataFrame(results)
    out = os.path.join(RESULTS_DIR, "shot_accuracy_joint_eqos.csv")
    df.to_csv(out, index=False)
    print(f"\n[Shot Accuracy] Saved: {out}")

    # Summary: fraction choosing min shots under new vs old constraint
    feas = df[df.feasible == True]
    pct_min_new = 100 * feas["chose_min_shots"].mean()
    print(f"\n  Under NEW joint constraint: {pct_min_new:.2f}% of decisions chose s=min")

    for ctype in ["estimator", "deterministic"]:
        sub = feas[feas.circuit_type == ctype]
        pct = 100 * sub["chose_min_shots"].mean()
        print(f"    {ctype} circuits: {pct:.2f}% chose s=min")

    # Required-shots analysis: show how precision target drives shot selection
    print("\n  Required shots by precision target:")
    for delta in DELTA_VALUES:
        s_min = required_shots_estimator(delta)
        print(f"    Estimator circuits, delta={delta}: min_shots_needed={s_min}")
    for tau_stat in TAU_STAT_VALUES:
        for backend_name in ["SC-A-fast", "SC-B-lowpower", "TI-C-precise"]:
            # Example: 5-qubit QFT fidelity on that backend
            circ_ex, _ = benchmarks.qft_circuit(5)
            est_ex = model.estimate(circ_ex, backend_name, SHOT_OPTIONS_EXTENDED[0])
            p_hw = est_ex.est_fidelity
            s_min = required_shots_deterministic(p_hw, tau_stat)
            print(f"    Det. circuit (QFT-5q on {backend_name}, p_hw={p_hw:.4f}), tau_stat={tau_stat}: min_shots_needed={s_min}")

    # Per-circuit shot-selection heatmap data
    heatmap_rows = []
    for (circ_name, delta_val, tau_stat_val), grp in feas.groupby(["circuit", "delta", "tau_stat"]):
        modes = grp["chosen_shots"].mode()
        modal_shots = int(modes.values[0]) if len(modes) > 0 else None
        circ_type = grp["circuit_type"].iloc[0]
        heatmap_rows.append(dict(
            circuit=circ_name,
            circuit_type=circ_type,
            delta=delta_val,
            tau_stat=tau_stat_val,
            modal_shots=modal_shots,
        ))

    pd.DataFrame(heatmap_rows).to_csv(
        os.path.join(RESULTS_DIR, "shot_accuracy_heatmap.csv"), index=False
    )

    # Energy comparison: original min-shots vs joint-constraint
    print("\n  Energy ratio (joint-constraint energy / min-shots-only energy) per circuit:")
    model_orig = EnergyModel()
    for bname, circ in base_profiles.items():
        for backend_name in SCENARIOS["hardware_only"]:
            shots_orig = SHOT_OPTIONS_EXTENDED[0]
            est_orig = model_orig.estimate(circ, backend_name, shots_orig)
            # Joint-constraint choice for a moderate target
            choice_joint = eqos_joint_schedule(
                model, circ, SCENARIOS["hardware_only"], 0.7, 0.05, 0.99
            )
            if choice_joint and est_orig.energy_j > 0:
                ratio = choice_joint["energy_j"] / est_orig.energy_j
                print(f"    {bname} on {backend_name}: orig_energy={est_orig.energy_j:.3f} J  "
                      f"joint_energy={choice_joint['energy_j']:.3f} J  ratio={ratio:.3f}")
            break  # just one backend for brevity

    return df


if __name__ == "__main__":
    run()
