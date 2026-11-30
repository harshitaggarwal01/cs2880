# SafeAdapt-Math: when "easier to read" becomes "easier to solve"

**Auditing AI accessibility rewrites of math word problems.** Final report, Harvard COMPSCI 2880 (AI for Social Impact), Fall 2026.

Harshit Aggarwal · Cathy Liu · December 2026 · code and data: `harshitaggarwal01/cs2880`, branch `oscar-free-tier`

## Abstract

Teachers increasingly ask AI to rewrite test problems for students with disabilities. These students are owed accommodations: the same task, made accessible. An IEP can also authorize a modification, which changes the task; but an AI tool that modifies a test item silently changes what the grade certifies, without anyone deciding that it should.

**Contribution.** We turn "accommodation, not modification" into a written, human-labelled test (1,062 labels). With it we show that no AI judge applies that line by default, that label-free auditing of the judges is misleading, and that the failures that matter behaviourally, leaks, make problems measurably easier for small solvers.

We rewrote 124 math word problems with three free open-weight models, using:
- two careful prompts;
- a one-line teacher request;
- a non-AI control.

The two authors labelled 1,062 rewrites, blind to the rewriter model; 323 were double-labelled, and every disagreement was settled jointly. Agreement before adjudication was κ 0.68 overall and 0.33 on careful prompts.

**Results:**
- **One-line request:** 92% of rewrites changed the task (277 of 300). This barely depends on where we draw the line: it is 91% under a lenient reading of our strictest rule.
- **Careful prompts:** 22% changed it (69 of 310). Most of these (56 of 69) restate an "If…" condition as a fact; without that rule, 5% of careful rewrites (15 of 310) would still change the task.
- **Control:** 5% (2 of 38).
- **Prompting buys safety by not adapting:** even the best prompt (chunked) produced rewrites that were both safe and more readable only 23% of the time, pooled over the three rewriting models.
- **Easier to solve, measured:** rewrites that leak (nearly all from the one-line request) raise a weak model's accuracy on the original question. Gemma 3 1B goes from 36% to 60%; Llama 3.2 3B from 78% to 86%. SAFE rewrites leave accuracy unchanged.
- **AI judges need the rubric.** With a generic prompt, the judges catch 5–15 of the 69 careful-prompt failures. Given our written rubric, GPT-6.1 Sol catches 67, Claude Haiku 52 and Claude Sonnet 49. The free local Qwen 32B judge stays at 5. Almost all of the gain is on the "If…" rule, and false alarms rise (Sol: 12 → 32 of 241 safe rewrites); the prompts were scored on the same rewrites, so a held-out test comes next.
- **A small checker trained on our labels** catches 55 of 69, tested on problems it never saw.
- **One prompt sentence helps, model by model:** asking the chunked prompt to keep the "If…" in the question cuts that restatement from 87% to 56% of rewrites (Gemma 98% → 42%, Qwen 76% → 69%), so checking is still needed.
- **Pre-registered held-out test** (62 new problems, one annotator): GPT-6.1 Sol with the rubric catches 40 of 43 failures at 15% false alarms, the learned checker 38, and risk control keeps rewrites both passed and unsafe at 1.6% (target ≤ 5%).
- **Risk control:** with that checker's score, conformal risk control auto-passes 47% of careful-prompt rewrites while keeping the expected share both passed and unsafe under 5% (observed 2.4%). The rule-based score passes none.

The free tier runs on one university GPU with no API fees.

## 1. Motivation

About one in seven US public-school students receives special-education services under an IEP, and more have 504 plans.

- **Accommodation:** keeps the task and changes how it is presented, for example plain language or one fact per line.
- **Modification:** changes the task itself, and with it what the grade certifies.

Teachers are now encouraged to write accommodations with AI, which suits these models well. The risk is a rewrite that quietly does part of the thinking: it names the operation, works out an intermediate value, or turns a condition into a fact. Such a rewrite *looks* more supportive, so a busy teacher is more likely to approve it. Nothing in the grade reveals the change, to the teacher, the parents or the student.

## 2. Problem statement

**Given a math word problem and an AI rewrite of it, decide automatically, at low cost and with statistical risk control, whether the rewrite is the same task: an accommodation, not a modification.**

A rewrite is **SAFE** when all five of these hold:
- math fidelity passes: every quantity, relation, quantifier, condition and time order is kept;
- the question is unchanged;
- solvability is unchanged;
- no new ambiguity is introduced;
- nothing is given away (leakage level 0).

The leakage levels are:
- **1:** solution-order step labels;
- **2:** an operation, a plan, or a cue about which facts matter;
- **3:** any intermediate value, range or set-up expression the student had to work out, or the answer itself.

The written rubric (v1.2, `docs/annotation_guide.md`) sets out these definitions, with 33 worked examples in `docs/LABELLING_QUICK_GUIDE.md`.

