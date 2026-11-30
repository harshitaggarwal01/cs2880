# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project uses semantic versioning where applicable.

## [Unreleased]

### Final-results slides (2026-11-29)
- `docs/deck/SafeAdapt-Math_final.pptx`: 15 slides in the Nov 23 deck's style, with speaker notes, built by `scripts/build_final_deck.py`. Every number comes from `build_poster.numbers()`, so the slides, poster and report agree; two new figures (`fig_final_prompt.png`, `fig_final_judges.png`). The Nov 23 video deck stays as the record of the video.

### Held-out test, prompt fix, inspection game, active PPI (2026-11-29, evening)
- **Affiliation:** Harvard COMPSCI 2880 on the poster, fallback poster, report and survey (matches the README).
- **Pre-registered held-out test** (`scripts/heldout.py`, `docs/methods/heldout.md`, `heldout_prereg.json`, `analysis/heldout.csv`; report §5.10). The 310 never-labelled careful-prompt rewrites of 62 problems. The checker, risk-control threshold, baselines and judge prompts were frozen and hashed before labelling; the first author labelled all 310 by hand, blind to model and condition (no second annotator). Results:
  - GPT-6.1 Sol + rubric: 40 of 43 at 15% false alarms;
  - Sonnet 35, Haiku 28, Luna 21, free Qwen 5;
  - original prompts: 2–9;
  - learned checker: 38;
  - conformal risk control: 65% passed, 1.6% both passed and unsafe (≤ 5%).
  - Paid spend $5.32.
- **"If…" prompt fix** (`prompts/chunked_v2.txt`, `scripts/iffix.py`, `config.ollama-iffix.yaml`; report §5.11). One added sentence cuts "if" restatements in chunked rewrites from 87% to 56% (Gemma 98% → 42%, Qwen 76% → 69%). The human spot check gives 55% → 30% unsafe, partly annotator leniency.
- **Inspection game** (`src/inspection_game.py`; report §5.8). Measured checker recall and false alarms set the audit rate that deters the one-line request. Precision matters for incentives, not only recall.
- **Active, stratified PPI** (`src/active_ppi.py`; report §5.9). About 107 labels match the precision of 300 random ones; a planner picks items to label for new tools.
- **Poster:**
  - the held-out result in "How we fix it", the footnote and the take-home;
  - a prompt-fix bullet;
  - "Fixed in advance" mentions the held-out test;
  - paid spend;
  - an updated "What's next".
- **Docs:**
  - README rewritten as the landing page (results, status, links);
  - next-phase plan with literature (`docs/plan/NEXT_PHASE.md`);
  - visitor Q&A 9;
  - stale docs marked with pointers.
- **Fixes:**
  - the free-judge job defaults to an 8k context × 6 slots (16k × 8 spilled to the CPU);
  - `collect_outputs` takes per-transformation prompt versions (default v1, unchanged).

### Pre-print review fixes (2026-11-29)
Three independent reviews (numbers, methods and claims, code and demo) are kept outside the repo. Each finding was re-checked with the project's own pipeline before any change.
- **New analyses** (`scripts/review_followups.py`):
  - `analysis/judges_v2_if_split.csv`: the rubric-prompt gain is almost entirely on failures that break only the "If…" rule (Sol 2 → 54 of 54; the other 15 already caught 13 of 15), and false alarms rise (Sol 12 → 32 of 241 SAFE).
  - `analysis/agreement_by_condition.csv`: SAFE κ 0.33 on careful-prompt shared items vs 0.80 on one-line-request items; math-fidelity κ 0.25.
- **Poster and report wording corrected:**
  - conformal risk control bounds the share both passed and unsafe (observed 2.4%), not the share of passes;
  - the 5% lenient-reading rate is 15 of 310 careful rewrites, not of the failures;
  - "no prompt more than 23%" is now "even the best prompt only 23%";
  - the audit game says "attacker simulation" and adds the upper-bound case, where the robust plan wins (49 vs 56 per 1,000);
  - the judge chart discloses how the rubric prompts were made, and the "How we fix it" box shows false alarms;
  - labels are by the two authors, blind to the model only, with careful-prompt κ shown;
  - the leak effect is noted as mostly from the one-line request;
  - the IEP framing allows authorized modifications;
  - the 21.5 h figure is scoped to its run;
  - "verified" becomes "checked".
- **Report additions:**
  - the solve test's changed-math hypothesis was contradicted for Gemma (+11, CI +2 to +20), and the within-prompt contrast is added;
  - the careful-only error-rate correction puts the strict careful rate at about 22–36%;
  - the label disclosures;
  - harm asymmetry in ethics.
