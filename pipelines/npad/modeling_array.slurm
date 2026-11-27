#!/bin/bash
# Modeling on NPAD: each job-array task runs a block of shots.
#
#   1) estimate the number of shots:
#        python modeling/run_modeling.py <config.yaml> --dry-run
#   2) N_TASKS = ceil(n_shots / SHOTS_PER_TASK); submit:
#        sbatch --array=0-$((N_TASKS-1)) pipelines/npad/modeling_array.slurm <config.yaml>
#   3) existing shots are skipped — just resubmit the tasks that failed.
#
# Adjust partition, time limit and modules according to the NPAD documentation.

#SBATCH --job-name=sp-model
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=32
#SBATCH --time=0-04:00
#SBATCH --output=logs/model_%A_%a.out
##SBATCH --partition=<partition>

set -euo pipefail
CONFIG=${1:?usage: sbatch --array=0-N modeling_array.slurm <config.yaml>}
SHOTS_PER_TASK=${SHOTS_PER_TASK:-10}

cd "$SLURM_SUBMIT_DIR"
mkdir -p logs

# module load python/3.11 gcc/13      # <- adjust to the NPAD modules
source .venv/bin/activate

export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK
export DEVITO_LANGUAGE=openmp
export DEVITO_LOGGING=WARNING

python modeling/run_modeling.py "$CONFIG" \
    --task-id "$SLURM_ARRAY_TASK_ID" --shots-per-task "$SHOTS_PER_TASK"