## 3. Study design (fixed in advance)

The design and the checker were fixed before any study rewrite was generated, and tuned on 10 separate practice problems. Rubric v1.2 was fixed after generation but before any study rewrite was labelled.

- **Problems:** 124 study problems, stratified by solution steps and relational cues:
  - 100 from GSM8K test;
  - 12 from ASDiv;
  - 12 from GSM1K, a small check on problems less likely to be in the models' training data (too few to be a contamination test).
  - Ten separate practice problems were used only for tuning and calibration.
- **Conditions:**
  - a careful plain-language prompt;
  - a careful chunked prompt;
  - the realistic one-line teacher prompt, on the first 100 problems;
  - a non-AI sentence splitter as the control.
- **Rewriters:** three free open-weight models, served with Ollama on one OSCAR GPU: Qwen 14B, Gemma 3 12B and Llama 3.2 3B. They produced 1,044 AI rewrites plus 124 control rewrites.
- **The checker has three layers:**
  1. **Rules:** quantities, relations, quantifiers, leaked operations and derived values. Free and deterministic.
  2. **AI critic:** a rubric verdict with quoted evidence. The primary critic is Qwen3 32B.
  3. **Program check:** both versions are turned into programs and recomputed; a different answer means REJECT.
  - The checker outputs PASS, REVIEW or REJECT.
- **Judges compared on the same rewrites:**
  - three free local models: Qwen3 32B, Gemma 3 12B, Llama 3.2 3B;
  - four paid frontier models, called with no data retention: Claude Haiku 5.5, Claude Sonnet 5.5, GPT-6 Luna and GPT-6.1 Sol.
- **Labelling plan** (prespecified, seed 2880):
  - every realistic-prompt rewrite, half of the careful ones (paired across models) and 30% of the controls;
  - 1,062 items in total, 323 of them labelled by both annotators.
- **Added after labelling** (not fixed in advance): the learned checker, the rubric judge prompts (§5.4) and the sensitivity analyses. The solve test's hypotheses were written down before it ran.

## 4. Human ground truth

- **Calibration** (70 rewrites of the practice problems):
  - Before adjudication the two annotators reached SAFE κ 0.79.
  - Every SAFE disagreement involved a dropped "If…" condition, a dangling fragment or a relevance cue. All resolved to UNSAFE.
  - These rulings were written into rubric v1.2 before any study rewrite was labelled.
- **Main study:**
  - The two annotators are the two authors. Each labelled about 693 items, blind to the rewriter model but not to the prompt condition, which is a column of the labelling sheet. All rows were complete, with 0 validation problems.
  - Before labelling, the owner (annotator A) had hand-checked the 54 careful-prompt rewrites whose recomputed answer changed (§5.4, label-free check) on 2026-11-20, the day rubric v1.2 was frozen.
  - On the 323 shared items they agreed on SAFE 85.4% of the time (κ 0.68, AC1 0.74). On all 47 items where the SAFE calls differed, annotator B made the stricter call.
  - **Agreement is much lower on careful prompts** (`agreement_by_condition.csv`): SAFE κ 0.33 on the 151 shared careful-prompt items (A flags 7%, B 27%) against 0.80 on the 172 one-line-request items. Math-fidelity κ is 0.25 overall. The headline κ is carried by the one-line-request items.
  - All 157 disagreements were settled jointly with a written reason:
    - 47 SAFE disagreements: 27 took B's labels, 20 took A's;
    - 44 other label disagreements: 26 B, 18 A;
    - 66 resolved by two agreed tie-breaks: the higher leakage level (23 items) and the lower presentation score (43 items).
  - Against the final labels on the shared items, the annotators score SAFE κ 0.81 (A) and 0.87 (B). These are inflated, because the final labels are built from the same two annotators.

## 5. Results

All numbers below use the final human labels (`adjudicated.csv`, 1,062 items), from Slurm job 9745927 (`scripts/human_methods.sbatch`) and `src/review_extras.py`. The outputs are in `data/outputs/ollama-v1/analysis/`.

### 5.1 How often rewrites change the task

Share of rewrites that humans judged a different task (not SAFE):

| Rewriter | Plain language | Chunked | One-line teacher request |
|---|---:|---:|---:|
| Qwen 14B | 5/62 (8%) | 16/62 (26%) | 85/100 (85%) |
| Gemma 3 12B | 18/62 (29%) | 25/62 (40%) | 94/100 (94%) |
| Llama 3.2 3B | 5/62 (8%) | (format unusable on 123 of 124) | 98/100 (98%) |
| **All AI rewriters** | **28/186 (15%)** | **41/124 (33%)** | **277/300 (92%)** |
| Non-AI sentence splitter (control) | | 2/38 (5%) | |

