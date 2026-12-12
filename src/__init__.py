"""
EQOS: Energy-Aware Quantum Orchestration and Scheduling for Hybrid Quantum-HPC Workloads
"""

from .energy_model import EnergyModel, BACKEND_PROFILES, BackendProfile, CircuitProfile
from .scheduler import (
    eqos_schedule,
    predictive_eqos_schedule,
    fidelity_first_schedule,
    cost_first_schedule,
    time_first_schedule,
    balanced_schedule,
    round_robin_schedule,
    min_queue_wait_schedule,
    run_all_policies,
    Candidate,
    ScheduleResult,
)
import benchmarks

__all__ = [
    "EnergyModel",
    "BACKEND_PROFILES",
    "BackendProfile",
    "CircuitProfile",
    "eqos_schedule",
    "predictive_eqos_schedule",
    "fidelity_first_schedule",
    "cost_first_schedule",
    "time_first_schedule",
    "balanced_schedule",
    "round_robin_schedule",
    "min_queue_wait_schedule",
    "run_all_policies",
    "Candidate",
    "ScheduleResult",
    "benchmarks",
]
