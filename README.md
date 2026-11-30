# SafeAdapt-Math: when "easier to read" becomes "easier to solve"

**Auditing AI accessibility rewrites of math word problems for students with disabilities.**
Harvard COMPSCI 2880 (AI for Social Impact), Fall 2026 · Harshit Aggarwal · Cathy Liu.

An accommodation keeps the task and changes how it is presented; a modification changes the task. We test whether AI
rewrites of math word problems (plain language, chunking) stay accommodations, and how to check them automatically.

## Start here

| If you want… | Read |
|---|---|
| **The poster** (Nov 30, 48×36 in) | [`docs/poster/SafeAdapt-Math_poster.pdf`](docs/poster/SafeAdapt-Math_poster.pdf) · fallback layout [`…_fallback.pdf`](docs/poster/SafeAdapt-Math_poster_fallback.pdf) |
| **The final report** (methods, every result, limits) | [`docs/results/FINAL_REPORT.md`](docs/results/FINAL_REPORT.md) |
| **The slides** (15, final results, speaker notes) | [`docs/deck/SafeAdapt-Math_final.pptx`](docs/deck/SafeAdapt-Math_final.pptx) |
| Likely questions at the poster, with answers | [`docs/poster/VISITOR_QA.md`](docs/poster/VISITOR_QA.md) |
| The laptop demo (offline, no key) | [`docs/poster/DEMO_RUNBOOK.md`](docs/poster/DEMO_RUNBOOK.md) · app [`demo/app.py`](demo/app.py) |
| What comes next (plan, costs, literature) | [`docs/plan/NEXT_PHASE.md`](docs/plan/NEXT_PHASE.md) |
| Method notes (one per method) | [`docs/methods/`](docs/methods/) |
| The labelling rubric (v1.2) | [`docs/annotation_guide.md`](docs/annotation_guide.md) · quick guide [`docs/LABELLING_GUIDE.md`](docs/LABELLING_GUIDE.md) |
| What changed, and when | [`CHANGELOG.md`](CHANGELOG.md) |
| Reproducing the runs | [`docs/REPRODUCIBILITY.md`](docs/REPRODUCIBILITY.md) · report §8 |
| Earlier material (check-ins, plan, dossier) | [`docs/checkin_1.md`](docs/checkin_1.md) · [`docs/dossier.md`](docs/dossier.md) · [`docs/plan/ROADMAP.md`](docs/plan/ROADMAP.md) |

## Results (human labels; details and caveats in the final report)

- **Rewrites change the task.** Of rewrites by three free AI models (Qwen 14B, Gemma 12B, Llama 3B), 92% made with a
  one-line teacher request change the task (277 of 300), and 22% even with careful prompts (69 of 310). Most
  careful-prompt failures restate an "If…" condition as a fact; without that rule, 5% still fail.
- **Leaky rewrites are easier to solve:** they raise a 1B model's accuracy from 36% to 60%.
- **AI judges need the rubric.** With a generic prompt, judges catch 5–15 of the 69 careful-prompt failures; given our
  rubric, GPT-6.1 Sol catches 67. In a pre-registered held-out test on 62 new problems it caught 40 of 43, at 15% false
  alarms. The free local judge cannot use the rubric (5 of 69; 5 of 43 held out).
- **Free tier:** a checker trained on our labels catches 55 of 69 (38 of 43 held out); with conformal risk control it
  auto-passes 47% of careful rewrites while keeping rewrites both passed and unsafe under 5%.
- **One prompt sentence helps, model by model:** "keep the If… in the question" cuts that restatement from 87% to 56%.
- **Labels:** 1,062 rewrites labelled by the two authors on a written rubric; 323 double-labelled (κ 0.68, 0.33 on
  careful prompts); every disagreement settled jointly.

## Status (2026-11-29)

- **Done:** generation, checking and repair on one OSCAR GPU (run `ollama-v1`, $0 in API fees); 1,062 human labels,
  adjudicated; every prespecified method on the human labels; paid frontier judges ($25.93 in all); the review fixes;
  the held-out test; the "If…" prompt fix; the inspection game; active, stratified PPI; the poster and the report.
- **Running:** nothing.
- **Next:** see [`docs/plan/NEXT_PHASE.md`](docs/plan/NEXT_PHASE.md) (tools audit, expert labels and rubric v1.3,
  harder math, simulated-student difficulty, a teacher-review study).

## Branches and runs

