# Pre-registered held-out test

`scripts/heldout.py` · jobs: `scripts/judges_v2.sbatch` and `scripts/judges_v2_free.sbatch` with `SUB=judges_v2_heldout` · tests: `.venv/bin/python -m unittest tests.test_heldout` · pre-registration: `docs/methods/heldout_prereg.json`

**Status (2026-11-29):** done. GPT-6.1 Sol + rubric 40 of 43 (15% false alarms); learned checker 38; CRC 1.6% both passed and unsafe. Results in `analysis/heldout.csv` and FINAL_REPORT §5.10.

## Why
The rubric judge prompts, the learned checker and conformal risk control were all built after the labels existed and were scored on the same 310 labelled careful-prompt rewrites (FINAL_REPORT §5.4–5.5; the 2026-11-29 reviews). This test scores them on items nobody has labelled or looked at.

## The held-out set
- The lean labelling design (prespecified 2026-11-15) labelled the careful-prompt rewrites of half of the 124 study problems. The other 62 problems' careful-prompt rewrites were generated, checked and judged with the original prompts, but never labelled.
- Held-out set: those 310 first-pass careful-prompt rewrites (249 GSM8K, 30 ASDiv, 31 GSM1K). No problem appears in both sets (`heldout.py select` checks this).

## Frozen before any held-out label (`heldout.py freeze`)
- **Learned checker:** trained on all 310 labelled careful rewrites (same features and settings as the report); it flags the top 36.8% of the held-out pool, which is the rules' REJECT-or-REVIEW rate on that pool.
- **Conformal risk control:** λ calibrated at α = 0.05 on the labelled set's out-of-fold learned scores (and on the rule risk score). Held-out check: the share of rewrites that are both passed and unsafe stays at or below 5%.
- **Baselines:** rules, the full free checker, the five judges' original-prompt verdicts, and a one-line "If…" pattern rule (`if_restated`).
- **Judges:** the prompt that did best per judge on the labelled set: GPT-6.1 Sol "solve both" (primary endpoint), Haiku, Sonnet and Luna with the rubric + examples, and the free Qwen3 32B with the rubric + examples. Prompt hashes are recorded.
- Everything row-level is written to `data/outputs/ollama-v1/heldout/decisions_LOCAL_ONLY.csv` (local); its SHA-256 and all parameters are in the committed `heldout_prereg.json`. After the judge jobs, `heldout.py freeze-judges` adds the verdict files' hashes, again before labelling.

## Labels
One annotator (the first author) labels all 310 on rubric v1.2 as adjudicated, blind to the model and the prompt condition (`sheet_H.xlsx`: the "requested" column reads "hidden"; order shuffled with seed 2881). Chunked rewrites are recognisable by layout, so blinding to condition is partial.

## Endpoints (`heldout.py analyse`)
- **Primary:** GPT-6.1 Sol with the "solve both" prompt: recall on held-out unsafe rewrites and false-alarm rate on held-out safe ones, against the labelled-set values (67/69 and 32/241).
- **Secondary:** each judge original vs rubric prompt; learned checker vs rules at the same flag rate; CRC pass rate and the share both passed and unsafe; the "If…" pattern rule; the held-out unsafe rate.
- Output: `analysis/heldout.csv` and `.md` (aggregates only). Source-clustered bootstrap CIs.

## Limitations
- **Leniency.** The labels are one annotator's: the first author, who was the more lenient annotator on careful prompts in the main study (on shared careful items: 7% flagged vs the second annotator's 27%; sensitivity 0.42 against the final labels). They were made by hand in about 9 minutes (252 of 310 marked ALL CLEAR) and found no leaks. Held-out recall is therefore recall on the failures this annotator flags, mostly the "If…" rule, and the held-out unsafe rate is likely an underestimate of what adjudicated labels would give. No second annotator (owner decision).
- One annotator, who is also an author: they labelled about 693 of the training labels and hand-checked 54 careful rewrites (some may be in this set) before rubric v1.2 was frozen.
- The learned checker's held-out scores come from a model trained on all labelled data, while λ was calibrated on out-of-fold scores; a scale difference between the two would show up as a miss of the CRC check.
- One held-out draw of 62 problems: the CRC check is a single realisation, not a coverage estimate.
