#!/bin/bash
# Solve test (docs/methods/solve_test.md): two weak Ollama solvers answer every original problem and every labelled
# first-pass rewrite of the run, then a CPU step writes aggregates to data/outputs/$RUN/analysis/solve_test.{csv,md}.
# Submit from the repo root (show this script to the user first):
#   sbatch scripts/solve_test.sbatch
#   LIMIT=8 sbatch -t 0:30:00 scripts/solve_test.sbatch     # smoke test: 8 new calls per solver, then the analysis
#   SEQUENTIAL=1 sbatch scripts/solve_test.sbatch           # one solver at a time instead of both concurrently
# Resumable: solves are cached by (solver, text sha256, draw) in data/outputs/$RUN/solve_test/ (gitignored: solver
# output quotes problem text, some GSM1K). After a timeout resubmit the same command; only missing solves run.
# Time estimate: 691 unique texts (642 labelled first-pass rewrites + 111 originals, identical texts once) x 4 draws
# = 2,764 calls per solver, 5,528 in all. llama3.2:3b logged ~30-35 output tok/s end to end on this setup
# (ollama-v1 generations); a ~220-250-token solution is ~7 s/call -> ~5.4 h per solver. The two solvers run
# concurrently (one thread each; Ollama serves two loaded models in parallel) -> ~5.5-7 h wall; sequential worst
# case ~10.7 h. Plus ~5 min server start/model load and ~7 min analysis (B = 10,000, ~100 cells x ~4 s). Limit 12 h.
#SBATCH -J solve-test
#SBATCH -p gpu
#SBATCH --qos=pri-gpu
#SBATCH --gres=gpu:1
#SBATCH --constraint=l40s|a40|a6000
#SBATCH -c 4
#SBATCH --mem=16G
#SBATCH -t 12:00:00
#SBATCH -o logs/solve-test-%j.out
set -euo pipefail
RUN=${RUN:-ollama-v1}
SOLVERS=${SOLVERS:-"llama3.2:3b gemma3:1b"}
LIMIT=${LIMIT:-}
SEQUENTIAL=${SEQUENTIAL:-}
WORKERS=${WORKERS:-8}                        # requests in flight per solver (Ollama serves them in parallel)
export OLLAMA_NUM_PARALLEL=$WORKERS
[ -f .venv/bin/activate ] && . .venv/bin/activate
mkdir -p logs
# A private port per job: 11434 (the frozen pipeline's) may be held by another job on a shared node.
export OLLAMA_PORT=${OLLAMA_PORT:-$((20000 + ${SLURM_JOB_ID:-0} % 20000))}
echo "solve test RUN=$RUN SOLVERS=$SOLVERS LIMIT=${LIMIT:-none} port=$OLLAMA_PORT node=$(hostname) start=$(date -Is)"

# 1. what will be solved (counts only; reads the key for output_ids)
python src/solve_test.py plan --run "$RUN" --models $SOLVERS

# 2. start our own Ollama on the CCV store (sets OLLAMA_PID and an EXIT trap that kills it); never pulls
source scripts/oscar_ollama_env.sh
for m in $SOLVERS; do
  ollama show "$m" >/dev/null 2>&1 || { echo "FATAL: solver model $m not in $OLLAMA_MODELS"; exit 4; }
done
echo "solver models present: $SOLVERS"

# 3. solves (resumable; a solver stops itself after 20 failed calls in a row)
python src/solve_test.py solve --run "$RUN" --models $SOLVERS --base-url "http://127.0.0.1:$OLLAMA_PORT/v1" \
  --workers "$WORKERS" --native-threads "${NUM_THREAD:-${SLURM_CPUS_PER_TASK:-2}}" \
  ${LIMIT:+--limit "$LIMIT"} ${SEQUENTIAL:+--sequential}
echo "solves finished $(date -Is)"

# 4. stop Ollama before the CPU step (frees the GPU; the EXIT trap is then not needed)
kill "$OLLAMA_PID" 2>/dev/null || true
wait "$OLLAMA_PID" 2>/dev/null || true
trap - EXIT
echo "ollama stopped $(date -Is)"

# 5. CPU analysis: labels joined via evaluate.prepare(labels, key); aggregates only
[ "${ANALYSE:-1}" = "1" ] && python src/solve_test.py analyse --run "$RUN" --models $SOLVERS
echo "done: end=$(date -Is)"
