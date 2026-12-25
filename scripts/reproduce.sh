#!/usr/bin/env bash
# Rebuild every generated file and rerun every study.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH=.
py=${PYTHON:-python3}

"$py" scripts/gen_config.py
"$py" -m pytest

together() {  # run independent jobs side by side; stop if any fails
  local pids=() job
  for job in "$@"; do "$py" scripts/$job & pids+=($!); done  # unquoted: jobs may carry arguments
  for job in "${pids[@]}"; do wait "$job"; done
}

together optimize_arm.py compare_pours.py run_arm_dynamics.py run_bench.py check_cad.py
together run_structure.py export_cad.py "render.py full" "render.py core arm"
together run_montecarlo.py cost_report.py
"$py" scripts/make_figures.py