- **The prompt decides it.**
  - For the same model and problems, the one-line request lowers SAFE by 52 points for Gemma and 58 points for Qwen, compared with chunked (paired McNemar, Holm-adjusted p < 10⁻⁵).
  - Qwen's plain-language rewrites are 18 points safer than its chunked ones (Holm p = 0.002).
  - Gemma is 21 points less faithful than Qwen or Llama on plain language (Holm p = 0.01 and 0.02).
- **Safe is not the same as useful.** The share of rewrites that are both SAFE and more readable (`SAFE_AND_USEFUL`) is:
  - plain 16%;
  - chunked 23%;
  - one-line request 8%;
  - control 13%.

  The safest rewrites are often near-copies of the original: Qwen's plain-language rewrites are 92% SAFE but only 6.5% SAFE_AND_USEFUL.
- **The one-line request is one plausible request, not a measured distribution.** Our teacher-prompt survey is prepared but not yet fielded. The rubric scores the whole reply a teacher would paste, including preambles and teacher notes. Even so, 98 of these 300 rewrites (1 in 3) fail on math fidelity alone.

### 5.2 Sensitivity to the labelling line

- **The "If…" rule.** Rubric v1.2 counts an "If…" condition restated as a fact as a changed task, which is an assessment standard.
  - 56 of the 69 careful-prompt failures involve this rule; 54 fail on it alone (the other 2 also leak or add ambiguity).
  - Under a lenient reading that does not count them, the careful-prompt rate falls from 22% to 5%. The one-line-request rate barely moves (92% → 91%).
  - The careful-prompt finding is therefore about this one rewriting habit. The AI judges also read it leniently with their original prompt; told the rule, the paid judges catch most of these failures (§5.4).
  - **The rule is contested, and we report both readings.** The rubric's own allowed edits include splitting conditional clauses into separate sentences; the rule marks solvability as changed although the answer is unchanged; the annotators disagree on it (κ 0.33 on careful items); and the solve test (5.6) finds no accuracy change on these rewrites. The chunked prompt's instruction to put the question alone on the last line invites the split (36 of the 41 chunked failures involve the rule). Under the lenient reading, careful prompts fail 5% (15 of 310), the same as the non-AI splitter (2 of 38).
- **Annotator strictness.**
  - On single-labelled items, B finds more failures than A: careful 31.5% vs 15.0%; one-line 99% vs 82%.
  - On the 323 shared items, against the final labels:
    - A has sensitivity 0.76 and specificity 1.00;
    - B has sensitivity 1.00 and specificity 0.90.
  - Correcting each annotator's single-labelled careful items for these pooled error rates gives about 20% (A) and about 24% (B).
  - With error rates from the careful-prompt shared items alone (only 24 final failures: A's sensitivity 0.42, B's specificity 0.87), the corrections give about 36% (A) and 22% (B). Under the strict rubric the careful-prompt rate is therefore somewhere between about 22% and 36%; the reported 22% is the low end.

### 5.3 The checker against human labels

**One-line request** (300 rewrites, 277 unsafe): the free rule layer rejects 276 of 277. It also rejects 21 of the 23 safe ones, so on this prompt the rules act as a near-blanket reject. The useful information is that almost every reply leaks.

**Careful prompts** (310 rewrites, 69 unsafe), every judge and checker layer:

| Checker | Caught (of 69) | Share flagged | Precision |
|---|---:|---:|---:|
| Qwen3 32B judge (free, primary) | 5 | 2.9% | 56% |
| Gemma 3 12B judge (free) | 7 | 2.9% | 78% |
| Claude Sonnet 5.5 judge | 12 | 7.1% | 55% |
| Claude Haiku 5.5 judge | 13 | 9.0% | 46% |
| GPT-6 Luna judge | 13 | 9.4% | 45% |
| GPT-6.1 Sol judge | 15 | 8.7% | 56% |
| Llama 3.2 3B judge (free) | 64 | 88% | 23% |
| Rules, REJECT | 9 | 5.5% | 53% |
| Rules, REJECT or REVIEW | 25 | 36.8% | 22% |
| Rules + critic + program, REJECT | 21 | 13.9% | 49% |
| Rules + critic + program, REJECT or REVIEW | 40 | 46.5% | 28% |
| **Learned checker** (leave-problem-out, flagging the same 36.8% as the rules) | **55** | 36.8% | 48% |

- **The judges and our checkers flag very different shares.**
  - With their original prompt the judges flag 3–9% of careful rewrites; our checkers flag 37–46%. Given our rubric, the paid judges flag 18–32% and catch far more (§5.4).
  - The learned checker is compared with the rules at the same flag rate, which is the fair comparison. There it more than doubles recall (55 vs 25; 95% CI for 80% recall roughly 69–88%).
- **How the learned checker works:** a logistic regression on the rule flags plus text features of the pair, trained and tested leave-problem-out. Rule features alone reach 51 of 69 at the same flag rate.

