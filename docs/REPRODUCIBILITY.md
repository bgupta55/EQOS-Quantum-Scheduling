# Reproduction Guide

This guide describes how to reproduce every table, figure, and statistical test reported in the paper.

---

## Quick One-Command Reproduction

```bash
chmod +x reproduce_all.sh
./reproduce_all.sh
```

---

## Step-by-Step Execution

### 1. Environment Setup
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Validation Suite (Must Pass 11/11 Checks)
```bash
python3 tests/test_validate.py
```

### 3. Generate Experimental Datasets
```bash
python3 src/run_experiments.py
```
This produces:
- `results/layer1_circuit_grounded_*.json` (Deterministic benchmark evaluations)
- `results/layer2_monte_carlo_*.json` (Jittered Monte Carlo evaluations)
- `results/layer3_noise_sweep_*.csv.gz` (Noise sweep datasets)

### 4. Compute Statistical Metrics & Significance Tests
```bash
python3 src/stats_analysis.py
```
This generates:
- `results/table_energy_summary_*.csv`
- `results/table_noise_sweep_*.csv`
- `results/table_feasibility_*.csv`

### 5. Validate Energy Model Ground-Truth
```bash
python3 src/validate_energy_model.py
```
This generates:
- `results/energy_model_validation.json`

### 6. Generate Publication Figures
```bash
python3 src/make_figures.py
python3 src/make_revision_figures.py
```
This outputs all high-resolution figures to `figures/` in both PDF and PNG formats.

---

## Optional: Live Hardware Execution

### IBM Quantum
```bash
export IBM_QUANTUM_TOKEN="<your_api_token>"
python3 src/ibm_quantum_hardware_experiment.py
```

### IonQ
```bash
export IONQ_API_KEY="<your_api_key>"
python3 src/ionq_hardware_experiment.py
```
