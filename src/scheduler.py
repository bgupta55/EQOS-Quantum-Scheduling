"""
scheduler.py (REVISED per AUDIT.md Sec.1)
==========================================
Two families of comparison are now kept explicitly separate, because they
answer different questions and only one of them supports a meaningful
hypothesis test:

  (A) DETERMINISTIC-DOMINANCE baselines (Fidelity-Greedy, Cost-Greedy,
      Time-Greedy, Weighted-MultiObj, Round-Robin): each optimizes an
      objective OTHER than energy. Because EQOS directly minimizes energy
      over the same feasible set, EQOS's energy is mathematically
      guaranteed to be <= each of these on every instance (proved in
      Proposition 1 / validated in tests/test_validate.py check #5).
      Comparisons against these are reported as EXACT, DETERMINISTIC
      magnitudes -- no p-value is computed for them anymore, because a
      significance test against a foregone conclusion is not meaningful
      (see AUDIT.md Sec.1). These remain useful for reporting *how much*
      EQOS saves, just not framed as a hypothesis-tested "finding."

  (B) PREDICTIVE-EQOS (genuinely stochastic): a scheduler with the SAME
      objective as EQOS (minimize energy subject to fidelity) but which
      must decide using a NOISY pre-execution energy prediction
      (representing realistic deployment, where a scheduler cannot know
      true execution energy perfectly in advance). True realized energy is
      then read off the ground-truth model. Because prediction noise is an
      independent draw each time, Predictive-EQOS sometimes makes the same
      choice as true EQOS and sometimes a worse one -- this is NOT decided
      by construction, and a paired significance test between true-EQOS and
      Predictive-EQOS is a legitimate empirical question ("how much energy
      advantage survives realistic prediction error, and how fast does it
      degrade with noise?"). This is the paper's main statistically-tested
      result as of this revision.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import List, Optional
import numpy as np
from energy_model import EnergyModel, CircuitProfile, ExecutionEstimate

SHOT_OPTIONS = [256, 1024, 4096]


@dataclass
class SchedulingResult:
    policy: str
    circuit: str
    chosen_backend: Optional[str]
    chosen_shots: Optional[int]
    energy_j: Optional[float]
    fidelity: Optional[float]
    wall_time_s: Optional[float]
    cost_usd: Optional[float]
    feasible: bool


def _candidates(model: EnergyModel, circ: CircuitProfile, backend_names: List[str]) -> List[ExecutionEstimate]:
    out = []
    for b in backend_names:
        for shots in SHOT_OPTIONS:
            out.append(model.estimate(circ, b, shots))
    return out


def _candidates_noisy(model: EnergyModel, circ: CircuitProfile, backend_names: List[str],
                       noise_frac: float, rng: np.random.Generator) -> List[ExecutionEstimate]:
    out = []
    for b in backend_names:
        for shots in SHOT_OPTIONS:
            out.append(model.estimate(circ, b, shots, predicted_energy_noise_frac=noise_frac, rng=rng))
    return out


def eqos_schedule(model: EnergyModel, circ: CircuitProfile, backend_names: List[str],
                   fidelity_threshold: float) -> SchedulingResult:
    """True EQOS: oracle access to ground-truth energy. Minimizes real energy
    subject to a fidelity floor. This is Definition 4 / Proposition 1 in the paper."""
    cands = _candidates(model, circ, backend_names)
    feasible = [c for c in cands if c.est_fidelity >= fidelity_threshold]
    if not feasible:
        return SchedulingResult("EQOS", circ.name, None, None, None, None, None, None, feasible=False)
    best = min(feasible, key=lambda c: c.energy_j)
    return SchedulingResult("EQOS", circ.name, best.backend, best.shots, best.energy_j,
                             best.est_fidelity, best.wall_time_s, best.cost_usd, feasible=True)


def predictive_eqos_schedule(model: EnergyModel, circ: CircuitProfile, backend_names: List[str],
                              fidelity_threshold: float, noise_frac: float,
                              rng: np.random.Generator) -> SchedulingResult:
    """Predictive-EQOS: same objective as EQOS, but selects using a NOISY energy
    prediction (feasibility filtering still uses the fidelity model, treated as
    separately calibrated/measurable via randomized benchmarking in practice).
    Realized (ground-truth) energy of the CHOSEN candidate is reported -- this is
    what makes the comparison against true EQOS non-trivial and worth testing."""
    cands = _candidates_noisy(model, circ, backend_names, noise_frac, rng)
    feasible = [c for c in cands if c.est_fidelity >= fidelity_threshold]
    if not feasible:
        return SchedulingResult("Predictive-EQOS", circ.name, None, None, None, None, None, None, feasible=False)
    best = min(feasible, key=lambda c: c.predicted_energy_j)  # decides using the NOISY estimate
    return SchedulingResult("Predictive-EQOS", circ.name, best.backend, best.shots,
                             best.energy_j,  # but REPORTS the true realized energy
                             best.est_fidelity, best.wall_time_s, best.cost_usd, feasible=True)


def baseline_fidelity_greedy(model: EnergyModel, circ, backend_names, fidelity_threshold) -> SchedulingResult:
    cands = _candidates(model, circ, backend_names)
    feasible = [c for c in cands if c.est_fidelity >= fidelity_threshold]
    if not feasible:
        return SchedulingResult("Fidelity-Greedy", circ.name, None, None, None, None, None, None, feasible=False)
    best = max(feasible, key=lambda c: c.est_fidelity)
    return SchedulingResult("Fidelity-Greedy", circ.name, best.backend, best.shots, best.energy_j,
                             best.est_fidelity, best.wall_time_s, best.cost_usd, feasible=True)


def baseline_cost_greedy(model: EnergyModel, circ, backend_names, fidelity_threshold) -> SchedulingResult:
    cands = _candidates(model, circ, backend_names)
    feasible = [c for c in cands if c.est_fidelity >= fidelity_threshold]
    if not feasible:
        return SchedulingResult("Cost-Greedy", circ.name, None, None, None, None, None, None, feasible=False)
    best = min(feasible, key=lambda c: c.cost_usd)
    return SchedulingResult("Cost-Greedy", circ.name, best.backend, best.shots, best.energy_j,
                             best.est_fidelity, best.wall_time_s, best.cost_usd, feasible=True)


def baseline_time_greedy(model: EnergyModel, circ, backend_names, fidelity_threshold) -> SchedulingResult:
    cands = _candidates(model, circ, backend_names)
    feasible = [c for c in cands if c.est_fidelity >= fidelity_threshold]
    if not feasible:
        return SchedulingResult("Time-Greedy", circ.name, None, None, None, None, None, None, feasible=False)
    best = min(feasible, key=lambda c: c.wall_time_s)
    return SchedulingResult("Time-Greedy", circ.name, best.backend, best.shots, best.energy_j,
                             best.est_fidelity, best.wall_time_s, best.cost_usd, feasible=True)


def baseline_weighted_multiobjective(model: EnergyModel, circ, backend_names, fidelity_threshold) -> SchedulingResult:
    """Representative of Qonductor/QFOR-style multi-objective schedulers that balance
    fidelity, cost, and time (but NOT energy) via a normalized weighted sum -- a
    stronger strawman than any single-objective greedy baseline, standing in for the
    real allocators surveyed in Table 2 of the paper (none of which include an energy
    term). Weights (0.5 fidelity, 0.25 cost, 0.25 time) are an arbitrary but fixed
    illustrative choice."""
    cands = _candidates(model, circ, backend_names)
    feasible = [c for c in cands if c.est_fidelity >= fidelity_threshold]
    if not feasible:
        return SchedulingResult("Weighted-MultiObj", circ.name, None, None, None, None, None, None, feasible=False)
    costs = [c.cost_usd for c in feasible]
    times = [c.wall_time_s for c in feasible]
    c_lo, c_hi = min(costs), max(costs) or 1
    t_lo, t_hi = min(times), max(times) or 1

    def norm(x, lo, hi):
        return 0.0 if hi == lo else (x - lo) / (hi - lo)

    def score(c):
        return 0.5 * (1 - c.est_fidelity) + 0.25 * norm(c.cost_usd, c_lo, c_hi) + 0.25 * norm(c.wall_time_s, t_lo, t_hi)
    best = min(feasible, key=score)
    return SchedulingResult("Weighted-MultiObj", circ.name, best.backend, best.shots, best.energy_j,
                             best.est_fidelity, best.wall_time_s, best.cost_usd, feasible=True)


def baseline_round_robin(model: EnergyModel, circ, backend_names, fidelity_threshold, counter: int) -> SchedulingResult:
    b = backend_names[counter % len(backend_names)]
    shots = SHOT_OPTIONS[1]
    est = model.estimate(circ, b, shots)
    feasible = est.est_fidelity >= fidelity_threshold
    if not feasible:
        return SchedulingResult("Round-Robin", circ.name, None, None, None, None, None, None, feasible=False)
    return SchedulingResult("Round-Robin", circ.name, est.backend, est.shots, est.energy_j,
                             est.est_fidelity, est.wall_time_s, est.cost_usd, feasible=True)


# Deterministic-dominance baselines: EQOS energy <= these by construction (Prop. 1).
DETERMINISTIC_BASELINES = ["Fidelity-Greedy", "Cost-Greedy", "Time-Greedy", "Weighted-MultiObj", "Round-Robin"]
POLICIES = ["EQOS", "Predictive-EQOS"] + DETERMINISTIC_BASELINES


def run_all_policies(model: EnergyModel, circ: CircuitProfile, backend_names: List[str],
                      fidelity_threshold: float, rr_counter: int = 0,
                      predictive_noise_frac: float = 0.10, rng: np.random.Generator = None) -> List[SchedulingResult]:
    rng = rng or np.random.default_rng(0)
    return [
        eqos_schedule(model, circ, backend_names, fidelity_threshold),
        predictive_eqos_schedule(model, circ, backend_names, fidelity_threshold, predictive_noise_frac, rng),
        baseline_fidelity_greedy(model, circ, backend_names, fidelity_threshold),
        baseline_cost_greedy(model, circ, backend_names, fidelity_threshold),
        baseline_time_greedy(model, circ, backend_names, fidelity_threshold),
        baseline_weighted_multiobjective(model, circ, backend_names, fidelity_threshold),
        baseline_round_robin(model, circ, backend_names, fidelity_threshold, rr_counter),
    ]
