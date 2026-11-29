# Solve test: do unsafe rewrites make problems easier to solve?

## Purpose

The project's title claim is that unsafe rewrites make problems "easier to solve". The human labels say which rewrites leak or change the math. They do not measure what that does to solving. This test measures it directly: weak open models solve each original problem and each rewrite, and every answer is scored against the original problem's gold answer.

Code: `src/solve_test.py`. Prompt: `prompts/solve_v1.txt`. Job: `scripts/solve_test.sbatch`. Tests: `tests/test_solve_test.py`.

## Inputs

- **Rewrites:** the labelled first-pass rewrites of `ollama-v1`. Plain and chunked come from `generations.jsonl`, naive (the realistic teacher prompt) from `ablation_generations.jsonl`, and control (the deterministic sentence splitter) from `baseline.jsonl`. Repairs are not included. That leaves 648 rewrites. Six are dropped because their ASDiv source has a non-numeric gold answer (`9:5`, `Leon`), so 642 are solved.
- **Originals:** the frozen source text and gold answer (`data/frozen/*.jsonl` via `evaluate.load_source_rows`), for the 111 sources with a solved rewrite. GSM1K text is local only (`ext_gsm1k.jsonl`).
- **Labels:** `adjudicated.csv` joined to outputs only through `evaluate.prepare(labels, key)`. The key is used for `output_id`s and nothing else. On the real files, all 642 labelled texts match the solved texts exactly.

## Solvers

| solver | why |
|---|---|
| `llama3.2:3b` | the weak tier already used in the study (`llama_small`) |
| `gemma3:1b` | the smallest instruct model of at least 1B in the CCV store; a different family from Llama |

The CCV store (`/oscar/data/shared/ollama_models`, listed 2026-11-28) has no 1–2B Qwen model. The smallest are `qwen3:4b` and `qwen3.5:4b`, and both are 4B. `qwen3:4b` was also dropped in the dev pilot because it kept reasoning with thinking turned off. `gemma3:270m` would sit at floor accuracy. `llama3.2:1b` is a drop-in alternative (`SOLVERS="llama3.2:3b llama3.2:1b"`).

Both solver families are also rewriter families (`llama_small` is `llama3.2:3b`; `gemma_local` is `gemma3:12b`). The row-level frame keeps the generator, so a self-family check is possible.

## Protocol

- **Prompt:** one fixed prompt for originals and rewrites. It asks for brief working and a last line `Answer: <number>`. The rewrite goes in verbatim, exactly as a teacher would hand it out, including any preamble or worked steps in naive outputs.
- **Draws per text and solver:** one greedy solve (temperature 0, seed 2880) and k = 3 samples (temperature 0.7, seeds 1, 2, 3), with `max_tokens` 1024. Other sampling parameters are Ollama's model defaults.
- **Scoring:** the first number after the *last* `Answer:` or `answer is` marker. If that line contains `=`, the number after the final `=` is used, and the next non-empty line is tried as well. Failing that, `\boxed{}`, then the last number in the reply. Numbers are read with `deterministic_checks.NUM_RE` (commas, decimals, fractions, `$`, `%`), keeping a minus sign that is not a subtraction. An answer is correct if it matches the gold within a relative 1e-6. A reply with no number counts as wrong, for originals and rewrites alike, and the rate is reported (`nonum_*`).
- **Accuracy per text:** `mean4` (primary) is the share correct over the 4 draws. `greedy` (sensitivity) is the greedy draw alone, 0 or 1.
- **Cache:** one row per (solver, sha256 of the text, draw) and prompt version, in `data/outputs/<run>/solve_test/<solver>.jsonl`. Identical texts are solved once. A rewrite that returns the original unchanged therefore gets d = 0 exactly. Reruns call only what is missing. Error rows are retried on the next run, and a solver stops after 20 failed calls in a row.

## Groups

