# What a person must do before the final results (updated 2026-11-27: both main sheets labelled)

Everything that can run without a person has run (`docs/results/STATUS_REPORT_2026-11-20.md`).
**P0** blocks the final results; **P1** needed for a clean final; **P2** optional.

## Checklist

| # | Pri | Task | Who | Status |
|---|---|---|---|---|
| 1 | P0 | Review the 5 SAFE adjudications | Owner | **DONE.** All 5 overridden to UNSAFE. |
| 2 | P1 | Review the other 25 calibration adjudications | Owner | **DONE.** 16 ACCEPT and 14 OVERRIDE in total, in `data/calibration/pilot/owner_review_2026-11-20.csv`; applied, giving `adjudicated.csv`. |
| 3 | P1 | Approve the rubric | Owner | **DONE**, as v1.2 (2026-11-20). The text now carries the owner's rulings; v1.1 had AI-written rulings that contradicted them. |
| 4 | P0 | Blind main labelling, annotator A: `data/annotations/ollama-v1/sheet_A.xlsx`, 693 items, about 17.3 h | A | **DONE** 2026-11-27: 693 of 693 rows, 0 validation problems. |
| 5 | P0 | Blind main labelling, annotator B (Cathy): `sheet_B.xlsx`, 692 items, about 17.3 h | B | **DONE** 2026-11-27: 692 of 692 rows, 0 validation problems. |
| 6 | P0 | Joint adjudication of the disagreements among the 323 items both label. Run `python src/adjudicate.py --ann data/annotations/ollama-v1`, fill the `*_final` columns, then rerun with `--resolved TO_ADJUDICATE.csv`. | A + B | **TODO, now** (target Nov 29, so the poster can carry final numbers). Use `data/annotations/ollama-v1/ADJUDICATE.xlsx`, 157 items: G1 SAFE differs (47), G2 both not SAFE but a math or solvability label differs (44), G3 leakage level only (23), G4 presentation only (43). Then run `python scripts/adjudication_sheet.py apply data/annotations/ollama-v1` and `adjudicate.py --resolved`. Before adjudication, SAFE is κ 0.68 (raw 85%); on all 47 G1 items B made the stricter call. |
| 7 | P2 | Variance flip check (10 pairs) | Owner | **DONE.** 2 SAFE flips (v003, v009), in `variance/flip_check_scored.json`. |
| 8 | P1 | D2: stratum-weighted pooled PPI | Owner decided FIX | **DONE.** `src/ppi_pooled.py`; `ppi.py` and the per-stratum rows are untouched. |
| 9 | **P0** | Rotate the OpenRouter key (it is in a session transcript) | Owner | **TODO, now** (only the owner can do it). Revoke the pasted key; put the new one in `~/.config/safeadapt/openrouter.env` and chmod 600. |
| 10 | P2 | D3: remaining OpenRouter credit (about $18.58) | Owner | **DONE**: keep it unused. |
| 11 | P0 | Rerun every method on the human labels (`sbatch scripts/human_methods.sbatch`); review the final report | Claude runs, owner reviews | **Waiting on 6.** Check the careful-prompt rate against the five calibration overrides before quoting it. |
| 12 | P0 | Cathy confirms her calibration labels (sheet B) were entered by hand; they match the AI labeller's SAFE calls on all 70 items (the audit finding) | B | **TODO** before recording |
| 13 | P2 | Agree the tie-break for strict-vs-lenient cases before the Dec 2 joint adjudication (write it into `annotation_guide.md`) | A + B | **TODO**, part of 6. Proposed in the workbook: T1, a leakage-level-only disagreement takes the higher level; T2, a presentation-only disagreement takes the lower score. Adopt both with one cell, then copy the rule into `annotation_guide.md`. |

**Critical path:** 4 and 5 are done → 6 (now, target Nov 29) → 11.


## Decisions recorded (2026-11-20)

| ID | Decision | Owner's choice |
|---|---|---|
| D1 | Rubric | Approve the written rubric, not the AI adjudications. The written rubric is now v1.2, which matches the owner's rulings. |
| D2 | Pooled PPI | FIX with one stratum-weighted function. Per-stratum rows stay; never quote the unweighted "all" row. |
| D3 | OpenRouter credit | KEEP UNUSED until the judge prompt stops siding with the lenient label. |
| D4 | Annotators | The same A and B as in calibration. |
| D5 | Deadline | Both sheets 2026-12-01; joint adjudication 2026-12-02 and 12-03. |
| D6 | Stand-in results | Appendix only, as an AI-versus-human finding. Do not quote κ 1.00; it is 0.79 against the owner's labels. |

## Rules for labellers

- Never open `KEY_DO_NOT_OPEN.csv`.
- A and B don't discuss items until the joint adjudication.
- Fill every key label. Any FAIL, any solvability YES, ambiguity NEW or leakage > 0 needs the offending words in `evidence`.
- Rubric v1.2 highlights:
  - "If…" is a condition. Keep it on the question.
  - A dangling "If" bullet is ambiguity NEW.
  - Relevance cues are leakage 2. Step labels are leakage 1.
  - Any leak caps presentation at 2.