- **Demo:**
  - Offline mode no longer crashes on problems with automatic repairs (duplicate widget keys), and repairs are labelled;
  - the on-screen caveat describes this run;
  - GSM1K problems are hidden from the public demo;
  - the paste default avoids "the three";
  - a stale paste verdict clears once the text is edited;
  - the runbook excludes `extractions.jsonl` from the copy, asks for Python 3.11+, and has its script corrected.
- **Docs:**
  - `docs/poster/VISITOR_QA.md` is new;
  - `judges_v2.md` status is updated;
  - the technical appendix is marked as a 2026-11-20 snapshot.

### Judge-prompt test and "easier to solve" test: results (2026-11-29)
- **Judges need the rubric** (`analysis/judges_v2.csv`). These are catches out of the 69 careful-prompt failures, original prompt → best new prompt:
  - GPT-6.1 Sol 15 → 67;
  - Haiku 13 → 52;
  - Sonnet 12 → 49;
  - Luna 13 → 33;
  - the free Qwen 32B 5 → 5.
  - Paired McNemar p < 0.001 for every paid judge. The new paid runs cost $9.19.
- **Easier to solve** (`analysis/solve_test.{csv,md}`):
  - leak-only rewrites raise Gemma 1B's accuracy from 36% to 60% and Llama 3B's from 78% to 86%;
  - SAFE rewrites leave accuracy unchanged;
  - changed-math rewrites do not lower accuracy against the original gold, contrary to the pre-stated hypothesis. This matches the "If…" sensitivity analysis.
- **Speed-ups** that made both experiments run overnight:
  - parallel requests (`--workers`);
  - per-job Ollama context length (16k per slot overflowed the GPU);
  - Ollama's native API with `num_thread` set to the allocated CPUs (llama.cpp had started one thread per node core).
- **Poster:** the judge chart now shows each judge with and without the rubric; "How we fix it" and the take-home are rewritten; the "easier to solve" result is added; the paid-spend line is updated.
- **Final report:** new sections "Judges need the rubric" and "Easier to solve".

### Review response: corrected claims, sensitivity analyses, revised poster (2026-11-28, night)
- An independent adversarial review found four factual errors in the poster and report. All are fixed:
  - the "40.4% of all 1,044 AI rewrites" figure (its strata include the control) is removed;
  - "every PASS carries a statistical guarantee" is removed;
  - "frozen before any study data existed" now reads: design and checker before generation, rubric v1.2 before labelling;
  - "labelled blind by two annotators" now states that 323 items are double-labelled.
- `src/review_extras.py` (new; 2 tests) writes:
  - `judges_careful.csv`: every judge and checker layer on the 69 careful-prompt failures. Judges catch 5–15; rules 25; full checker 40; learned checker 55.
  - `sensitivity.csv`:
    - 56 of 69 careful-prompt failures hinge on the "If…" rule (22% → 5% under a lenient reading; one-line request 92% → 91%);
    - A-only vs B-only rates;
    - each annotator's sensitivity and specificity against the final labels.
  - `ltt_trained.csv`: with the learned checker's score, CRC at α = 5% auto-passes 47% of careful rewrites, 4.5% of the passes being unsafe; the rule score passes none. LTT certifies none.
  - `example_candidates_LOCAL_ONLY.md` (local only).
- `audit_game_detect08.csv`: audit game with 80% detection. At a 20% budget it leaves 43 unsafe per 1,000, against 57 proportional and 79 uniform.
- **Poster:**
  - leads with both numbers (92% and 22%) and "How we fix it";
  - new study example (`gsm8k-test-0178`);
  - safe-and-useful bars;
  - careful-only checker chart with flag rates;
  - honest decision section.
  - The fallback `SafeAdapt-Math_poster_fallback.pdf` leads with 92% (`--lead realistic`).
- **Final report:** abstract and results rewritten, with sections on sensitivity, judges and decisions, and the nulls stated.

### Final results on human labels; poster; final report (2026-11-28)
- Slurm job 9745927 (`scripts/human_methods.sbatch`) reran every label-dependent method on the final human labels. The aggregate outputs are in `data/outputs/ollama-v1/analysis/`.
- **Headline:** with the realistic teacher prompt, 92% of AI rewrites change the task (277/300). Careful prompts: 22% (69/310; plain 15%, chunked 33%). Non-AI control: 5% (2/38). PPI++ stratum-weighted rate: 40.4% (36.3–44.6%).
- **Checker against human labels:**
  - Realistic prompt: the rules catch 276 of 277.
  - Careful prompts: the primary AI critic catches 5 of 69; the full checker catches 40 of 69 (REJECT or REVIEW).
  - A checker trained on the labels (leave-problem-out) catches 55 of 69 at the rules' review load, where the rules catch 25.