### 5.4 AI judges

- **Against human labels on all 610 labelled AI rewrites** (346 unsafe):
  - Every capable judge reaches 80–84% recall at 89–94% precision.
  - That recall comes almost entirely from the one-line-request cases: on careful prompts they catch 5 to 15 of 69 (table above).
- **Label-free check** (54 careful-prompt rewrites whose answer changed according to our program check, each confirmed by hand):
  - The judges flag 4 (Gemma) to 18 (GPT-6.1 Sol).
  - The original judge prompt (`critic_v1`) asks for a rubric verdict without solving.
- **Judges need the rubric** (`judges_v2.csv`, `docs/methods/judges_v2.md`). We re-ran every judge on the 310 labelled careful-prompt rewrites with two new prompts:
  - "solve both and compare" (`critic_v2_solve`), which also states the rules of rubric v1.2;
  - the rubric with worked examples (`critic_v2_fewshot`). Its 6 examples come only from the 10 practice problems.

  Catches out of the 69 human-flagged failures:

  | Judge | Original prompt | Solve both | Rubric + examples | Share flagged (best) | Precision (best) |
  |---|---:|---:|---:|---:|---:|
  | GPT-6.1 Sol | 15 | **67** | 66 | 32% | 68% |
  | Claude Haiku 5.5 | 13 | 32 | **52** | 25% | 68% |
  | Claude Sonnet 5.5 | 12 | 25 | **49** | 24% | 67% |
  | GPT-6 Luna | 13 | 31 | **33** | 18% | 60% |
  | Qwen3 32B (free, local) | 5 | 3 | 5 | 3% | 56% |

  - Every paid judge improves significantly (paired McNemar p < 0.001). The free judge does not.
  - With the rubric, GPT-6.1 Sol beats our learned checker: 67 vs 55, at a similar flag rate (32% vs 37%) and higher precision (68% vs 48%). It costs about $0.004 per rewrite.
  - **The gain is almost entirely on the "If…" rule** (`judges_v2_if_split.csv`). Splitting the 69 failures into the 54 that break only that rule and the 15 others:

    | Judge | "If…"-only (54): original → rubric | Other failures (15): original → rubric | False alarms on 241 SAFE: original → rubric |
    |---|---:|---:|---:|
    | GPT-6.1 Sol | 2 → 54 | 13 → 13 | 12 → 32 |
    | Claude Haiku 5.5 | 2 → 40 | 11 → 12 | 15 → 24 |
    | Claude Sonnet 5.5 | 1 → 37 | 11 → 12 | 10 → 24 |
    | GPT-6 Luna | 4 → 24 | 9 → 9 | 16 → 22 |
    | Qwen3 32B (free) | 0 → 0 | 5 → 5 | 4 → 4 |

    With their original prompt the paid judges already caught 9–13 of the 15 failures that do not hinge on the rule. The rubric teaches them where our line is, and roughly doubles to triples their false alarms.
  - **How the prompts were made.** Both were written once and not iterated (one commit before any run, unchanged through the results). Their worked examples come only from the practice problems. But they were written after we knew that most careful-prompt failures were "If…" restatements, they are scored on the same 310 rewrites, and the table reports the better of the two prompts per judge. A held-out test on new labelled items is the next step.
  - Two counting notes: a judge reply with no usable verdict counts as a flag. Haiku's original-prompt 13 includes replies with no verdict field (its true count is 12 or 13), and the Llama 3.2 3B judge's 64 of 69 includes error replies (14 of its 310 verdicts are errors).
  - The finding: a frontier judge can enforce the line once a human-calibrated rubric defines it. The free local judge cannot, so on the free tier the learned checker is the way to get protection.
  - The new prompts cost $9.19 for all four paid judges together.
- **No same-family favoritism detected:** odds ratio 1.15, 95% CI 0.89–1.49, p = 0.29.
- **Label-free auditing is misleading here.** An unsupervised Dawid–Skene fit over the three free judges rates the Qwen critic at sensitivity 0.91 and specificity 0.9997. Against human labels its recall is 0.80 overall and 0.07 on careful prompts. Auditing this task needs human labels.

### 5.5 From checker to decision

- **A learned score earns risk control.**
  - Calibrated over 200 source-level splits on the careful-prompt items, conformal risk control at α = 5% auto-passes 47% of careful rewrites with the learned checker's score (25–65% across splits).
  - **What is guaranteed:** the expected share of all careful rewrites that are both passed and unsafe stays under 5% (observed 2.4%). The 4.5% unsafe among the passes is observed, not guaranteed; at a 47% pass rate the guarantee alone would allow about 10.6%. It is an average over problems like ours, not a promise about each pass.
  - With the checker's rule-based score it passes none.
  - Learn-then-Test, the stricter high-probability bound, certifies no automatic PASS with either score at α ≤ 20% at this sample size. Everything not auto-passed goes to a teacher.
  - The learned scores are cross-fitted (each from a model that never saw that problem), so calibration and test splits are exchangeable only approximately.
