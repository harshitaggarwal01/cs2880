# Next phase: SafeAdapt-Math after the poster

Plan v1 · 2026-11-29 · status from the repo at `c067282`.

## 0. Decisions taken 2026-11-29 and what is running

- **Affiliation:** Harvard COMPSCI 2880 everywhere (poster, report, survey; `f7f3de6`).
- **Results (2026-11-29 evening):** held-out test done (report §5.10: Sol + rubric 40/43 at 15% false alarms; free Qwen 5/43; learned checker 38/43; CRC 1.6% both passed and unsafe; labels by the first author only). Prompt fix done label-free (report §5.11: 'if' dropped 87% → 56%; Gemma 98% → 42%, Qwen 76% → 69%); human spot check done (30% vs 55% unsafe, partly annotator leniency; Gemma 79% → 32%, Qwen 33% → 29%). Paid spend today $5.32.
- **Running:** nothing (all jobs finished 2026-11-29).
- **Today (one day):**
  - **Held-out test (§3.1): pre-registered** in `c067282` (`docs/methods/heldout.md`, `heldout_prereg.json`). Judge jobs 9771622 (free Qwen, GPU) and 9771623 (four paid judges, cap $7, expected about $5.35) are queued. The owner labels `data/annotations/ollama-v1-heldout/sheet_H.xlsx` (310 rows, blind to model and prompt condition, about 5–6 h). After the judge jobs and before labelling: `python scripts/heldout.py freeze-judges` and commit; after labelling: `python scripts/heldout.py analyse`.
  - **"If…" prompt-fix (§3.0):** job 9771621 (1 GPU, $0) generates and checks `chunked_v2` rewrites, then `scripts/iffix.py compare`; then `iffix.py sheet` makes a 60-row blind spot-label sheet (`docs/methods/iffix.md`).
  - **Methods built today:** the inspection game (§4.2) and active labelling + stratified PPI (§4.1); see their method notes.