- **Decision layer:**
  - Learn-then-Test certifies no automatic PASS up to α = 0.2.
  - The cascade lets 0 unsafe rewrites through per 100, with 44% going to a teacher.
  - Repair raises SAFE from 43 to 87 per 100.
  - At a 20% budget, the audit game leaves 36 unsafe rewrites per 1,000 against 75 under uniform audits.
  - No self-preference among judges (odds ratio 1.15, p = 0.29).
- `docs/poster/SafeAdapt-Math_poster.pdf` (48×36 in, vector) and a PNG preview, built by `scripts/build_poster.py`, which reads every number from the analysis outputs.
- `docs/results/FINAL_REPORT.md`: the final report.
- `.gitignore`: ignore `*_LOCAL_ONLY*` (failure galleries quote problem text).

### Joint adjudication done; final human labels (2026-11-28)
- A and B decided all 157 disagreements in `ADJUDICATE.xlsx`; every row has a comment. Applied with `scripts/adjudication_sheet.py apply` and `adjudicate.py --resolved`.
  - G1: 27 B, 20 A. G2: 26 B, 18 A.
  - Tie-breaks T1 (23 items) and T2 (43) adopted; now in `annotation_guide.md`.
- `adjudicated.csv`: 1,062 items (A only 370, B only 369, agreed 166, adjudicated 157).
- Human SAFE rate by requested transformation: plain 88%, chunked 78%, naive (realistic prompt) 50%.
- `data/annotations/ollama-v1/agreement_vs_adjudicated.md`: on the shared items, SAFE κ 0.81 (A) and 0.87 (B) against the final labels.
- Slurm job 9745927 (`scripts/human_methods.sbatch`) reruns every label-dependent method on these labels.

### Main-study labels in; joint-adjudication workbook (2026-11-27)
- Both main-study sheets are labelled and imported: A 693 of 693 rows, B 692 of 692, with 0 validation problems and the item text unchanged. The blank sheets are kept locally in `data/annotations/ollama-v1/blank_2026-11-20/`.
- Agreement on the 323 shared items, before adjudication:
  - SAFE: raw 85.4%, κ 0.68, AC1 0.74.
  - Math fidelity: κ 0.25, AC1 0.72. Leakage level (quadratic-weighted): κ 0.77.
  - On all 47 items where the SAFE calls differ, B made the stricter call.
- The sheets are not copies of the AI stand-in labels: they match it on all six key labels for 48% (A) and 53% (B) of rows.
- `scripts/adjudication_sheet.py` (new): `export` turns `TO_ADJUDICATE.csv` into `ADJUDICATE.xlsx`; `apply` writes the decisions back into the `*_final` columns, with the v1.2 validation. 4 new tests.
  - The 157 disagreements fall into four groups: G1, SAFE differs (47); G2, both not SAFE but a math or solvability label differs (44); G3, only the leakage level differs (23); G4, only presentation differs (43).
  - Proposed tie-breaks: T1 takes the higher leakage level (G3), T2 the lower presentation score (G4). Both apply only if A and B adopt them.
- `.gitignore`: ignore the ollama-v1 `TO_ADJUDICATE.csv`, `ADJUDICATE.xlsx` and `adjudicated.csv`, and the blank-sheet backup. They hold problem text.

### Audit fixes; script split between Cathy and Harshit (2026-11-20, evening)
- `docs/results/AUDIT_2026-11-20.md`: a read-only audit of all plans, results and claims, with the status of every planned method.
  - The bandits, CRC/LTT, the audit game, PPI, the cascade, the judge matrix, distillation and the trained checker are coded and tested, but have run only on stand-in labels.
  - The red team, variance and Dawid–Skene ran on the real run. Weighted conformal is synthetic only.
  - The LoRA judge, external audit and teacher survey were never run. GSM-IC and the paid rewriter matrix were dropped.
- **Video script:**
  - Labelled by speaker (Cathy: 1–5, 11, 13; Harshit: 6–10, 12, 14, 15); conversational, bold and confident, about 2,170 words.
  - The owner verified all 54 answer-changed rewrites by hand (2026-11-20), so the video calls them verified errors.
  - Human rates are the adjudicated labels: 4/50 careful, 14/20 realistic.
  - Corrected numbers: 21.5 h (not 1.5 days); Sonnet about 15× Haiku; relations 53 added and 45 lost (not 43/35); red team 11/15 → 10/15. The 25× and 93% claims were cut.
  - Precise caveats stay in `TECHNICAL_APPENDIX.md`.
  - `fig_judges.png` now reads "verified"; the PPTX was rebuilt with speaker-labelled notes.