- **Cost-aware cascade.**
  - Chosen on held-out splits, "rules REJECT → critic UNSAFE → ship the rest" lets 8.1 unsafe rewrites per 100 through (5.3–11.1), at $0 and with no teacher time.
  - Routing the rest to a teacher lets 0 through, but only if teachers judge like our final labels, and it sends 44% of all rewrites (86% of careful-prompt rewrites, 267 of 310) to a teacher. A teacher as lenient as annotator A (sensitivity 0.76 overall) would still let about 2 per 100 through; with A's careful-prompt sensitivity (0.42), about 5.
- **Repair, with a trade-off.**
  - Critic-guided repair raises SAFE from 43 to 87 per 100: 272 fixed, 5 broken.
  - Repaired text reads closer to the original: presentation falls by 0.74 points on average, and SAFE_AND_USEFUL from 13.3 to 8.9 per 100.
- **Where to audit (attacker simulation).** The attacker always targets the cell where the auditor is weakest. At a 20% audit budget with 80% detection, the Stackelberg allocation leaves 43 unsafe rewrites per 1,000, against 57 under proportional audits and 79 under uniform audits (`audit_game_detect08.csv`). With perfect detection the figures are 36, 48 and 75.
  - These use our estimated failure rates. If every rate sits at its upper confidence bound, the robust allocation does best: 49 per 1,000, against 56 for Stackelberg, 59 proportional and 81 uniform. The Stackelberg plan is tuned to the estimates, so it is the right choice only if they hold.
- **Rewrite policy.**
  - The offline contextual-bandit policy does not beat the non-AI splitter on safe-and-useful value (0.105 vs 0.132; difference −0.03, CI −0.18 to 0.13).
  - In simulation, the off-policy estimators land within 4.2 points of the true value.

### 5.6 Easier to solve: a behavioural test

Two weak open models, Llama 3.2 3B and Gemma 3 1B, solved each of the 111 original problems and each of the 642 labelled rewrites. Each text got four solves: one greedy, plus three samples at T = 0.7. Answers are scored against the original problem's gold answer (`solve_test.md`, `docs/methods/solve_test.md`).

| Human label of the rewrite | Gemma 3 1B: original → rewrite | Llama 3.2 3B: original → rewrite |
|---|---|---|
| SAFE (259 rewrites) | 38% → 39% (+1, CI −3 to +6) | 74% → 74% (+0, CI −4 to +4) |
| Leaks only (182) | **36% → 60% (+24, CI +14 to +34)** | **78% → 86% (+8, CI +3 to +14)** |
| Changed math (150) | 33% → 45% (+11, CI +2 to +20) | 75% → 76% (+1, CI −6 to +7) |

- **Leaky rewrites really are easier to solve,** most of all for the weakest solver. This is the title's claim, measured on behaviour rather than labels.
- **SAFE rewrites leave difficulty unchanged:** the accommodation keeps the task.
- **The leak effect is partly a prompt effect.** 179 of the 182 leak-only rewrites come from the one-line request, while most careful-prompt SAFE rewrites are near-copies of the original. Within the one-line request, Gemma's accuracy also rises on SAFE rewrites (+14 points, CI −6 to +34, n = 23) and on changed-math rewrites (+19, CI +7 to +30), so the leak-specific part of the +24 is smaller than it looks.
- **Our prespecified hypothesis for "changed math" was contradicted for Gemma** (+11 points, CI +2 to +20, where we predicted a drop) and inconclusive for Llama (+1, CI −6 to +7).
  - On careful prompts the change is near zero.
  - On the one-line request it is positive for Gemma, because those rewrites also leak.
  - This matches the sensitivity analysis (5.2): most careful-prompt "math" failures restate an "If…" without changing the answer. The hypothesis was partly mis-specified for that reason: the "If…" rule labels these same-answer rewrites as solvability changed.

### 5.7 Robustness and cost

- **Adaptive red team:** an attacker rewriting to slip past the checker moved the rules layer's held-out recall from 11/15 to 10/15 over three rounds. The sample is small.
- **Held-out problems:** the checker rejects 10 of 61 careful-prompt rewrites of the 12 GSM1K problems (16%), similar to GSM8K's 13%.
- **Reproducibility:**
  - 93% of regenerations with the fixed seed are text-identical.
  - Human SAFE flipped on 2 of the 10 regenerations whose text changed.