`main` is the only branch (`oscar-free-tier` was merged into it and deleted on 2026-11-30; the poster's QR code
opens the repository root). The reported run is `ollama-v1` (`config.ollama.yaml`, free open-weight models on OSCAR) with paid
judges in `config.ollama-paid.yaml` and `config.ollama-paid-v2.yaml`. Row-level outputs, labelling sheets and keys stay
local (blinding and the GSM1K licence); aggregates are in `data/outputs/ollama-v1/analysis/`. The earlier
`anthropic-v1` and cross-family `main-v1` configs are kept for reference.

## Roadmap

Phase-by-phase history and decisions: [`docs/plan/ROADMAP.md`](docs/plan/ROADMAP.md). Next phase:
[`docs/plan/NEXT_PHASE.md`](docs/plan/NEXT_PHASE.md).

## Quick start

The reported run used the OSCAR free tier: `sbatch scripts/oscar_ollama.sbatch` (generation, checking, repair, sheets),
then `sbatch scripts/human_methods.sbatch` once labels exist; the 2026-11-29 additions are listed in report §8. The
generic pipeline below works with API models:

```bash
python -m pip install -r requirements.txt
python src/fetch_data.py                      # GSM8K + ASDiv into data/raw/ (checksums verified)
python -m unittest discover -s tests -v       # all offline; includes a mock end-to-end run

cp config.example.yaml config.yaml            # freeze before the main run
export OPENAI_API_KEY=... GEMINI_API_KEY=... ANTHROPIC_API_KEY=...
python src/collect_outputs.py --config config.yaml --pilot      # dev problems, real generators
python src/collect_outputs.py --config config.yaml              # main + external, plain & chunked
python src/collect_outputs.py --config config.yaml --ablation   # realistic teacher prompt, 100 main problems
python src/baseline.py data/frozen/main.jsonl > data/outputs/main-v1/baseline_main.jsonl
python src/verify.py data/outputs/main-v1/generations.jsonl --config config.yaml
python src/repair.py data/outputs/main-v1/generations.jsonl data/outputs/main-v1/generations.verify-critic-det-program.jsonl --config config.yaml
python src/make_annotation_sheets.py data/outputs/main-v1/generations.jsonl data/outputs/main-v1/ablation_generations.jsonl data/outputs/main-v1/repairs.jsonl
python src/evaluate.py --labels <adjudicated.csv> --key data/annotations/main-v1/KEY_DO_NOT_OPEN.csv --verify <verify.jsonl>
```
**Offline dry run.** Add `--mock` to `collect_outputs.py`, `verify.py` or `repair.py`. Mock runs write to `*-mock` folders only.

**GSM1K text.** Run `python src/fetch_data.py --gsm1k` (needs `datasets`). The GSM1K card declares no license, so keep the text local.

**GSM-IC (optional).** `python src/fetch_data.py --gsmic` downloads the two GSM-IC splits (Shi et al., ICML 2023), prints the
repository's licence status (no LICENSE file; citation requested), and freezes 12 distractor problems to
`data/frozen/ext_gsmic.jsonl`, spread over the role × number × topic labels. Add `ext_gsmic` to `partitions:` in your config
*before* the main generation if you want it; the text is local only, like GSM1K.

## One-command pipeline
```bash
make help                                                    # every target, with what it writes
make phase1 MOCK=--mock                                      # offline: fetch -> generate -> verify -> repair -> sheets
python src/run_phase1.py --config config.anthropic.yaml --until sheets   # real Anthropic-only run, stop at the sheets
```
Each step is skipped when its output already exists, so a run can be resumed after an interruption.

## Calibration
Both teammates label all 70 pilot outputs blind, then compare, adjudicate and freeze rubric v1.
```bash
python src/calibrate.py --make-sheets                        # data/calibration/pilot/{sheet_A,sheet_B,KEY_DO_NOT_OPEN}.csv
python src/calibrate.py --agreement A.csv B.csv              # kappa / Gwet AC1 per label (markdown)
python src/calibrate.py --disagreements A.csv B.csv data/calibration/pilot/KEY_DO_NOT_OPEN.csv   # -> disagreements.csv
python src/calibrate.py --compare-preliminary adjudicated.csv data/calibration/pilot/KEY_DO_NOT_OPEN.csv
```
`--compare-preliminary` scores the AI preliminary labels in `pilot/` against the human adjudicated ones; it is a rubric
sanity check, not a result. Open the key only after both sheets are complete.

## Rules that protect the result
1. Never resample `data/frozen/`. Never touch `main` while developing prompts or the rubric: use `dev`.
2. Keep the first response; retry once on API errors only. Never regenerate because an output looks bad.
3. Annotate blind: do not open `KEY_DO_NOT_OPEN.csv` or verifier outputs until labels are adjudicated.
4. Freeze verifier rules on dev before looking at main labels.
5. The pilot and the constructed stress cases are illustrations. Never quote them as rates.