- **Future items (not started; owner's decision to defer):** real teacher-tools audit (§3.2); harder math and new datasets (§5); simulated-student IRT (§4.1); fine-tuned checker with synthetic leaks (§4.4); teacher-review study (§3.3); dense labels and rubric v1.3 (§3.4); safety-constrained bandit and live pilot (§4.3); anytime-valid monitoring (§4.1); student study (§6).

## 1. Planned methods: what ran, what didn't

| Method (plan source) | Status | Result on real labels | Next |
|---|---|---|---|
| Conformal risk control + Learn-then-Test (Phase 2A) | **Run** | CRC with the learned score passes 47% of careful rewrites (joint risk 2.4%); LTT certifies nothing at α ≤ 20% | More labelled sources (LTT needs them); per-condition calibration |
| Weighted conformal under shift (Task H) | **Coded, synthetic only** | — | Run on the GSM1K/ASDiv shift and on new rewriters |
| Cost-aware cascade (2B) | **Run** | rules → critic → ship: 8 unsafe / 100 through; the teacher route assumes perfect teachers | Measure real teacher accuracy (§3.3) |
| Prediction-powered inference (2C) | **Run** | pooled unsafe rate 28.6% (27.4–29.7) | Active labelling to choose items (§4.1) |
| Offline contextual-bandit policy + OPE (2D) | **Run** | does not beat the non-AI splitter (0.105 vs 0.132) | Richer action set incl. the "If…" prompt fix; safety-constrained objective |
| Online bandit (Thompson, LinUCB) + OPE (Task H) | **Run as replay simulation** | regret table; estimators within 4.2 points of truth in simulation | Needs live teacher feedback (deployment, IRB) |
| Stackelberg audit game (Task H) | **Run** | 43 vs 57 vs 79 unsafe / 1,000; robust plan wins at upper bounds | Rebuild as an inspection game tied to checker recall (§4.2) |
| Dawid–Skene critic ensemble (Task H) | **Run** | label-free audit misleading (0.91 sensitivity claimed vs 0.07 on careful prompts) | Joint human + judge latent-class model |
| Small open checker / distilled layer (3D, Task H) | **Run** | learned checker 55/69 at a 37% flag rate | Fine-tuned cross-encoder; synthetic augmentation (§4.4) |
| Iterated red team (2, stretch) | **Run, small** | held-out recall 11/15 → 10/15 | Larger held-out set; strategic-classification framing |
| Self-preference logit (A2) | **Run** | none detected (OR 1.15, p = 0.29) | — |
| Repair (Phase 1) | **Run** | SAFE 43 → 87 per 100, readability falls | Repair that keeps readability |
| Judge-prompt ablation (added) | **Run** | gain is the "If…" rule (Sol 2 → 54 of 54) | Held-out test (§3.1) |
| Solve test (added) | **Run** | leaks: 1B solver 36% → 60%; confounded with prompt | Within-prompt design; dose-response by leak level |
| Scope adapters: multilingual, hint levels, science (Task H) | **Prompts + code only** | — | §5 |
| GSM-IC distractors (decision 2026-11-15) | **Not run** | — | §5 |
| External-tool audit: Diffit, MagicSchool, Khanmigo, ChatGPT/Gemini (3A) | **Harness built, nothing collected** | — | §3.2 (highest external-validity value) |
| Teacher prompt survey (3B) | **Instrument built, not fielded** | — | needs the human-subjects determination |
| Closed-model rewriters, cross-family run (`main-v1`/`matrix-v1`) | **Not run** (frontier models only judged) | — | folds into §3.2 |
| Student study, differential boost (`STUDENT_STUDY.md`) | **Design only** | — | §6 |
| Release packaging, HF dataset (Phase 4) | **Partly** | — | this week |

## 2. What limits the current results (from the 2026-11-29 reviews)

1. **One contested rule drives the careful-prompt numbers.** 54 of 69 failures break only the "If…" rule; the rubric partly contradicts itself on it; annotators disagree (κ 0.33 on careful items).
2. **No held-out test** for the rubric judge prompts or the learned checker; both were built after the labels existed.
3. **External validity:** three free 3–14B rewriters, one guessed teacher prompt, grade-school arithmetic, author labels.

## 3. Plan

### 3.0 This week (course close-out, Phase 4, by Dec 5)
- `make release`, dataset card, HF release without GSM1K text; handoff doc.
- Decide the Harvard/Brown attribution (README says Harvard COMPSCI 2880; poster and report say Brown).
- Quick experiment, about 1 GPU-hour: add "keep any 'If…' clause in the question line" to `chunked_v1` and regenerate on the labelled sources; the rule-based checker plus a 20-item spot label tells whether the main careful-prompt failure disappears.

### 3.1 Held-out test, already half-built (1–2 weeks)
- **Data exists:** 310 careful-prompt rewrites of 62 problems were generated but never labelled (249 GSM8K, 30 ASDiv, 31 GSM1K).
- **Pre-register** (commit before any labelling): the rubric judge prompt (`critic_v2_solve`, Sol), the learned checker and its threshold, and the CRC level.
- **Label** with a non-author, ideally a special-education teacher, blind to model **and** prompt condition (drop `transformation_requested` from the sheet). About 5–6 hours.
- **Run** the paid rubric judges on the 310 (Sol with "solve both" cost $1.25 on the labelled 310; all four judges with one prompt each, about $4.60; Sonnet is most of it).
- **Report** recall, false alarms and CRC coverage on truly held-out items, and expert-vs-author agreement on the "If…" rule. Keep the holdout locked after this one use (the reusable-holdout argument, §7.3).
- **Baselines** for the cascade and CRC: Trust or Escalate and Conformal Alignment (§7.4).

### 3.2 Real tools teachers use (2–4 weeks)
- Collect rewrites with the existing harness (`src/import_external.py`, manual capture only) from consumer ChatGPT/Gemini/Claude and teacher tools (Diffit, MagicSchool, Khanmigo), after reading each tool's terms.
- Label about 30 per tool and use PPI with the checker as predictor for the rest (already in the pipeline).
- This answers the most likely question: "would frontier rewriters also fail?"

### 3.3 Teacher-review study (human factors; 3–6 weeks, needs exempt determination)
- Teachers judge a mix of rewrites with and without the checker's badge. Measure their accuracy, time, and automation bias (does PASS reduce scrutiny?). Compare routing (teacher or checker decides) with AI-assisted review, which the radiology evidence favours routing over (Agarwal et al. 2023); cap flags per session against alert fatigue (Ancker et al. 2017).
- Replaces the cascade's "teacher = oracle" assumption with a measured number.

### 3.4 Rubric v1.3, and settling the "If…" rule with evidence rather than a vote
- **Dense labels on the contested items:** about 100 "If…" and other borderline rewrites, each labelled by 5–10 people (teachers if possible), ChaosNLI-style (§7.3). Report the label distribution; train the checker on soft labels.
- **Behavioural tests of the rule:** a question-answering invariance check (Agrawal & Carpuat 2024) and simulated-student difficulty with IRT (Acquaye et al. 2026) on original vs "If…"-restated versions. If difficulty and comprehension don't move, the rule is an assessment convention, not a task change, and the report should say so.
- Split the label into **task changed** (answer or reasoning demand changes) and **assessment standard** (condition restated, solvability unchanged), so both readings are first-class rather than a sensitivity analysis.
- Fix the solvability contradiction; add math-vocabulary and notation rules for harder math (§5).

## 4. Methods menu

### 4.1 Statistics
- **Active labelling for PPI:** choose which items humans label to minimise the variance of the unsafe-rate estimate (Zrnic & Candès 2024), with stratified PPI by rewriter × dataset (Fisch et al. 2024); cuts the cost of §3.1–3.2.
- **Difficulty shift instead of solver accuracy:** replace the 1B–3B solve test with simulated-student IRT (Acquaye et al. 2026), which recovers real NAEP difficulty; report each rewrite's shift in item difficulty.
- **Anytime-valid monitoring:** a district watching a vendor tool over time, with confidence sequences / e-values that stay valid under continuous peeking; turns the audit into an ongoing process.
- **Weighted conformal under shift:** already coded; run it on new datasets and rewriters.
- **Hierarchical / IRT-style model of failures:** P(unsafe) from rewriter × prompt × problem "fragility" (If-clauses, steps, relational cues), with partial pooling; tells which problems need human review regardless of tool.
- **Disagreement as signal:** soft labels or a joint latent-class model over both annotators and all judges, instead of forcing one adjudicated label on contested items.

### 4.2 Game theory
- **Position:** Kim, Choo, Neoh & Tambe (2026) frame AI auditing as a Stackelberg security game; audit games (Blocki et al. 2013) add sanctions; inspection games (Avenhaus et al. 2002) treat inspection as a test against a strategic inspectee. Our contribution would be the measured detection rates feeding the game.
- **Inspection game tied to measured checker quality:** a vendor chooses care (careful vs one-line prompting) at a cost; the district audits with probability p and detects with the checker's recall (rules 25/69, learned 55/69, Sol + rubric 67/69). Solve for the audit rate and penalty that make care the vendor's best response. This connects checker quality to audit budget, which is what the current game lacks.
- **Strategic classification:** rewriters optimising to pass the checker (the red team) as a Stackelberg game; train the checker to be robust to that best response.
- **Robust Stackelberg with uncertainty sets** from the labelled rates (the "robust" variant already wins at upper bounds; make it the default).

### 4.3 Bandits and policy
- **Safety-constrained contextual bandit:** choose the adaptation per problem to maximise usefulness subject to an unsafe-rate budget, with the checker as a cost signal; action set includes the "If…"-fixed prompt and the non-AI splitter. Use a conservative-bandit constraint, "never worse than the original item" (Kazerouni et al. 2017; Thomas et al. 2019), and log propensities so bandit-collected data stays usable for PPI and CRC (Rafferty et al. 2019).
- **Expectations:** large-scale OPE in education found personalisation helped on few actions (Schmucker et al. 2025), consistent with our offline policy not beating the splitter.
- **Live pilot** with teacher thumbs feedback (the demo already logs it) once a deployment and human-subjects approval exist; until then, replay simulation only.

### 4.4 Checker and generator
- **Fine-tuned cross-encoder checker** on (original, rewrite) pairs, with **synthetic positives by construction**: inject computed intermediate values, operation words or condition restatements programmatically, so leak labels are known without annotation.
- **Safe-by-construction rewriting:** the rewriter outputs edits from the rubric's allowed list (split sentence, simplify non-math word, one fact per line); a deterministic engine applies them. Compare usefulness against free rewriting.
- **Symbolic equivalence check:** turn both versions into equation systems and compare solution sets with a CAS, upgrading the program check.

## 5. Datasets and harder math
- **Harder math:** multi-step algebra and word problems beyond arithmetic, where accommodations must keep math vocabulary and notation.
- **Figures:** alt-text for math diagrams that describes without giving away the answer, a large accessibility need for blind and low-vision students.
- **Known-change controls:** MATH-Perturb's simple vs hard perturbations, GSM-Plus perturbation types and UMWP's missing-condition items give rewrites whose task change is known in advance, so judge and checker sensitivity can be measured without new labels. GSM-IC adds irrelevant context for relevance-hint leaks. GSM-Symbolic's no-derivatives licence probably rules it out.
- **Multilingual:** translation plus simplification for English learners (the `translate_plain_v1` prompt exists).
- **Real assessment items:** publicly released state or national test items, if their terms allow, for ecological validity.
- Citations and licence notes: §7.

## 6. Longer term
- **Student study (differential boost):** an accommodation is valid if it helps students who need it more than students who don't; the design is in `STUDENT_STUDY.md`, and it needs IRB and a school partner.
- **Teacher add-on** with assessment and practice modes (practice mode can authorise hints; `hint_levels_v1` exists).
- **Policy:** a procurement checklist for districts evaluating AI accommodation tools.

## 7. Related work and datasets

Found and checked by a web literature scan on 2026-11-29 (title, authors, year, venue, link); **[partial]** marks items whose details were only partly confirmed. **Novelty:** the scan found no published work that audits AI accessibility rewrites of math items for leaked steps or changed conditions. The nearest are Carnegie Learning's LLM rewrites and LLM readability studies.

### 7.1 Directly related
- Abedi & Lord (2001), *The Language Factor in Mathematics Tests*, Applied Measurement in Education 14(3) — https://doi.org/10.1207/s15324818ame1403_2 — the founding "simplify language, keep the math" definition; map rubric v1.3 onto it.
- Sireci, Scarpati & Li (2005), *Test Accommodations for Students With Disabilities: An Analysis of the Interaction Hypothesis*, Review of Educational Research 75(4) — https://doi.org/10.3102/00346543075004457 — the differential-boost criterion; turns "easier for everyone" into a formal modification test (§6).
- Patel et al. (2023), *Improving mathematics assessment readability: Do large language models help?*, JCAL 39(3) — https://doi.org/10.1111/jcal.12776 — filtered GPT-3 simplifications by similarity and readability; a baseline the checker should beat.
- Almoubayyed et al. (2023), *Rewriting Math Word Problems to Improve Learning Outcomes for Emerging Readers*, AIED 2023 — https://doi.org/10.1007/978-3-031-36336-8_30 **[partial]** — randomized field trial (12,374 learners): rewritten problems helped emerging readers.
- Norberg et al. (2023), *Rewriting Math Word Problems with Large Language Models*, CEUR Vol-3487 — https://ceur-ws.org/Vol-3487/paper11.pdf; and Norberg et al. (2025), *Rewriting Content with GPT-4 to Support Emerging Readers in Adaptive Mathematics Software*, IJAIED 35(2) — https://doi.org/10.1007/s40593-024-00420-2 — code-encoded math components as an invariance check; compare with our program check.
- Agrawal & Carpuat (2024), *Do Text Simplification Systems Preserve Meaning? A Human Evaluation via Reading Comprehension*, TACL — https://arxiv.org/abs/2312.10126 — question-answering invariance check; fits the "If…" condition errors.
- Context: Center for Democracy & Technology (Oct 2025) on AI-written IEPs — https://cdt.org/insights/from-personalized-to-programmed-the-use-of-generative-ai-to-develop-individualized-education-programs-for-students-with-disabilities/ (57% of teachers used AI for IEP/504 plans in 2024–25; a citation for the motivation's "teachers now use AI"); Georgetown Law tech institute IEP mini-report (2025) **[partial]**; Lin, Han & Qiu (2025), CHI EA — https://doi.org/10.1145/3706599.3719972.

### 7.2 Datasets (check each licence before use)
- MATH — Hendrycks et al. (2021), NeurIPS — https://arxiv.org/abs/2103.03874 (MIT on the HF card); MATH-500 subset.
- MATH-Perturb — Huang, Wang et al. (2025), ICML — https://arxiv.org/abs/2502.06453 — "simple" vs "hard" perturbations ≈ accommodation vs modification controls.
- GSM-Plus — Li et al. (2024), ACL — https://hf.co/datasets/qintongli/GSM-Plus (CC BY-SA 4.0) — known task changes for judge sensitivity.
- GSM-Symbolic — Mirzadeh et al. (2025), ICLR — https://hf.co/datasets/apple/GSM-Symbolic — **CC BY-NC-ND 4.0: no-derivatives may bar publishing rewrites.**
- GSM-IC — Shi et al. (2023), ICML — https://github.com/google-research-datasets/GSM-IC; SVAMP — Patel, Bhattamishra & Goyal (2021), NAACL — https://aclanthology.org/2021.naacl-main.168.
- UMWP (unanswerable problems) — Sun et al. (2024), LREC-COLING — https://aclanthology.org/2024.lrec-main.196 — "missing key information" items test whether conditions survive.
- MGSM — Shi, Suzgun et al. (2022) — https://arxiv.org/abs/2210.03057 (CC BY-SA 4.0) — multilingual / English-learner extension.
- Levelled texts for the readability axis: OneStopEnglish (Vajjala & Lučić 2018, BEA) — https://aclanthology.org/W18-0535/; CLEAR corpus (Crossley et al. 2023, Behavior Research Methods) — https://doi.org/10.3758/s13428-022-01802-x.
- Student data: Eedi / NeurIPS 2020 Education Challenge — https://arxiv.org/abs/2007.12061 **[partial]** (CC BY-NC-ND 4.0).
- Simulated students for difficulty: Acquaye, Huang, Carpuat & Rudinger (2026), *Take Out Your Calculators*, Findings of ACL 2026 — https://aclanthology.org/2026.findings-acl.1807/ — LLM-simulated classrooms + IRT recover NAEP item difficulty (r up to 0.82), with weaker models predicting better; a principled successor to our 1B–3B solve test.

### 7.3 Judges, holdouts and disagreement
- Shankar et al. (2024), *Who Validates the Validators?*, UIST — https://doi.org/10.1145/3654777.3676450 — criteria drift; version the rubric.
- Dwork et al. (2015), *The reusable holdout*, Science — https://cis.upenn.edu/~aaroth/reusable.html — why §3.1's locked holdout matters.
- Dietz et al. (2025), *LLM-Evaluation Tropes*, ICTIR — https://arxiv.org/abs/2504.19076 — circularity checklist.
- Bavaresco et al. (2025), *LLMs instead of Human Judges?* (JUDGE-BENCH), ACL — https://arxiv.org/abs/2406.18403.
- Kim et al. (2024), *Prometheus*, ICLR — https://arxiv.org/abs/2310.08491; Hashemi et al. (2024), *LLM-Rubric*, ACL — https://aclanthology.org/2024.acl-long.745 — per-annotator calibration.
- Uma et al. (2021), *Learning from Disagreement: A Survey*, JAIR — https://doi.org/10.1613/jair.1.12752; Plank (2022), EMNLP — https://aclanthology.org/2022.emnlp-main.731; Nie, Zhou & Bansal (2020), ChaosNLI, EMNLP — https://aclanthology.org/2020.emnlp-main.734 — dense labels on contested items, soft-label training.

### 7.4 Statistics
- Angelopoulos et al. (2024), *Conformal Risk Control*, ICLR — https://arxiv.org/abs/2208.02814; Angelopoulos et al., *Learn then Test* — https://arxiv.org/abs/2110.01052 **[partial: journal version]**.
- Jung, Brahman & Choi (2025), *Trust or Escalate*, ICLR — https://arxiv.org/abs/2407.18370 — guaranteed judge–human agreement with a cheap-to-strong cascade; the closest baseline to our cascade.
- Gui, Jin & Ren (2024), *Conformal Alignment*, NeurIPS — https://arxiv.org/abs/2405.10301 — FDR-controlled selection of outputs that can skip review.
- Angelopoulos et al. (2023), *Prediction-powered inference*, Science — https://doi.org/10.1126/science.adi6000; PPI++ — https://arxiv.org/abs/2311.01453; Fisch et al. (2024), *Stratified PPI*, NeurIPS — https://arxiv.org/abs/2406.04291.
- Zrnic & Candès (2024), *Active Statistical Inference* — https://arxiv.org/abs/2403.03208; Gligorić et al. (2025), NAACL — https://arxiv.org/abs/2408.15204 — choose which items humans label.
- Xu, Karampatziakis & Mineiro (2024), *Active, anytime-valid risk controlling prediction sets*, NeurIPS — https://arxiv.org/abs/2406.10490; Chugg et al. (2023), *Auditing Fairness by Betting*, NeurIPS — https://arxiv.org/abs/2305.17570; Waudby-Smith & Ramdas (2024), JRSS-B — https://arxiv.org/abs/2010.09686 — continuous vendor monitoring.

### 7.5 Game theory
- Blocki et al. (2013), *Audit Games*, IJCAI — https://arxiv.org/abs/1303.0356 — punishment parameter for vendor sanctions.
- Yan et al. (2019), *Database Audit Workload Prioritization via Game Theory*, ACM TOPS — https://arxiv.org/abs/1801.07215 **[partial]** — the same structure as a flagged-rewrite queue.
- Avenhaus, von Stengel & Zamir (2002), *Inspection Games*, Handbook of Game Theory vol. 3 — https://ideas.repec.org/h/eee/gamchp/3-51.html — inspection as a test against a strategic inspectee (§4.2).
- Pita et al. (2010), *Robust solutions to Stackelberg games*, AIJ — https://doi.org/10.1016/j.artint.2010.07.002; Kiekintveld, Islam & Kreinovich (2013), *Security Games with Interval Uncertainty*, AAMAS — use PPI/CRC intervals as the uncertainty sets.
- Blum, Haghtalab & Procaccia (2014), *Learning Optimal Commitment to Overcome Insecurity*, NeurIPS.
- Kim, Choo, Neoh & Tambe (2026), *Incentive-Aware AI Safety via Strategic Resource Allocation: A Stackelberg Security Games Perspective*, AAMAS 2026 Blue Sky — https://arxiv.org/abs/2602.07259 — the most recent framing of AI auditing as a security game; position §4.2 against it.

### 7.6 Bandits and policy in education
- Cai et al. (2021), *Bandit algorithms to personalize educational chatbots*, Machine Learning 110 — https://doi.org/10.1007/s10994-021-05983-y.
- Schmucker et al. (2025), *Learning to Optimize Feedback for One Million Students* — https://arxiv.org/abs/2508.00270 — OPE at scale; personalisation helped on few actions.
- Mandel et al. (2014), *Offline policy evaluation across representations*, AAMAS.
- Rafferty, Ying & Williams (2019), JEDM 11(1) — bandit allocation inflates false positives; log propensities.
- Dudík, Langford & Li (2011), *Doubly Robust Policy Evaluation and Learning*, ICML — https://arxiv.org/abs/1103.4601.
- Kazerouni et al. (2017), *Conservative Contextual Linear Bandits*, NeurIPS — https://arxiv.org/abs/1611.06426; Thomas et al. (2019), *Preventing undesirable behavior of intelligent machines*, Science — https://doi.org/10.1126/science.aag3311 — the "never worse than the original item" constraint for §4.3.

### 7.7 Human factors (for §3.3)
- Goddard, Roudsari & Wyatt (2012), *Automation bias: a systematic review*, JAMIA — https://doi.org/10.1136/amiajnl-2011-000089.
- Ancker et al. (2017), alert fatigue, BMC Med Inform Decis Mak — https://doi.org/10.1186/s12911-017-0430-8 — cap and de-duplicate flags.
- Buçinca, Malaya & Gajos (2021), *To Trust or to Think*, CSCW — https://arxiv.org/abs/2102.09692; Bansal et al. (2021), CHI — https://doi.org/10.1145/3411764.3445717.
- Vaccaro, Almaatouq & Malone (2024), Nature Human Behaviour 8 — https://pmc.ncbi.nlm.nih.gov/articles/PMC11659167/ — human–AI teams often underperform the better of the two.
- Agarwal et al. (2023), NBER w31422 — https://www.nber.org/papers/w31422 — routing beats AI-assisted humans.
- Goulas, Megalokonomou & Sotirakopoulos (2026), PNAS Nexus **[partial]** — teachers corrected AI-labelled grades asymmetrically; test whether "safe" and "unsafe" flags are treated differently.

## 8. Decisions for the owner
1. Harvard vs Brown attribution (README vs poster).
2. Who labels the held-out 310: a non-author teacher (best) or the second author blind to condition.
3. Budget for §3.1 paid judges (about $4.60, or $1.25 for Sol alone) and §3.2 tool collection.
4. Whether to pursue a paper and which venue.