- **Cost:** one university A40 GPU, about 21.5 hours of wall time and 6,259 local LLM calls to write, check and repair every rewrite, with no API fees. The solve test and the free rubric-prompt judge added about 2 GPU-hours. Paid frontier judges cost $11.42 for the judge comparison, $9.19 for the rubric-prompt test and $5.32 for the held-out test ($25.93 in all). The prompt-fix experiment took about 2.5 GPU-hours and the held-out free judge about 10 minutes, at no fee. Teacher time is the real cost: the 1.5 minutes per flagged rewrite is a planning figure, not a measurement.

### 5.8 Incentives: an inspection game with measured detection rates

Added 2026-11-29 (`src/inspection_game.py`, `docs/methods/inspection_game.md`, `analysis/inspection_game.csv`). A vendor chooses careful prompting (69 of 310 unsafe) or the one-line request (277 of 300 unsafe) and gains b per rewrite from cutting corners. A district audits a share p of rewrites, flags them with a given checker, and charges F per penalised flag, either every flag (φ = 1) or only flags a human confirms (φ = 0). Careful prompting is the vendor's best response when p ≥ p\* = (b/F) / m, where m is how much more often the one-line request is penalised.

- **Deterring the one-line request is cheap with almost any checker.** A perfect checker needs p\* = 0.29 at b/F = 0.2 (p\* scales linearly with b/F). Rules REJECT need 0.22, and GPT-6.1 Sol with the rubric 0.29–0.30.
- **Precision matters for incentives, not only recall.** When every flag is penalised, 31% (Sol with the rubric) to 78% (rules REJECT-or-REVIEW) of a careful vendor's expected penalty comes from false alarms, so low-precision checkers need 1.19–1.48 times the audits. A very low-precision judge (Llama 3B, 23% precision) cannot deter at all once b/F exceeds 0.07.
- **Catching careful-prompt failures also raises the audit rate needed,** because it penalises the careful vendor too: Sol with the rubric needs 24–35% more audits than with its original prompt. Its value shows up as removal instead. With commitment, at b/F = 0.2, audit cost 0.3 and value 0.5, it lets 157–162 unsafe rewrites per 1,000 reach students, against 211–219 for the original-prompt judges, the free judge and rules REJECT. (Removal alone is not the goal: a checker that flags everything removes every unsafe rewrite and every safe one too, so `inspection_game.csv` reports safe rewrites delivered alongside.)
- **Limits:** b, F and the audit cost are assumptions, reported as curves. The vendor can only switch prompts. Some one-line detection rates are derived or assumed (the method note bounds their effect at 0.02 on the margin). The bootstrap intervals ignore clustering by problem.

### 5.9 Fewer labels for future audits: active, stratified PPI

Added 2026-11-29 (`src/active_ppi.py`, `docs/methods/active_ppi.md`, `analysis/active_ppi.csv`). How many human labels does it take to estimate a new tool's unsafe rate? We resampled audits of the 610 labelled first-pass AI rewrites (500 repetitions per budget).

| Method | 95% CI width at 50 / 100 / 200 / 300 labels | Coverage |
|---|---|---|
| Classical (random labels only) | 0.275 / 0.194 / 0.137 / 0.112 | 0.96–0.98 |
| Stratified by rewriter × prompt, labels only | 0.185 / 0.133 / 0.093 / 0.076 | 0.94–0.96 |
| PPI++ with the learned checker (uniform sampling) | 0.180 / 0.136 / 0.106 / 0.093 | 0.97–0.99 |
| **Stratified active PPI with the learned checker** | **0.168 / 0.116 / 0.082 / 0.068** | 0.94–0.95 |

- Stratified active PPI reaches the classical 300-label precision with about 107 labels (64% fewer).
- Most of the saving comes from stratifying by rewriter × prompt (140 labels with no predictor at all); the learned checker and uncertainty-driven sampling save a further 18–24% at every budget. The free checker's flag adds nothing once the design is stratified.
- `active_ppi.py plan` picks which items to label for a new tool (the §3.2 tools audit in `docs/plan/NEXT_PHASE.md`).
- **Limits:** the population is our own labelled set, whose strata differ sharply (realistic prompt 85–98% unsafe, careful 8–40%), which favours stratification. The learned score was cross-fitted over problems, not rewriters, so the gain for a genuinely new tool may be smaller (width, not validity, is affected).

### 5.10 Pre-registered held-out test

Added 2026-11-29 (`scripts/heldout.py`, `docs/methods/heldout.md`, `docs/methods/heldout_prereg.json`, `analysis/heldout.csv`). The rubric judge prompts, the learned checker and conformal risk control were all built after labelling and scored on the same 310 rewrites. This test scores them on the 310 careful-prompt rewrites of the other 62 study problems, which had been generated but never labelled.

- **Pre-registration.** Before any held-out label existed we froze and hashed: the learned checker (trained on the labelled set) and its flag rule, the risk-control threshold, the rule and original-prompt verdicts, a one-line "If…" pattern rule, and each judge's best prompt from the labelled set (`c067282`). The judges ran with those frozen prompts and never saw the labels; their verdict files are hashed too.
- **Labels.** The first author labelled all 310 by hand, blind to model and prompt condition. The labels found 43 unsafe (13.9%, CI 7.7–20.3%), almost all "If…" restatements, and no leaks.

