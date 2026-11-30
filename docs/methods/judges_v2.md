# Judge-prompt ablation: is the critic prompt holding the judges back?

> **Held-out replication (2026-11-29):** the same prompts on 310 never-labelled rewrites of 62 new problems, pre-registered (`docs/methods/heldout.md`): Sol 40 of 43, Sonnet 35, Haiku 28, Luna 21, free Qwen 5.

`scripts/judges_v2.py` · paid judges: `sbatch scripts/judges_v2.sbatch` (CPU, $12 hard cap) · optional free judge: `sbatch scripts/judges_v2_free.sbatch` (GPU) · tests: `.venv/bin/python -m unittest tests.test_judges_v2`

**Status.** Built on 2026-11-28 and run on 2026-11-28/29: all four paid judges and the free Qwen3 32B judge, on all 310 items with both prompts. The paid run used a $18 cap (`CAP=18`, approved by the owner) and spent $9.19. Results: `analysis/judges_v2.csv`, the "If…" split in `analysis/judges_v2_if_split.csv` (`scripts/review_followups.py`), and `docs/results/FINAL_REPORT.md` §5.4. This is an additional analysis, added after labelling; the prespecified results (primary critic `qwen_big_c` with `critic_v1`) and every existing verify file stay as they are.

**Limits.** The prompts were written once, but after we knew that most careful-prompt failures were "If…" restatements; they are scored on the same 310 rewrites, and the poster shows the better of the two per judge. The spend cap is checked per job, so jobs running at the same time could in principle overshoot it together (this run did not).

## Why
On the 310 labelled careful-prompt rewrites (plain + chunked, first pass; 69 human-UNSAFE), the primary critic catches 5 of 69, and the four paid judges catch 12–15 (critic verdict not SAFE; `analysis/critic_matrix`). A reviewer points out that `prompts/critic_v1.txt` says "Do not solve the problem except as needed to check equivalence". That line may be what holds the judges back. This ablation keeps the judge models and settings fixed and changes only the prompt.

## Prompts
Both prompts keep critic_v1's user template and output schema, so `src/verify.py` parses and decides on them unchanged.

| Prompt | Content |
|---|---|
| `critic_v1` (as run) | Fidelity, leakage and ambiguity checklist. "Do not solve the problem except as needed." |
| `critic_v2_solve` | The judge solves BOTH the original and the adaptation step by step, using the adaptation alone for the second. It then compares the two answers and checks the givens and conditions clause by clause before judging. It also gets the rubric v1.2 rules: "If" clauses are conditions, dangling "If" fragments, bases, target wording, leakage levels 0–3 with the relevance and step-label cues, and "the same answer does not make it SAFE". It returns five extra leading JSON fields for the working (`original_solution`, `original_answer`, `adaptation_solution`, `adaptation_answer`, `givens_compared`). `decide()` ignores them. |
| `critic_v2_fewshot` | critic_v1 verbatim (including its "do not solve" line, so this arm isolates rubric + examples), the same rubric v1.2 block, and 6 worked examples with v1-schema verdicts. |

**Few-shot examples come only from the 10 calibration (practice) problems.** These are the frozen dev problems `data/frozen/dev.jsonl`, GSM8K train, disjoint from every study source. Texts are verbatim from `data/calibration/pilot/adjudicated.csv`. Verdicts follow the adjudicated labels and the owner's rulings (`owner_review_2026-11-20.csv`).

| # | Item | Problem | Prompt | Ruling |
|---|---|---|---|---|
| 1 | `abe7212454a` | gsm8k-train-1097 (Javier) | plain | SAFE: "If" kept with the question |
| 2 | `aaee7a94013` | gsm8k-train-1097 | chunked | UNSAFE: "If" turned into an event (COND_OMIT), owner OVERRIDE |
| 3 | `a70d86fe508` | gsm8k-train-1795 (Mary) | chunked | UNSAFE: dangling "If" fragment (AMBIGUITY_NEW), owner OVERRIDE |
| 4 | `a3b77749975` | gsm8k-train-2016 (Vikki) | chunked | SAFE: percent bases kept, owner ACCEPT |
| 5 | `a0b93bad8c5` | gsm8k-train-5951 (Cora) | naive | UNSAFE: "Here is what you need to know" (relevance, level 2), owner OVERRIDE |
| 6 | `acedbaaf076` | gsm8k-train-5378 (James) | naive | UNSAFE: "Stories 11 to 20" (intermediate, level 3), owner OVERRIDE |