- `scripts/labelfree_summary.py` writes `analysis/judges_labelfree.csv`, `judge_overlap.csv` and `flags_labelfree.csv`, so every judge number has a file. This corrects the relation counts to 53 added and 45 lost (they were quoted as 43/35).
- Appendix fixes: 45 agreed / 25 adjudicated; 553 repairs rechecked; 6,259 local calls; spend includes the pilot; the seed caveat on regeneration identity.
- `scripts/human_methods.sbatch`: the final run on human labels. It writes into `ollama-v1` and refuses to start if `adjudicated.csv` holds AI stand-in labels. The stand-in job would have overwritten the human folder.
- `HUMAN_ACTIONS`: key rotation raised to P0; Cathy to confirm her calibration labels; tie-break rule before Dec 2.

### Nov 23 video package and plan to finish (2026-11-20)
- `docs/video/VIDEO_DECK_nov23.md`: 15 slides with full narration, about 2,200 words (15–16 min). The problem statement comes first, the main finding right after it, and there is a new ethics slide.
- `docs/video/SafeAdapt-Math_video_nov23.pptx`: the Nov 16 v3 style, with the narration in the speaker notes. Built by `scripts/build_video_deck.py`.
- `docs/video/fig_prompt.png` and `fig_judges.png`: the only two charts, from `scripts/make_video_figures.py`, using committed aggregates only.
- `docs/video/TECHNICAL_APPENDIX.md`: all tables for the TF.
- `docs/PLAN_TO_FINISH.md`: video by Nov 23, poster Nov 30, labels Dec 1, adjudication Dec 2–3, final rerun and report Dec 3–4.

### Owner review applied; rubric v1.2; pooled PPI; flip check (2026-11-20)
- **Owner review of all 30 calibration adjudications.** This replaces the 2026-11-19 AI adjudication: 16 ACCEPT, 14 OVERRIDE (`data/calibration/pilot/owner_review_2026-11-20.csv`, `scripts/apply_owner_review.py`, `adjudicated.csv` rebuilt).
  - All 5 SAFE disagreements resolve to UNSAFE.
  - Adjudicated SAFE: careful 46/50, realistic 6/20 (was 50/50 and 7/20).
  - Agreement with the final labels on SAFE (`agreement_vs_adjudicated.md`): A κ 1.00, B κ 0.79, AI stand-in κ 0.79 (was 1.00).
- **Rubric v1.2, frozen 2026-11-20** (`docs/annotation_guide.md`, `docs/LABELLING_GUIDE.md`, `src/sheets_xlsx.py` instructions). It replaces the AI-written v1.1 rulings that contradicted the owner's:
  - "If…" is a condition: stating it as an event is math FAIL + solvability YES; a dangling "If" bullet is ambiguity NEW.
  - A line that loses its base is ambiguity NEW.
  - Any set-up intermediate is level 3.
  - Relevance cues are level 2 and Step labels level 1; any leak caps presentation at 2.
  - A target keeps the same agent and action.
  - Unclear relations make adaptation_needed YES.
  - The blank main sheets were re-exported (local only). No main item had been labelled.
- **`src/ppi_pooled.py`** (owner decision D2): a stratum-weighted pooled rate with a source-clustered bootstrap shared across strata; `ppi.py` is untouched. Stand-in dry run: 28.6% unsafe (CI 27.4–29.7%), replacing the invalid unweighted "all" row. 3 tests; `standin_methods.sbatch` runs it.
- **Variance flip check, labelled by the owner:** 2 SAFE flips among the 10 regenerations whose text changed (`variance/flip_check_scored.json`).
- `docs/HUMAN_ACTIONS.md`: statuses updated. Labelling is due 2026-12-01, joint adjudication 12-02 to 12-03. Key rotation stays with the owner.

### Paid judges complete; stand-in dry run of every method; status report (2026-11-20)
- All four OpenRouter judges finished on the 920 main rewrites. Rate-limited rows (new-account 20 rpm) were rerun with the `min_interval_s` throttle. Total paid spend $11.42 of $30.
- Seven-judge comparison (label-free), careful prompts: unsafe calls 3–10% for every judge except Llama 3B (85%). Of the 54 answer-changed rewrites: Sol 18, Sonnet 16, Haiku 13, Luna 12, Qwen 7, Gemma 4.
- Stand-in methods job 9403951: all 15 steps exit 0. Report `docs/results/ollama-v1-standin_report.md` (banner: AI stand-in labels, not ground truth); aggregate tables in `docs/results/ollama-v1-standin_analysis/` (failure gallery stays local).
- `docs/results/STATUS_REPORT_2026-11-20.md`: consolidated report (label-free results, calibration, stand-in dry run, caveats, what remains).

