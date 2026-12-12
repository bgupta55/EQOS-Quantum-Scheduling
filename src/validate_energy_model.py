"""
validate_energy_model.py
=========================
Cross-checks the SC-A-fast energy model against THREE independent, publicly
available sources (not just the single Sycamore anchor), producing the data
behind the paper's model-validation figure and table.

Sources (see references.bib for full citations):
  S1. Arute et al. 2019 (Nature, Supplementary Information Sec. H) -- DIRECT
      PRIMARY SOURCE, fetched in full this session. Reports Sycamore's total
      average power draw as ~26 kW (10 kW dilution-refrigerator compressor +
      10 kW chilled-water cooling + ~3 kW control electronics), and states
      this power "does not change appreciably between idle and running
      states."
  S2. Mansfield et al. 2025, "First Practical Experiences Integrating
      Quantum Computers with HPC Resources" (arXiv:2509.12949, SC'25
      Workshops) -- a 20-qubit superconducting quantum computer's peak power
      consumption, independently reported as ~30 kW.
  S3. Davenport, Jones & Thomason 2023, "A Practical Overview of Quantum
      Computing: Is Exascale Possible?" (arXiv:2306.12346) -- directly
      quotes: "the majority of power (20kW-30kW) goes to keep the system at
      optimal operating temperature... and when applications run they add,
      on average, 1-2 kW to the power budget." Fetched and verified in full
      text this session; this single source supplies both the idle-power
      cross-check (S3) and the only available active-power cross-check.

This script does not re-derive new physics; it simply lays the three
published figures next to the model's constants so a reader can see the
comparison directly.
"""
import json, os
import numpy as np
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
from energy_model import EnergyModel, BACKEND_PROFILES
import benchmarks

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results")
os.makedirs(RESULTS_DIR, exist_ok=True)

IDLE_POWER_SOURCES = [
    {"source": "Arute et al. 2019 (Nature, Sycamore SI Sec. H) -- primary", "low_kw": 26, "high_kw": 26},
    {"source": "Mansfield et al. 2025 (arXiv:2509.12949, 20-qubit HPC case study)", "low_kw": 30, "high_kw": 30},
    {"source": "Davenport, Jones & Thomason 2023 (arXiv:2306.12346)", "low_kw": 20, "high_kw": 30},
]

ACTIVE_POWER_SOURCES = [
    {"source": "Davenport, Jones & Thomason 2023 (arXiv:2306.12346)", "low_kw": 1, "high_kw": 2},
]


def main():
    model = EnergyModel()
    p_a = BACKEND_PROFILES["SC-A-fast"]

    rows = []
    for name, fn in benchmarks.ALL_BENCHMARKS.items():
        prof, _ = fn()
        est = model.estimate(prof, "SC-A-fast", 1024)
        active_time = est.wall_time_s - p_a.queue_wait_s_mean
        active_power_w = est.energy_active_j / active_time if active_time > 0 else 0
        rows.append(dict(benchmark=name, implied_active_power_w=round(active_power_w, 1)))

    mean_active_kw = np.mean([r["implied_active_power_w"] for r in rows]) / 1000

    out = {
        "idle_power_model_kw": p_a.idle_power_w / 1000,
        "idle_power_sources": IDLE_POWER_SOURCES,
        "mean_implied_active_power_kw": round(mean_active_kw, 3),
        "active_power_sources": ACTIVE_POWER_SOURCES,
        "per_benchmark_active_power": rows,
    }
    with open(os.path.join(RESULTS_DIR, "energy_model_validation.json"), "w") as f:
        json.dump(out, f, indent=2)

    print(f"Model idle power (SC-A-fast): {out['idle_power_model_kw']} kW")
    print("Independent published idle-power figures:")
    for s in IDLE_POWER_SOURCES:
        rng = f"{s['low_kw']}" if s["low_kw"] == s["high_kw"] else f"{s['low_kw']}-{s['high_kw']}"
        print(f"  - {s['source']}: {rng} kW")
    print(f"\nModel's mean implied active-power delta (across 11 benchmarks, 1024 shots): {mean_active_kw:.3f} kW")
    print("Independent published active-power figure:")
    for s in ACTIVE_POWER_SOURCES:
        print(f"  - {s['source']}: {s['low_kw']}-{s['high_kw']} kW")


if __name__ == "__main__":
    main()
