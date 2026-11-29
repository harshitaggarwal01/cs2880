#!/bin/bash
# OPTIONAL judge-prompt ablation for the FREE primary critic, Qwen3 32B on Ollama ($0): prompts critic_v2_solve and
# critic_v2_fewshot on the 310 labelled careful-prompt rewrites, then the analysis. Asks whether prompting fixes the
# free judge too. One GPU, modelled on scripts/oscar_ollama.sbatch; independent of the paid job. Resumable: resubmit
# after a timeout. Time: v1 took 6 s per verdict; v2s writes ~10x more output (~2.5-3 h), v2f is ~1 h.
#   sbatch scripts/judges_v2_free.sbatch
#   CRITICS=qwen_big_c_v2f sbatch -t 3:00:00 scripts/judges_v2_free.sbatch
#SBATCH -J safeadapt-judges-v2-free
#SBATCH -p gpu
#SBATCH --qos=pri-gpu
#SBATCH --gres=gpu:1
#SBATCH --constraint=l40s|a40|a6000
#SBATCH -c 8
#SBATCH --mem=64G
#SBATCH -t 08:00:00
#SBATCH -o logs/judges-v2-free-%x-%j.out
set -euo pipefail
CRITICS=${CRITICS:-qwen_big_c_v2s,qwen_big_c_v2f}
WORKERS=${WORKERS:-6}                       # requests in flight; Ollama serves them in parallel on one 48 GB GPU
# per-slot context: slots x context must fit next to Qwen3 32B on a 48 GB GPU. 16k x 8 slots spilled layers to the
# CPU (20 verdicts/hour, 2026-11-29); 8k x 6 ran both prompts on 310 items in 55 min (job 9751371).
export OLLAMA_CONTEXT_LENGTH=${OLLAMA_CONTEXT_LENGTH:-8192}
export OLLAMA_NUM_PARALLEL=$WORKERS
[ -f .venv/bin/activate ] && . .venv/bin/activate
# oscar_ollama_env.sh starts OUR server on 127.0.0.1:11434 (fails closed if another one answers) and checks every
# model its CFG names. config.ollama-paid-v2.yaml also names OpenRouter models, so the check uses the frozen free-tier
# config, which holds qwen3:32b (critic and extractor). Nothing is pulled.
CFG=config.ollama.yaml
source scripts/oscar_ollama_env.sh
echo "== judge-prompt ablation (free), CRITICS=$CRITICS node=$(hostname) start=$(date -Is)"
SUB=${SUB:-judges_v2}                       # judges_v2_heldout = the pre-registered held-out test
if [ "$SUB" = judges_v2 ]; then
  [ -s data/outputs/ollama-v1/judges_v2/careful_ids.txt ] || python scripts/judges_v2.py select
else
  [ -s "data/outputs/ollama-v1/$SUB/careful_ids.txt" ] || { echo "FATAL: run scripts/heldout.py select first"; exit 4; }
fi
python scripts/judges_v2.py run --sub "$SUB" --critics "$CRITICS" --allow-extract --workers "$WORKERS"
[ "$SUB" = judges_v2 ] && python scripts/judges_v2.py analyse
echo "done: end=$(date -Is)"