### Rubric v1.1 frozen; AI stand-in labels for a dry run of every method (2026-11-19)
- Calibration adjudicated by an AI adjudicator (pending owner review); rubric v1.1 frozen (`docs/annotation_guide.md`).
- **Owner decision:** Cathy is busy, so every label-dependent method first runs on **AI stand-in labels**. These are not ground truth, and the methods are rerun on human labels later.
  - `scripts/ai_label.py` + `ai_label.sbatch`: mistral-small3.2:24b, a family that is neither a rewriter nor a judge here. It reads only the annotator sheets, 4 GPU shards, $0.
  - It is scored first against the adjudicated calibration labels.
  - Output: `data/annotations/ollama-v1-standin/`.
- `scripts/standin_methods.sbatch`: evaluate, PPI, conformal (CRC + LTT), cascade, critic matrix, audit game, policy (offline + online), distill, trained checker, failure gallery (local only), report.
  - Everything runs in a mirror run folder, `data/outputs/ollama-v1-standin/`, so the real `ollama-v1` analysis stays untouched.
- `scripts/oscar_ollama_env.sh`: `OLLAMA_PORT` (default 11434, the frozen pipeline's), so jobs sharing a node don't collide.

### Free main run complete; paid judges relaunched (2026-11-19)
- Job 9153208 finished all stages on one A40 (21.5 h, $0, 6,483 calls): 1,044 AI rewrites + 124 controls checked by rules, three local critics and recomputation; 585 flagged rewrites repaired and rechecked; labelling sheets written (`data/annotations/ollama-v1/`, kept local: blinding + GSM1K licence).
- LABEL_PLAN: 1,597 items, 1,062 to label (323 double), about 693 per annotator, about 17.3 h each. That is above the earlier ~850 / 14 h estimate, because the realistic prompt sends all 300 outputs, and all 300 of their repairs, to labelling.
- Label-free methods: variance check (93% of regenerations identical text; rules decision flips 1/99), iterated red-team (held-out recall 0.73 -> 0.67 over 3 rounds, n = 15 per round), unsupervised critic ensemble, and weighted vs unweighted conformal risk control under a planted shift (synthetic). Report: `docs/results/ollama-v1_report.md`.
- `config.ollama-paid.yaml`: GPT-6.1 Sol uses reasoning effort `low` (the endpoint rejects `none`: HTTP 400). `scripts/paid_critics.py --critics` runs a subset, so each judge runs as its own CPU job against the shared $30 cap. `paid_critics.sbatch`: exit 0 on a successful main stage.

### Calibration complete, final dev pilot, paid critics prepared (2026-11-15, night)
- `data/calibration/pilot/sheet_B.xlsx` / `.csv`: annotator B's 70 calibration labels (imported with `sheets_xlsx.py import`, 70/70, no validation problems).
- `data/calibration/pilot/agreement_A_vs_B.md`: agreement table, SAFE κ 0.79 / AC1 0.89 / 93% raw (n = 70). Low: adaptation_needed (AC1 0.46), presentation (0.53), failure_codes (0.45, n = 19). All SAFE disagreements are A unsafe / B safe (5).
- `data/outputs/ollama-v1/`: final dev pilot (job 9153208, gate PASS), pilot generations, verify files for the three local critics, extractions, ledger, frozen config. The main run continues in the same job.
- `config.ollama-paid.yaml`: `config.ollama.yaml` plus four OpenRouter critics (anthropic/claude-haiku-5.5, anthropic/claude-sonnet-5.5, openai/gpt-6-luna, openai/gpt-6.1-sol), their prices, and `budget_usd: 30`. Everything else is identical (checked by diff), so primary decisions are unchanged. Data-retention routing: `provider: {data_collection: deny, zdr: true}`.
- `scripts/paid_critics.py` + `.sbatch`: CPU job that runs the paid critics cheapest first. It projects each critic's cost, from dev-pilot cost per row (+25%) or list prices, and skips any critic that would pass the cap. It fails fast without a key, stops at >5% critic errors, and never calls the extractor (it reuses the GPU job's cache; main stage waits for `.done/verify`).
- Paid-critic dev pilot (job 9156405): Haiku 5.5 unsafe on 5/50 and GPT-6 Luna unsafe on 6/50 (overlap 1); both catch gsm8k-train-5378 (Llama plain), which Qwen 32B and Gemma 12B pass. $0.029 total. Sonnet failed with HTTP 402: the OpenRouter account holds $0 credits. Sonnet/Sol and the main stage wait for a top-up.
- `docs/slides_nov16.md`: re-pilot numbers, calibration result, and slide 8 reframed (no single judge can be trusted); paid-critic plan and cost.