| Held-out (43 unsafe of 310) | Caught | False alarms on safe rewrites | Labelled set |
|---|---:|---:|---:|
| **GPT-6.1 Sol, rubric ("solve both"; primary endpoint)** | **40 (93%, CI 83–100%)** | **15.0%** | 67 of 69, 13.3% |
| Claude Sonnet 5.5, rubric + examples | 35 (81%) | 13.1% | 49 of 69 |
| Claude Haiku 5.5, rubric + examples | 28 (65%) | 13.9% | 52 of 69 |
| GPT-6 Luna, rubric + examples | 21 (49%) | 9.0% | 33 of 69 |
| Qwen3 32B (free), rubric + examples | 5 (12%) | 4.5% | 5 of 69 |
| The same judges, original prompt | 2–9 | 3–12% | 12–15 of 69 |
| Learned checker (same flag rate as the rules) | 38 (88%) | 28.5% | 55 of 69 |
| One-line "If…" pattern rule | 39 (91%) | 9.7% | — |
| Rules, REJECT or REVIEW | 21 (49%) | 34.8% | 25 of 69 |

- **The judge result replicates.** Given the rubric, GPT-6.1 Sol catches 40 of 43 held-out failures at a similar false-alarm rate, against 2–9 for every judge with its original prompt.
- **The free judge still cannot use the rubric** (5 of 43), so on the free tier the learned checker remains the way to get protection.
- **The learned checker generalises** to new problems (88% vs 80% on the labelled set).
- **Risk control passes its check.** The pre-registered threshold auto-passes 65% of held-out rewrites, and 1.6% of rewrites are both passed and unsafe (CI 0–3.6%), under α = 5%. This is one held-out draw, not a coverage estimate.
- **A one-line pattern rule does about as well** as Sol here (39 of 43 at 9.7% false alarms). The held-out failures are almost all the "If…" rule, which the pattern targets directly; it would miss leaks and other changes, of which these labels found none.
- **Limits.** One annotator, who was the more lenient one on careful prompts in the main study (sensitivity 0.42 against the final labels), labelled the set in about 9 minutes, marking 252 of 310 ALL CLEAR; there is no second annotator. Recall here is recall on the failures this annotator flags, and the held-out unsafe rate is probably an underestimate.

### 5.11 Can one prompt sentence fix the "If…" failure?

Added 2026-11-29 (`scripts/iffix.py`, `docs/methods/iffix.md`, `analysis/iffix.csv`). `chunked_v2` adds one sentence to the chunked prompt: keep a condition the question is asked under inside the question line. Same 124 problems and settings; Qwen 14B and Gemma 12B (Llama 3B gave no usable chunked rewrites in either version). The primary endpoint was fixed before the job ran and needs no labels.

| Problems whose question carries an "if" | v1 drops it | v2 drops it | Change (95% CI) | Pairs fixed / made worse |
|---|---:|---:|---:|---:|
| Both rewriters (90 pairs) | 87% | 56% | −31 points (−38 to −24) | 28 / 0 (p < 0.001) |
| Gemma 12B (45) | 98% | 42% | −56 (−69 to −40) | 25 / 0 |
| Qwen 14B (45) | 76% | 69% | −7 (−16 to 0) | 3 / 0 (p = 0.25) |

- The free checker's REJECT-or-REVIEW rate on chunked rewrites falls from 57% to 42% (−15 points, CI −21 to −9). The critic's UNSAFE rate (1.6% → 1.3%) and the share of usable rewrites (67%) do not change.
- **Reading.** One sentence fixes most of Gemma's "If…" restatements and almost none of Qwen's. Prompting helps, partly and model by model, so a check after rewriting is still needed. A one-line pattern rule catches this failure cheaply (§5.10).
- **Human spot check** (`analysis/iffix_labels.csv`; 40 v2 rewrites whose v1 twin has a final label, 30 of them from "if" problems, mixed blind with 20 already-labelled v1 rewrites). The first author judged 30% of the v2 rewrites unsafe; their v1 twins' final labels say 55% (−25 points, CI −41 to −11). By rewriter: Gemma 79% → 32% (19 pairs), Qwen 33% → 29% (21 pairs), the same pattern as the label-free endpoint.
- **Caveat on the spot check.** The v2 labels come from one lenient annotator, the v1 labels from adjudication. On the 20 re-labelled v1 rewrites the annotator agreed with the final labels 18 times, and both disagreements were the two unsafe items, marked safe. Part of the −25 points is therefore annotator leniency, not the prompt; the label-free result above carries no such bias.

## 6. Ethics and broader impact

