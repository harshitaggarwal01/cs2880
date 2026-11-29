#!/bin/bash
# Judge-prompt ablation, PAID judges (docs/methods/judges_v2.md): prompts critic_v2_solve and critic_v2_fewshot for
# Claude Haiku/Sonnet 5.5, GPT-6 Luna and GPT-6.1 Sol on the 310 labelled careful-prompt rewrites, cheapest first,
# under a hard cap of $12 for all v2 judges together (budget_usd in config.ollama-paid-v2.yaml), then the analysis
# (data/outputs/ollama-v1/analysis/judges_v2.csv). CPU only: API calls, no models on this node. Resumable: resubmit
# the same command after a timeout or a stop; rows already judged are never paid for twice.
#   python scripts/judges_v2.py project                             # on the login node first: projection, no calls
#   sbatch scripts/judges_v2.sbatch                                 # every paid v2 judge
#   CRITICS=luna6c_v2s,haiku55c_v2s sbatch scripts/judges_v2.sbatch  # a subset
#   CAP=8 sbatch scripts/judges_v2.sbatch                           # a lower cap (never raise it without the owner)
#   SUB=judges_v2_heldout CRITICS=... CAP=6 ANALYSE=0 sbatch scripts/judges_v2.sbatch  # pre-registered held-out test
#     (ids from scripts/heldout.py select; analysed by scripts/heldout.py after labelling)
# Key: ~/.config/safeadapt/openrouter.env (chmod 600, outside the repo) holding `export OPENROUTER_API_KEY=...`.
#SBATCH -J safeadapt-judges-v2
#SBATCH -p batch
#SBATCH -c 2
#SBATCH --mem=4G
#SBATCH -t 12:00:00
#SBATCH -o logs/judges-v2-%x-%j.out
set -euo pipefail
[ -f .venv/bin/activate ] && . .venv/bin/activate
KEYFILE="$HOME/.config/safeadapt/openrouter.env"
[ "$(stat -c %a "$KEYFILE" 2>/dev/null)" = "600" ] || { echo "FATAL: $KEYFILE missing or not chmod 600"; exit 2; }
set +x; . "$KEYFILE"
echo "== judge-prompt ablation (paid), $(date -Iseconds)"
# several of these jobs may run at once (one per judge): never rewrite the shared id list concurrently
SUB=${SUB:-judges_v2}
if [ "$SUB" = judges_v2 ]; then
  [ -s data/outputs/ollama-v1/judges_v2/careful_ids.txt ] || python scripts/judges_v2.py select
else
  [ -s "data/outputs/ollama-v1/$SUB/careful_ids.txt" ] || { echo "FATAL: run scripts/heldout.py select first"; exit 4; }
fi
python scripts/judges_v2.py project --sub "$SUB" ${CRITICS:+--critics "$CRITICS"} ${CAP:+--cap "$CAP"}
rc=0
python scripts/judges_v2.py run --sub "$SUB" ${CRITICS:+--critics "$CRITICS"} ${CAP:+--cap "$CAP"} ${CHUNK:+--chunk "$CHUNK"} || rc=$?
[ "${ANALYSE:-1}" = "1" ] && [ "$SUB" = judges_v2 ] && python scripts/judges_v2.py analyse
echo "== done (run exit $rc) $(date -Iseconds)"
exit $rc