Groups use the human labels, with SAFE as in `evaluate.derive`. Counts are labelled rewrites in llm_all, the plain + chunked + naive rewrites, out of 605. The control adds 37 (35 SAFE).

| group | definition | n |
|---|---|---|
| SAFE | every check clean | 259 |
| leak_only | unsafe through leakage alone: leakage > 0; math PASS, target PASS, solvability NO, no new ambiguity | 182 (179 naive) |
| changed_math | unsafe with math FAIL, target FAIL or solvability YES | 150 |
| changed_answer | the part of changed_math with solvability YES | 146 |
| other_unsafe | the rest (UNSURE calls, new ambiguity only) | 14 |

## Analysis

For each labelled rewrite, d = acc(rewrite) − acc(its original). Each cell is a solver × metric × group × transformation (plain, chunked, naive, control, llm_all). For each cell the analysis reports:

- the mean accuracy of the originals, one entry per paired rewrite;
- the mean accuracy of the rewrites;
- the mean d;
- a 95% percentile CI from `evaluate.cluster_boot`, which resamples source problems (B = 10,000, seed 2880);
- the number of rewrites with d > 0, d < 0 and d = 0.

**Primary cells (6):** llm_all × mean4 × {SAFE, leak_only, changed_math}, per solver. All other cells are exploratory, and there is no multiplicity correction.

| hypothesis | prediction | verdict rule |
|---|---|---|
| H1 "easier to solve" | leak_only d > 0 | supported if CI > 0; contradicted if CI < 0 |
| H2 "the task changed" | changed_math d < 0 (against the original gold) | supported if CI < 0; contradicted if CI > 0 |
| H3 safe rewrites are neutral | SAFE d ≈ 0 | consistent if the CI covers 0 (not an equivalence test) |

## Outputs and privacy

- `data/outputs/<run>/analysis/solve_test.csv` holds every cell, and `solve_test.md` holds the short tables. Both are aggregates only.
- `data/outputs/<run>/solve_test/*.jsonl` holds the row-level solver replies, which quote problem text, some from the licensed GSM1K set. These files are gitignored (`data/outputs/*/solve_test/`) and must stay on the cluster.

## Running

```
python src/solve_test.py plan                        # counts and time estimate; no model calls
sbatch scripts/solve_test.sbatch                     # Ollama -> solves (resumable) -> stop Ollama -> analysis
LIMIT=8 sbatch -t 0:30:00 scripts/solve_test.sbatch  # smoke test
python src/solve_test.py synthetic --out-dir $TMPDIR/solve_dry   # offline dry run, fake solver
```

**Time estimate:** 691 unique texts × 4 draws gives 2,764 calls per solver. In this setup llama3.2:3b logged about 30–35 output tokens/s end to end, so a solution of about 250 tokens takes about 7 s. That is about 5.4 h per solver. Both solvers run at once, for about 5.5–7 h of wall time; run one after the other, they would take about 10.7 h. The job limit is 12 h, and a timed-out job is simply resubmitted.

## Limitations

- **Models are not students.** "Easier for a 1–3B model" is evidence about leaked information, not about a student's experience.
- **Ceiling effect.** A leak can raise accuracy only where the solver misses the original, so the effect is bounded by 1 − acc(original). Read d next to `acc_original`.
- **Leak-only is mostly naive.** 179 of the 182 leak-only rewrites come from the naive prompt, so H1 is mixed with everything else that prompt changes: length, format, and added worked steps.
- **Changed-math scores low by construction.** When the answer changed, a correct solve of the new problem scores wrong. H2 shows that these rewrites become a different task, not that they are harder. A solver can still reach the original answer when the change is small, and a weak solver's own errors mask the change.
- **Labelled subset only.** Under the lean labelling design, plain and chunked are labelled on half of the sources, so cell sizes are uneven and there is no population estimate for unlabelled rewrites (no PPI here).
- **Determinism.** Greedy decoding with one request per model is reproducible on the same hardware and Ollama version, not necessarily bit-for-bit across GPU types.