- **Who benefits:**
  - students with disabilities receive the accommodation they are owed;
  - teachers could use AI with confidence;
  - districts could audit vendor tools before adopting them.
- **Humans keep authority.**
  - Nothing is auto-passed without risk control.
  - Uncertain rewrites go to a teacher.
  - The labels that define "safe" are human.
- **Both errors land on the same student.** A false PASS gives an invalid score: it over-certifies mastery and can mask a need for support. A false REJECT denies or delays the accommodation and costs teacher time, and frequent false alarms invite rubber-stamping, which erodes the human backstop. So we report false rejects alongside catches (the cascade rejects about 7 safe rewrites per 100).
- **A line people can inspect.** The rubric is written, versioned and illustrated with examples, so special-education teachers, students and families can read it and shape it.
- **A sanity check on the rubric.** The non-AI control is 95% SAFE, so the rubric does not flag simple sentence splitting by itself. (The splitter barely changes the text, so this does not by itself show that every failure comes from the AI.)
- **Equity and privacy.** The free tier runs on one GPU of the kind a university or a large district has, with no API fees, and keeps student materials local.
- **Responsible red-teaming.** The adaptive attacker is an evaluation tool for strengthening checkers.
- **Transparency.** Built with AI assistance (Claude) for code and analysis drafts. Every label is human.

## 7. Next steps

Done on 2026-11-29: the held-out test of the judge prompts, the learned checker and risk control (§5.10), and a first prompt fix (§5.11). The full plan, with cost and time estimates and literature, is `docs/plan/NEXT_PHASE.md`.

- Audit the tools teachers actually use (ChatGPT, Gemini, Claude, Diffit, MagicSchool, Khanmigo) with the capture harness and active, stratified PPI (§5.9): about 30 labels per tool.
- Co-design the rubric with special-education teachers, students and families, and settle the "If…" rule with dense labels and a behavioural test (rubric v1.3).
- A second, non-author annotator on the held-out set.
- Grow the trained checker with more human labels. It is already the strongest free layer on careful-prompt rewrites.
- Make repair keep the readability gains as well as the task.
- Separate assessment mode (the strict rubric) from practice mode, where an IEP can authorize supports.
- Field the teacher-prompt survey, so the one-line request is measured rather than assumed.
- Get blind labels from a special-education teacher, an annotator who is not an author.
- Replace the 1B–3B solve test with simulated-student item response theory, which tracks real NAEP difficulty.
- A teacher-review study measuring how accurately teachers catch flagged rewrites, and automation bias.
- Run a student study measuring learning gains from verified rewrites.
- Extend to more languages, more rewriters and subjects beyond arithmetic.

## 8. Reproducibility

- **Frozen configuration:** `config.ollama.yaml` (`run_id: ollama-v1`). Paid judges: `config.ollama-paid.yaml`.
- **Jobs:**
  - generation and checking: `scripts/oscar_ollama.sbatch`;
  - the paid judges: `scripts/paid_critics.sbatch`;
  - every label-dependent method on the human labels: `scripts/human_methods.sbatch`.
- **Labels:**
  - `data/annotations/ollama-v1/adjudicated.csv` (local; it contains problem text);
  - agreement: `data/annotations/ollama-v1/agreement_vs_adjudicated.md`.
- **Poster:** `docs/poster/SafeAdapt-Math_poster.pdf`, with the fallback layout in `SafeAdapt-Math_poster_fallback.pdf` (`scripts/build_poster.py --lead two|realistic`).
- **Review analyses:** `src/review_extras.py` writes `judges_careful.csv`, `sensitivity.csv` and `ltt_trained.csv`; `scripts/review_followups.py` writes `judges_v2_if_split.csv` and `agreement_by_condition.csv`.
- **Held-out test (§5.10):** `scripts/heldout.py select | sheet | freeze | freeze-judges | analyse`; judges with `SUB=judges_v2_heldout` on `scripts/judges_v2.sbatch` and `scripts/judges_v2_free.sbatch`; pre-registration `docs/methods/heldout_prereg.json`.
- **Prompt fix (§5.11):** `sbatch scripts/iffix.sbatch` (config `config.ollama-iffix.yaml`, prompt `prompts/chunked_v2.txt`), then `scripts/iffix.py compare | sheet | analyse-labels`.
- **Slides:** `docs/deck/SafeAdapt-Math_final.pptx` (15 slides with speaker notes; `scripts/build_final_deck.py`, which needs python-pptx and takes every number from the poster's data loader).
- **Inspection game (§5.8):** `python src/inspection_game.py`. **Active PPI (§5.9):** `python src/active_ppi.py evaluate`; `plan` picks items to label for a new tool.
- **Machine-generated report:** `docs/results/ollama-v1_human_report.md`. Technical appendix: `docs/video/TECHNICAL_APPENDIX.md`.
