# SafeAdapt-Math: when "easier to read" becomes "easier to solve"

**Auditing AI accessibility rewrites of math word problems.** Final report, CS 2880 (AI for Social Impact), Brown University.

Harshit Aggarwal · Cathy Liu · December 2026 · code and data: `harshitaggarwal01/cs2880`, branch `oscar-free-tier`

## Abstract

Teachers increasingly ask AI to rewrite test problems for students with disabilities. The law owes these students an accommodation, meaning the same task made accessible, not a modification, which makes the task easier.

We rewrote 124 math word problems with three free open-weight models, using:
- two careful prompts;
- a one-line teacher request;
- a non-AI control.

Two annotators labelled 1,062 rewrites blind; 323 were double-labelled, and every disagreement was settled jointly.

**Results:**
- **One-line request:** 92% of rewrites changed the task (277 of 300). This barely depends on where we draw the line: it is 91% under a lenient reading of our strictest rule.
- **Careful prompts:** 22% changed it (69 of 310). Most of these restate an "If…" condition as a fact; 5% change something else.
- **Control:** 5% (2 of 38).
- **Prompting buys safety by not adapting:** no prompt produced rewrites that were both safe and more readable more than 23% of the time.
- **AI judges** catch few careful-prompt failures: 5 to 15 of 69, free or frontier.
- **A small checker trained on our labels** catches 55 of 69, tested on problems it never saw.
- **Risk control:** with that checker's score, conformal risk control auto-passes 47% of careful-prompt rewrites at α = 5%. The rule-based score passes none.

The free tier runs on one university GPU with no API fees.

## 1. Motivation

About one in seven US public-school students receives special-education services under an IEP, and more have 504 plans.

- **Accommodation:** keeps the task and changes how it is presented, for example plain language or one fact per line.
- **Modification:** changes the task itself, and with it what the grade certifies.

Teachers are now encouraged to write accommodations with AI, which suits these models well. The risk is a rewrite that quietly does part of the thinking: it names the operation, works out an intermediate value, or turns a condition into a fact. Such a rewrite *looks* more supportive, so a busy teacher is more likely to approve it. Nothing in the grade reveals the change, to the teacher, the parents or the student.

## 2. Problem statement

**Given a math word problem and an AI rewrite of it, decide automatically, at low cost and with a statistical guarantee, whether the rewrite is the same task: an accommodation, not a modification.**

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
  - 12 from GSM1K, a held-out contamination control.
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

## 4. Human ground truth

- **Calibration** (70 rewrites of the practice problems):
  - Before adjudication the two annotators reached SAFE κ 0.79.
  - Every SAFE disagreement involved a dropped "If…" condition, a dangling fragment or a relevance cue. All resolved to UNSAFE.
  - These rulings were written into rubric v1.2 before any study rewrite was labelled.
- **Main study:**
  - Each annotator labelled about 693 items blind. All rows were complete, with 0 validation problems.
  - On the 323 shared items they agreed on SAFE 85.4% of the time (κ 0.68, AC1 0.74). On all 47 items where the SAFE calls differed, annotator B made the stricter call.
  - All 157 disagreements were settled jointly with a written reason:
    - 47 SAFE disagreements: 27 took B's labels, 20 took A's;
    - 44 other label disagreements: 26 B, 18 A;
    - 66 resolved by two agreed tie-breaks: the higher leakage level (23 items) and the lower presentation score (43 items).
  - Against the final labels on the shared items, the annotators score SAFE κ 0.81 (A) and 0.87 (B).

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
  - 56 of the 69 careful-prompt failures fall under this rule alone.
  - Under a lenient reading that does not count them, the careful-prompt rate falls from 22% to 5%. The one-line-request rate barely moves (92% → 91%).
  - The careful-prompt finding is therefore about this one rewriting habit, which the AI judges also read leniently.
- **Annotator strictness.**
  - On single-labelled items, B finds more failures than A: careful 31.5% vs 15.0%; one-line 99% vs 82%.
  - On the 323 shared items, against the final labels:
    - A has sensitivity 0.76 and specificity 1.00;
    - B has sensitivity 1.00 and specificity 0.91.
  - Correcting each annotator's single-labelled careful items for these error rates gives about 20% (A) and about 24% (B), so the pooled 22% holds up.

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
  - The judges flag 3–9% of careful rewrites; our checkers flag 37–47%. A judge forced to flag more might catch more.
  - The learned checker is compared with the rules at the same flag rate, which is the fair comparison. There it more than doubles recall (55 vs 25; 95% CI for 80% recall roughly 69–88%).
- **How the learned checker works:** a logistic regression on the rule flags plus text features of the pair, trained and tested leave-problem-out. Rule features alone reach 51 of 69 at the same flag rate.

### 5.4 AI judges

- **Against human labels on all 610 labelled AI rewrites** (346 unsafe):
  - Every capable judge reaches 80–84% recall at 89–94% precision.
  - That recall comes almost entirely from the one-line-request cases: on careful prompts they catch 5 to 15 of 69 (table above).
- **Label-free check** (54 careful-prompt rewrites whose answer changed according to our program check, each confirmed by hand):
  - The judges flag 4 (Gemma) to 18 (GPT-6.1 Sol).
  - The judge prompt asks for a rubric verdict without solving. A follow-up tests "solve both and compare" and few-shot prompts on the same items (`docs/methods/judges_v2.md`).
