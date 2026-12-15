#!/usr/bin/env bash
# reproduce_all.sh - fast reproduction path for the EQOS results (about one minute).
#
# 1. Frozen pipeline (3,300 instances, 11 policies): writes to results/frozen_pipeline_rerun/ (git-ignored)
# 2. Summary tables (decision latency, savings against baselines, noise sweep) and the energy-model validation from the stored result files
# 3. Test suite (validation checks, stored-result checks)
# 4. Figure scripts (write to figures/regenerated/, git-ignored)
#
# The slow or Qiskit/Aer-dependent experiments in experiments/ are NOT run here; see REPRODUCE.md.
set -euo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"

echo "[1/4] Frozen pipeline"
"$PY" src/run_all_experiments.py

echo "[2/4] Summary tables and energy-model validation"
"$PY" src/build_summary_tables.py

echo "[3/4] Tests"
"$PY" -m pytest -q tests

echo "[4/4] Figures"
for f in model_validation noise_sweep closed_form_flip_probability green_boundary_and_scalability backend_choice_heatmap; do
  (cd figure_scripts && "$PY" "$f.py")
done

echo "Done. Regenerated files: results/frozen_pipeline_rerun/, results/tables/, figures/regenerated/"