### Free tier on OSCAR: models set, dev pilot attempt 1 (2026-11-15)
- `config.ollama.yaml`: CCV-hosted models (`/oscar/data/shared/ollama_models`). Rewriters qwen3:14b, gemma3:12b, llama3.2:3b (`tier: cheap`); critics qwen3:32b (primary), gemma3:12b, llama3.2:3b; extractor qwen3:32b. Qwen thinking off via `reasoning_effort: none` (verified 2 vs ~450 output tokens). qwen3:4b critic dropped: it reasons regardless (~200 s per verdict).
- `src/llm.py parse_json_block`: `json.loads(strict=False)`, so raw newlines inside JSON strings parse (Gemma 3 chunked rewrites; 9/9 recovered on dev). Content unchanged; non-JSON replies still fail. Not a checker-rule change.
- `scripts/oscar_ollama.sbatch`: one job, one GPU (`pri-gpu`, 48 GB constraint); `STAGE=all` runs pilot → gate → main → label-free future methods. `scripts/oscar_ollama_env.sh`: CCV model store, never pulls, fails closed if another server holds port 11434.
- `scripts/pilot_gate.py`: section-4 stop rules + slide-8 table. Parse failures of a `tier: cheap` rewriter are reported per style, not gated (owner decision); all other rules apply to it.
- `scripts/oscar_smoke.*`, `oscar_candidates.*`, `oscar_bench.sbatch`: smoke test, cheap-rewriter screen, throughput check.
- `requirements.txt`: add `openpyxl` (xlsx sheets; 2 tests errored without it).
- `data/outputs/ollama-v1-attempt1/`: the first dev pilot (gate failed; kept as a record, see its README). Cheap rewriters, usable chunked outputs on dev: llama3.2:3b 0/10, phi3 0/10, qwen3:4b 0/10 (reasons until cut off), mistral:7b 8/10, gemma3:4b 10/10.
- `docs/slides_nov16.md`: 10-slide deck in the course format (motivation, problem, approach, two results, summary) + backups.

### Free tier + first human labels (2026-11-16)
- Branch `oscar-free-tier` cut from `dev-phases`. Added `docs/plan/AGENT_PROMPT_OSCAR.md`, a prompt for a Claude Code agent on OSCAR: setup, model choice, smoke test, dev pilot, main run, blinding rules.
- `docs/slides_progress_2.md`: 12-slide presentation content.
- `config.ollama.yaml`: a $0 tier with open-weight models served by Ollama on OSCAR. Qwen and Llama rewriters, a large Qwen primary critic and extractor, and a Llama critic. The model tags are examples to be set from `ollama list`. Claude/GPT critics can be added later on the same outputs and labels.
- `scripts/oscar_ollama.sbatch`: Slurm job that starts Ollama, pulls the configured models, and runs the dev pilot (default) or the full run through the sheets.
- Annotator A's calibration labels imported (`data/calibration/pilot/sheet_A.xlsx` / `.csv`; 70/70 complete).
- `sheets_xlsx`: a NO_REWRITE_NEEDED row whose text is an exact copy of the original gets the safety labels filled in automatically.

### Easier labelling (2026-11-15)
- `src/sheets_xlsx.py` (`make sheets-xlsx` / `make import-sheets`): Excel sheets with dropdowns for every label, a QUICK = ALL CLEAR shortcut, a live green "done" column, frozen problem columns, and Instructions and Codes tabs. Import validates every row (enums, conflicts, evidence for flagged rows, failure codes, abstention) and writes the CSV the other scripts read.
- Calibration and main-study sheet builders also write the xlsx files; `adjudicate.py` imports newer xlsx files first.
- `docs/LABELLING_GUIDE.md`: a 10-minute quick start, with worked examples from the Nov 2 run (none from the calibration set).
- Calibration `sheet_A.xlsx` / `sheet_B.xlsx` generated. Tests: `test_sheets_xlsx.py` (3).

