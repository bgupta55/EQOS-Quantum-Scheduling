#!/usr/bin/env bash
# ==============================================================================
# reproduce_all.sh — Complete automated reproduction pipeline for EQOS
# ==============================================================================
set -euo pipefail
cd "$(dirname "$0")"

echo "========================================================================"
echo " EQOS: Energy-Aware Quantum Orchestration and Scheduling Reproduction"
echo "========================================================================"

echo ""
echo "[Step 1/5] Running 11-point mathematical and physical validation suite..."
python3 tests/test_validate.py

echo ""
echo "[Step 2/5] Running core experimental evaluation (Layer 1, Layer 2, Layer 3)..."
python3 src/run_experiments.py

echo ""
echo "[Step 3/5] Computing statistical significance tests & summary tables..."
python3 src/stats_analysis.py

echo ""
echo "[Step 4/5] Cross-validating energy model against empirical literature..."
python3 src/validate_energy_model.py

echo ""
echo "[Step 5/5] Generating publication figures (PDF + PNG)..."
python3 src/make_figures.py
python3 src/make_revision_figures.py

echo ""
echo "========================================================================"
echo " [SUCCESS] Full EQOS reproduction completed."
echo " Output files are saved in results/ and figures/."
echo "========================================================================"
