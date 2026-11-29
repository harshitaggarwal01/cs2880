#!/bin/bash
# 'If…' prompt-fix experiment (docs/methods/iffix.md), one GPU, $0: chunked_v2 rewrites of the 124 study problems by
# the same three free rewriters (config.ollama-iffix.yaml, run ollama-v1-iffix), then the full free checker (rules +
# Qwen3 32B critic + program check), then the label-free v1-vs-v2 comparison (analysis/iffix.csv).
# Resumable: resubmit after a timeout (generation and verify skip rows already done).
#   sbatch scripts/iffix.sbatch
#SBATCH -J safeadapt-iffix
#SBATCH -p gpu
#SBATCH --qos=pri-gpu
#SBATCH --gres=gpu:1
#SBATCH --constraint=l40s|a40|a6000
#SBATCH -c 8
#SBATCH --mem=64G
#SBATCH -t 06:00:00
#SBATCH -o logs/iffix-%j.out
set -euo pipefail
CFG=config.ollama-iffix.yaml
[ -f .venv/bin/activate ] && . .venv/bin/activate
source scripts/oscar_ollama_env.sh            # our own Ollama server; checks every model the config names
echo "== iffix: node=$(hostname) start=$(date -Is)"
python src/collect_outputs.py --config "$CFG"
python src/verify.py data/outputs/ollama-v1-iffix/generations.jsonl --config "$CFG"
python scripts/iffix.py compare
echo "== done: end=$(date -Is)"