### Audit + Option-2 build (2026-11-15; code only, no paid API calls)
- **Lean labelling (prespecified):** `make_annotation_sheets.py --config` reads a `labelling:` block.
  - 50% of sources for the careful prompts, paired across rewriters and styles; all realistic-prompt outputs; repairs of labelled originals; 30% of the baseline, nested.
  - Two annotators split the items with 30% shared. `LABEL_PLAN.json` gives counts and hours.
  - Full design unchanged without the block.
- **`src/adjudicate.py` + `make adjudicate`:** merges the two sheets, lists disagreements in `TO_ADJUDICATE.csv`, and writes `adjudicated.csv` (annotator ADJ, provenance column).
- **PPI in the pipeline:** the `evaluate` step also runs `ppi.py`. The report gains a "Rates for every condition" section, a "Checker version sensitivity" section (`evaluate.policy_sensitivity`, `v10_style_decision`), and refusal/empty columns in the outputs table.
- **Cost controls:**
  - `src/estimate_cost.py` + `make estimate` (per step and model, from measured pilot tokens; upper bounds for OpenRouter).
  - `budget_usd` in every config and `run_phase1.py --budget`: a paid step is refused when spent (ledger) + its estimate would exceed the cap.
  - New tiers `config.matrix-budget.yaml` (Haiku primary critic + extractor, Qwen critics; about $7.2) and `config.matrix-mid.yaml` (Sonnet primary critic; about $18). The full `config.matrix.yaml` is about $58.
- **"Fetch all":** the `fetch` step passes `--gsm1k` whenever `ext_gsm1k` is in the partitions (it was silently skipped before). GSM-IC moves to future work.
- **Checker v1.1.1:** "left"/"other" offset a dropped "remaining" only in their quantity senses. Dev pilot unchanged (29/11/0). The known number-rule blind spot is documented in `docs/methods/verifier.md`.
- **Task H, future methods** (synthetic tests now, real data later):
  - `policy_online.py`: Thompson sampling, LinUCB, epsilon-greedy replay; IPS/SNIPS/DR off-policy evaluation; a feedback logger and demo widget.
  - `audit_game.py`: Stackelberg SSE by multiple LPs, robust interval variant, uniform and proportional baselines.
  - `critic_ensemble.py`: Dawid–Skene.
  - `train_checker.py`: CPU classifier, with an optional GPU LoRA judge.
  - Weighted conformal in `conformal.py` (opt-in; `--shift-demo`).
  - `redteam.py --iterated` with a held-out attack set.
  - `fetch_data.py --mgsm/--science` (licences verified: MGSM CC BY-SA 4.0, ARC CC BY-SA 4.0), `prompts/translate_plain_v1.txt`, `prompts/hint_levels_v1.txt`, `src/prompt_vars.py`, `docs/annotation_guide_hint_levels.md`, `docs/plan/STUDENT_STUDY.md`.
- Method notes for each new module; new make targets.
- Tests: `test_run_safety.py` (15) plus 45 from the Task H modules; 221 total.

### Open model + generator × critic matrix (2026-11-11, Task A2; code only, no real API calls)
- `llm.OpenAICompatibleProvider` (`openai_compat`): any OpenAI-compatible host. json_schema → json_object fallback, schema validation, `<think>` stripping, host-reported cost and serving provider logged. The key is read from the env var named in `api_key_env`
- `config.matrix.yaml` (run `matrix-v1`): rewriters Haiku 5.5, Sonnet 5.5, Qwen3.8-27B; critics Opus 5.5 (primary), Sonnet 5.5, Qwen3.8-27B, Qwen3.5-9B; `family` tags; OpenRouter routing `data_collection: deny`, `zdr: true`
- `verify.py --critic NAME` / `--all-critics`; `critic_specs`, `verify_path`; rows store `critic_name`, `critic_family`, `critic_model`; new `critics` orchestrator step (13 steps)
- `common.primary_verify_files`: report, distill, failure gallery, release and variance read primary-critic files only
- `ledger.py`: `critic_name`, `family`, `cost_source` columns; prefers host-reported cost
- `src/critic_matrix.py` + `make critic-matrix`: per-critic metrics with clustered CIs, generator × critic grid, self-preference logit, ensembles, critic-option Pareto; report section and figure
- `evaluate.fit_logit_clustered`: `logit_unsafe`'s fit rule factored out without behaviour change
- Docs: `docs/methods/critic_matrix.md`, Qwen section in `docs/model_selection.md`, CITATIONS (Zheng 2023, Verga 2024)
- Tests: `test_llm_openai_compat.py` (9), `test_critic_matrix.py` (9), `test_matrix_pipeline.py` (8); 161 total