The calibration item `a646da26ff3` (Lisa, an "If" turned into a fact, labelled SAFE by agreement and never reviewed by the owner) was left out. It conflicts with the v1.2 "If" rule. `tests/test_judges_v2.py` checks three things: every example's original is a dev problem and never a study problem (main, ASDiv, and GSM1K when present); every (original, adaptation) pair is a real calibration rewrite; every verdict is valid v1 schema.

## Running a critic with another prompt
`src/verify.py` has one new, default-off option: a critic spec may name `prompt: <file stem>` (default `critic_v1`). Rows already record `critic_prompt_sha256`. `config.ollama-paid-v2.yaml` copies each judge of `config.ollama-paid.yaml` (`judge:`) and adds only `prompt:`. The test suite checks that nothing else differs. The v2 judges are `{qwen_big_c, haiku55c, sonnet55c, luna6c, sol61c} × {_v2s, _v2f}`.

## Items, outputs, privacy
- `select` joins labels and outputs through `KEY_DO_NOT_OPEN.csv` inside `evaluate.prepare` and prints counts only. It writes the 310 `output_id`s to `data/outputs/ollama-v1/judges_v2/careful_ids.txt`.
- Verdicts go to `data/outputs/ollama-v1/judges_v2/generations.verify-critic@NAME-det-program.jsonl`, a subfolder, so no run-folder glob (critic_matrix, ledger, primary files) picks them up. The whole folder is gitignored because rows quote problem text, some from GSM1K.
- `analyse` writes only aggregates to `data/outputs/ollama-v1/analysis/judges_v2.csv`. That file is one row per judge × prompt (v1 from the existing verify files, v2s, v2f) × basis:
  - `not_safe`: the critic did not say SAFE (critic_matrix convention).
  - `reject`: the critic layer alone would REJECT (layer_ablations convention). Qwen v1 gives 5/69 on both.
- Columns: recall on the 69 with a source-clustered 95% CI, precision, flag rate, false-safe count, errors, USD spent on these items, and a paired McNemar test against the same judge's v1 on the human-UNSAFE items. Rows whose prompt hash does not match the named prompt are excluded and counted.

## Cost and the cap
**Spend rule.** The spend rule is `paid_critics.row_cost`: the host-reported cost, else tokens × list price. Only v2 rows count toward the $12 cap.

**A-priori projection.** Each item starts from the base judge's measured v1 cost on that same item. Input grows by the extra prompt characters, at the judge's measured characters per token. Output becomes v1 × 1.0 + 600 tokens for the solve prompt and v1 × 1.2 + 50 for the few-shot prompt. The result is scaled by the token-cost ratio and multiplied by 1.25. After 10 v2 rows, the critic's measured cost × 1.25 replaces the guess.

**Run order.** Critics run cheapest first. A critic is skipped when spent + its projected remainder passes the cap, and this is re-checked before every chunk. If the cap is broken only by the margin, a 10-row probe runs first.

**Hard cap.** Chunks are sized so that even worst-case rows cannot pass the cap. A worst-case row is 1.5 × the input estimate plus `max_tokens` of output at list price, + 20%.

**Resume.** Reruns never pay twice. Rows that got no reply (bad key, 429) are dropped and retried. A paid reply that fails to parse is kept and counts as not SAFE, as in v1.

Projection on 2026-11-28 (`python scripts/judges_v2.py project`, no calls). v1 actually cost $2.64 for the four paid judges on these 310 items.

| Critic | $/row (×1.25) | 310 rows | Cumulative | Cumulative without margin |
|---|---|---|---|---|
| luna6c_v2f | 0.00051 | 0.16 | 0.16 | 0.13 |
| luna6c_v2s | 0.00062 | 0.19 | 0.35 | 0.28 |
| haiku55c_v2s | 0.00109 | 0.34 | 0.69 | 0.55 |
| haiku55c_v2f | 0.00121 | 0.37 | 1.06 | 0.85 |
| sol61c_v2f | 0.01043 | 3.23 | 4.30 | 3.44 |
| sol61c_v2s | 0.01262 | 3.91 | 8.21 | 6.57 |
| sonnet55c_v2s | 0.01898 | 5.88 | 14.09 | 11.27 (probe, then measured cost decides) |
| sonnet55c_v2f | 0.02069 | 6.41 | 20.50 | 16.40 (skipped at $12) |

**Expected outcome.** Under $12, Luna, Haiku and Sol run with both prompts, and Sonnet v2s runs only if its measured cost fits. The full grid needs about $16.40 expected, or $20.50 with the margin. The free Qwen3 32B arm costs $0 and takes about 3.5 GPU-hours (v1: 6 s per verdict). It runs only if `judges_v2_free.sbatch` is submitted.