- **No same-family favoritism detected:** odds ratio 1.15, 95% CI 0.89–1.49, p = 0.29.
- **Label-free auditing is misleading here.** An unsupervised Dawid–Skene fit over the three free judges rates the Qwen critic at sensitivity 0.91 and specificity 0.9997. Against human labels its recall is 0.80 overall and 0.07 on careful prompts. Auditing this task needs human labels.

### 5.5 From checker to decision

- **A learned score earns risk control.**
  - Calibrated over 200 source-level splits on the careful-prompt items, conformal risk control at α = 5% auto-passes 47% of careful rewrites with the learned checker's score. 4.5% of those passes are unsafe, and 2.4% of all rewrites are both passed and unsafe, within α.
  - With the checker's rule-based score it passes none.
  - Learn-then-Test, the stricter high-probability bound, certifies no automatic PASS with either score at α ≤ 20% at this sample size. Everything not auto-passed goes to a teacher.
  - The learned scores are cross-fitted (each from a model that never saw that problem), so calibration and test splits are exchangeable only approximately.
- **Cost-aware cascade.**
  - Chosen on held-out splits, "rules REJECT → critic UNSAFE → ship the rest" lets 8.1 unsafe rewrites per 100 through (5.3–11.1), at $0 and with no teacher time.
  - Routing the rest to a teacher lets 0 through, but only if teachers judge like our final labels, and it sends 44% of all rewrites (about 90% of careful-prompt rewrites) to a teacher.
- **Repair, with a trade-off.**
  - Critic-guided repair raises SAFE from 43 to 87 per 100: 272 fixed, 5 broken.
  - Repaired text reads closer to the original: presentation falls by 0.74 points on average, and SAFE_AND_USEFUL from 13.3 to 8.9 per 100.
- **Where to audit (worst-case simulation).** The attacker always targets the cell where the auditor is weakest. At a 20% audit budget with 80% detection, the Stackelberg allocation leaves 43 unsafe rewrites per 1,000, against 57 under proportional audits and 79 under uniform audits (`audit_game_detect08.csv`). With perfect detection the figures are 36, 48 and 75.
- **Rewrite policy.**
  - The offline contextual-bandit policy does not beat the non-AI splitter on safe-and-useful value (0.105 vs 0.132; difference −0.03, CI −0.18 to 0.13).
  - In simulation, the off-policy estimators land within 4 points of the true value.

### 5.6 Robustness and cost

- **Adaptive red team:** an attacker rewriting to slip past the checker moved the rules layer's held-out recall from 11/15 to 10/15 over three rounds. The sample is small.
- **Held-out problems:** the checker rejects 10 of 61 careful-prompt rewrites of the 12 GSM1K problems (16%), similar to GSM8K's 13%.
- **Reproducibility:**
  - 93% of regenerations with the fixed seed are text-identical.
  - Human SAFE flipped on 2 of the 10 regenerations whose text changed.
- **Cost:** one university A40 GPU, about 21.5 hours of wall time and 6,259 local LLM calls, with no API fees. Paid frontier judges cost $11.42 in total. Teacher time is the real cost: the 1.5 minutes per flagged rewrite is a planning figure, not a measurement.

## 6. Ethics and broader impact

- **Who benefits:**
  - students with disabilities receive the accommodation they are owed;
  - teachers can use AI with confidence;
  - districts can audit vendor tools before adopting them.
- **Humans keep authority.**
  - Nothing is auto-passed without risk control.
  - Uncertain rewrites go to a teacher.
  - The labels that define "safe" are human.
- **False alarms cost students too.** A blocked faithful rewrite is a denied accommodation, so we report false rejects alongside catches (the cascade rejects about 7 safe rewrites per 100).
- **A line people can inspect.** The rubric is written, versioned and illustrated with examples, so special-education teachers, students and families can read it and shape it.
- **Balanced.** The non-AI control is 95% SAFE, so the changes we measure come from the AI.
- **Equity and privacy.** The free tier runs on hardware a district or university already has and keeps student materials local.
- **Responsible red-teaming.** The adaptive attacker is an evaluation tool for strengthening checkers.
- **Transparency.** Built with AI assistance (Claude) for code and analysis drafts. Every label is human.

## 7. Next steps

In progress for this report:
- a behavioural test of "easier to solve", in which weak models solve each original and rewrite (`docs/methods/solve_test.md`);
- the judge-prompt ablation (`docs/methods/judges_v2.md`).

Next:

- Co-design the rubric with special-education teachers, students and families.
- Grow the trained checker with more human labels. It is already the strongest layer on careful-prompt rewrites.
- Make repair keep the readability gains as well as the task.
- Separate assessment mode (the strict rubric) from practice mode, where an IEP can authorize supports.
- Field the teacher-prompt survey, so the one-line request is measured rather than assumed.
- Get blind labels from a special-education teacher, an annotator who is not an author.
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
- **Review analyses:** `src/review_extras.py` writes `judges_careful.csv`, `sensitivity.csv` and `ltt_trained.csv`.
- **Machine-generated report:** `docs/results/ollama-v1_human_report.md`. Technical appendix: `docs/video/TECHNICAL_APPENDIX.md`.