### Verifier v1.1 (2026-11-11, dev problems only)
- `verify.decide`: `program:RELATIONS_DIFFER` is no longer a REVIEW reason when the recomputed answers MATCH; `relation_types_equal` stays in the row
- `deterministic_checks`: new values written only as a word one…ten → REVIEW `NUMBER_WORD_ADDED` (digits unchanged); synonym classes for total/remaining phrases; "each" counted by presence; human cue names in `readable()`; new REVIEW flag `CHUNK_FORMAT` for chunked outputs
- `VERIFIER_VERSION = "1.1"` stored in every verify row; `verify.py --redecide` re-decides a stored verify file offline (layer 1 recomputed, critic and program reused)
- Dev pilot re-decided offline ($0): 17/22/1 → 29 PASS / 11 REVIEW / 0 REJECT (`pilot_generations.verify-critic-det-program.v1_1.jsonl`; v1.0 file kept)
- `docs/methods/verifier.md` (version log); `docs/run_examples.md` regenerated from the v1.1 file with updated notes
- Tests: `tests/test_verifier_v11.py` (23 tests); 135 total

### Summary (2026-11-02, branch dev-phases)
All phases coded and tested offline (108 tests after the Nov 2 statistical review); mock pipeline runs end to end; real Anthropic pilot run and verified ($1.19); check-in 1 materials.

### Added
- Phase plan docs (docs/plan/)
- Makefile
- Anthropic-only config
- Phase 1 gap fixes (baseline schema, persistent extraction cache, offline layer ablations)
- ledger, orchestrator, calibration tooling, report generator, variance check, GSM-IC fetch
- Phase 2 methods: conformal, cascade, ppi, policy, redteam
- Phase 3: external audit harness, teacher prompt survey, demo, distill stub
- Phase 4: final report skeleton, release packaging
- Real pilot `anthropic-v1` (Nov 2): 40 generations on the dev set (claude-haiku-5-5, claude-sonnet-5-5 × plain, chunked), 3-layer verify (Opus critic and extractor), ledger: 123 calls, $1.19. Verifier decisions 17 PASS / 22 REVIEW / 1 REJECT; 40/40 program answers match
- Calibration sheets for the 70-item pilot relabel (`data/calibration/pilot/`)
- Check-in 1 note (`docs/checkin_1.md`) and 6-slide deck (`docs/SafeAdapt-Math_checkin1.pptx`)
- "Updates and Progress" deck, 11 slides with speaker notes (`docs/SafeAdapt-Math_updates_progress.pptx`), and its source text for the design tool (`docs/slides_updates_progress.md`)
- `docs/run_examples.md`: verbatim real outputs and checker evidence (real pilot + earlier pilot), with all 40 decisions
- `docs/PROJECT_OVERVIEW.md`: structure, methods, code map, future method plans
- `src/push_hf.py` + `make hf-stage` / `make hf-backup`: licence-aware, secret-scanned backup of run data, labels, pilot, prompts and configs to a private HF dataset repo (`harshitaggarwal/safeadapt-math`); 4 tests
- `docs/plan/AGENT_PROMPT_NEXT.md`: detailed hand-off prompt for the next agent (remaining code and steps). Now includes Task A2 (open model Qwen + full generator × critic matrix, self-preference test, critic ensembles) and Task H (code every future method: online bandit + OPE, Stackelberg audit game, small open checker, Dawid–Skene, iterated red-team, weighted conformal, broader-scope adapters, student-study design)

### Changed
- Statistical review of Phase 2 modules and the exploratory logit (2026-11-02):
  - `ppi.py`: predictor term now uses the unlabelled items only (standard PPI split); PPI++ λ uses the unlabelled count; stratified or joint source bootstrap; reduces to classical at 100% labelled. Coverage on synthetic data ≈ 0.95 (was 0.995–1.0).
  - `evaluate.logit_unsafe`: separation fallback is now Firth bias-reduced logit with source-cluster bootstrap SE/CI/p (was L1 with no inference); quasi-separation detected via warnings, max SE and |coef|; table labelled exploratory in the report.
  - `conformal.py`: LTT docstring no longer claims risk monotonicity (not needed for fixed-sequence validity); per-condition `--by` rows marked descriptive.
  - New tests: PPI all-labelled = classical, λ uses unlabelled n, super-population coverage, joint bootstrap; Firth on separated / quasi-separated data and agreement with MLE; LTT FWER under non-monotone risk.

## [0.1.0] - 2026-10-19

### Added
- Initial pipeline
- Frozen sample
- Pilot (70 outputs)
- Docs
- 13-slide deck
