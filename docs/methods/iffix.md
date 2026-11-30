# "If…" prompt-fix experiment

`scripts/iffix.py` · job: `sbatch scripts/iffix.sbatch` (1 GPU, $0) · config: `config.ollama-iffix.yaml` (run `ollama-v1-iffix`) · prompt: `prompts/chunked_v2.txt`

**Status (2026-11-29):** run (job 9771621, 2 h 27 min, $0). Label-free results in `analysis/iffix.csv`, the human spot check in `analysis/iffix_labels.csv`; both in FINAL_REPORT §5.11.

## Why
Most careful-prompt failures move an "If…" condition out of the question (54 of 69 fail only on that rule), and 36 of the 41 chunked failures involve it. The chunked prompt's rule "put the question alone on the last line" invites the move. If one added sentence fixes it, the careful-prompt failure is cheap to prevent.

## Design
- `chunked_v2` = `chunked_v1` plus, in rule 1: keep a condition the question is asked under inside the question line, word for word. The example in the prompt is made up and is not a study problem.
- Same three free rewriters, the same 124 study problems and the same settings as the main run; then the full free checker (rules, Qwen3 32B critic, program check).
- Pairs: each (rewriter, problem) with a valid rewrite in both versions.

## Endpoints (fixed before the job ran)
- **Primary (label-free):** among problems whose question carries an "if", the share of chunked rewrites that drop it from the question (`heldout.if_restated`), v1 vs v2, paired exact McNemar test; source-clustered bootstrap CI for the difference. Baseline from the main run: 87% of the 90 valid v1 pairs drop it.
- **Secondary (label-free):** rules REJECT and REJECT-or-REVIEW, full free checker flags, critic UNSAFE, format-valid rate.
- **Human spot check** (`iffix.py sheet`, then `analyse-labels`): 40 v2 rewrites (30 from "if" problems) whose v1 twin has a final human label, mixed blind with 20 already-labelled v1 rewrites (a re-label consistency check). Outcome: human unsafe rate v2 vs the v1 twins.

## Limitations
- The pattern rule measures the "If…" move only, not other failures; the spot labels cover the rest on a small sample.
- Prompt changes can trade one failure for another (e.g. the condition kept but reworded); the critic, program check and spot labels look for that.
