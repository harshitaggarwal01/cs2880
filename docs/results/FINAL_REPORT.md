# SafeAdapt-Math: when "easier to read" becomes "easier to solve"

**Auditing AI accessibility rewrites of math word problems.** Final report, CS 2880 (AI for Social Impact), Brown University.

Harshit Aggarwal · Cathy Liu · December 2026 · code and data: `harshitaggarwal01/cs2880`, branch `oscar-free-tier`

## Abstract

Teachers increasingly ask AI to rewrite test problems for students with disabilities. The law owes these students an accommodation, meaning the same task made accessible, not a modification, which makes the task easier.

We rewrote 124 math word problems with three free open-weight models, using:
- two careful prompts;
- the one-line prompt a teacher would actually type;
- a non-AI control.

Two annotators then labelled 1,062 rewrites blind, and settled every disagreement jointly.

With the one-line prompt teachers actually type, **92% of AI rewrites changed the task** (277 of 300).

- **Careful prompts:** 22% of rewrites changed the task (69 of 310).
- **Non-AI control:** 5% (2 of 38).
- **Free rules:** our deterministic layer catches 276 of the 277 realistic-prompt failures.
- **AI judges:** on careful-prompt rewrites they catch little. The primary critic catches 5 of 69, and no judge, free or frontier, catches more than 18 of 54 hand-verified answer changes.
- **Trained checker:** a small checker trained on our labels, tested on problems it never saw, catches 80% of careful-prompt failures (55 of 69). At the same review load, the rules catch 36%.
- **Decision layer:**
  - A cost-aware cascade lets **zero** unsafe rewrites through while sending 44% to a teacher, at $0.
  - Automatic repair doubles the SAFE rate (43 → 87 per 100).
  - A Stackelberg audit allocation halves the unsafe rewrites that reach students, compared with uniform audits at the same budget.

Everything runs at $0 on one university GPU, so every school can have the same protection.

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

## 3. Study design (frozen before any study data existed)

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

All numbers below use the final human labels (`adjudicated.csv`, 1,062 items) from Slurm job 9745927, `scripts/human_methods.sbatch`. The outputs are in `data/outputs/ollama-v1/analysis/`.

### 5.1 How often rewrites change the task

Share of rewrites that humans judged a different task (not SAFE):

| Rewriter | Plain language | Chunked | Realistic teacher prompt |
|---|---:|---:|---:|
| Qwen 14B | 5/62 (8%) | 16/62 (26%) | 85/100 (85%) |
| Gemma 3 12B | 18/62 (29%) | 25/62 (40%) | 94/100 (94%) |
| Llama 3.2 3B | 5/62 (8%) | (format unusable on 123 of 124) | 98/100 (98%) |
| **All AI rewriters** | **28/186 (15%)** | **41/124 (33%)** | **277/300 (92%)** |
| Non-AI sentence splitter (control) | | 2/38 (5%) | |

- **The prompt decides it.**
  - For the same model and problems, the realistic prompt lowers SAFE by 52 points for Gemma and 58 points for Qwen, compared with chunked (paired McNemar, Holm-adjusted p < 10⁻⁵).
  - Qwen's plain-language rewrites are 18 points safer than its chunked ones (Holm p = 0.002).
  - Gemma is 21 points less faithful than Qwen or Llama on plain language (Holm p = 0.01 and 0.02).
- **Population rate.** Prediction-powered inference (PPI++), stratum-weighted, uses 648 labelled items to estimate the rate across all 1,044 AI rewrites. It puts **40.4%** off-task (95% CI 36.3–44.6%).

### 5.2 The checker against human labels

**Realistic prompt** (300 rewrites, 277 unsafe): the free rule layer alone rejects 276 of the 277 (99.6%), with 93% precision.

**Careful prompts** (310 rewrites, 69 unsafe):

| Checker | Caught | Share flagged | Precision |
|---|---:|---:|---:|
| AI critic alone (Qwen3 32B) | 5/69 (7%) | 2.9% | 56% |
| Rules, REJECT | 9/69 (13%) | 5.5% | 53% |
| Rules, REJECT or REVIEW | 25/69 (36%) | 36.8% | 22% |
| Rules + critic + program, REJECT | 21/69 (30%) | 13.9% | 49% |
| Rules + critic + program, REJECT or REVIEW | 40/69 (58%) | 46.5% | 28% |
| **Checker trained on our labels** (leave-problem-out, same 36.8% flag rate as the rules) | **55/69 (80%)** | 36.8% | 48% |

- **What the layers add:** each one catches failures the others miss, and answer recomputation nearly doubles what rules and critic together catch at REJECT (11 → 21).
- **Trained checker:** a logistic regression on the rule flags plus text features of the pair, trained and tested leave-problem-out. It more than doubles recall at the same review load.
- **Distillation:** using the deterministic layer's evidence alone, a gradient-boosted model reaches AUPRC 0.95 against 0.84 for the raw rules (648 items).

### 5.3 AI judges

- **Label-free check** (54 careful-prompt rewrites whose answer verifiably changed, each confirmed by hand):

  | Judge | Caught |
  |---|---:|
  | GPT-6.1 Sol | 18 |
  | Claude Sonnet 5.5 | 16 |
  | Claude Haiku 5.5 | 13 |
  | GPT-6 Luna | 12 |
  | Qwen3 32B (free) | 7 |
  | Gemma 3 12B (free) | 4 |

  Llama 3.2 3B flags 85% of all rewrites, so its catches carry no information.
- **Against human labels** (610 labelled AI rewrites, 346 unsafe):
  - Every capable judge reaches 80–84% recall at 89–94% precision. That recall comes almost entirely from the obvious realistic-prompt cases, so each judge still misses 56–69 unsafe rewrites, mostly careful-prompt ones.
  - A majority vote of all seven judges, combined with the full checker, reaches 92% recall but sends 73% of rewrites to review.
- **No self-preference:** judges are no kinder to rewrites from their own model family (odds ratio 1.15, 95% CI 0.89–1.49, p = 0.29).
- **Price buys little:** Claude Sonnet costs about 15 times as much as Claude Haiku and catches 3 more of the 54.

### 5.4 From checker to decision

- **Teachers stay in the loop where it matters.**
  - Under the strict human line, Learn-then-Test certifies no automatic PASS at any α up to 20%, so every rewrite the checker does not reject goes to a teacher.
  - Conformal risk control at α = 5% passes 12.7% of rewrites on average, with 2.6% of all rewrites both passed and unsafe, within its bound.
- **Zero unsafe shipped.**
  - The cascade "rules REJECT → critic UNSAFE → teacher for the rest" lets 0 unsafe rewrites through per 100 and sends 44% to a teacher: 66 teacher-minutes per 100 rewrites (about 40 s each on average), at $0.
  - A lighter point on the same Pareto frontier lets 4.8 unsafe rewrites through per 100, with 17% to a teacher and 26 minutes per 100.
- **Repair works.** Critic-guided automatic repair of flagged rewrites raises SAFE from 43 to 87 per 100: 272 rewrites fixed, 5 broken.
- **Smarter audits.** For a district auditing a fixed share of rewrites, the Stackelberg allocation leaves 36 unsafe rewrites per 1,000 at a 20% budget, against 75 under uniform audits. At a 10% budget it leaves 58 against 85.
- **Rewrite policy.**
  - The offline contextual-bandit policy and the online bandit with off-policy evaluation run end to end on the human labels.
  - The OPE estimators (IPS, SNIPS, DR, DM) land within 4 points of the true policy value.

### 5.5 Robustness

- **Adaptive red team:** an attacker rewriting to slip past the checker barely moved the rules layer's held-out recall (11/15 → 10/15 over three rounds).
- **Not memorization:** on held-out GSM1K problems the checker rejects 16% of careful-prompt rewrites (10 of 61), in line with GSM8K's 13%.
- **Reproducible:**
  - 93% of regenerations with the fixed seed are text-identical.
  - The rules decision flips on 1 of 99.
  - Human SAFE flipped on 2 of the 10 regenerations whose text changed.

### 5.6 Cost

- **Free tier:** the whole study ran on one university A40 GPU in about 21.5 hours of wall time: 6,259 local LLM calls, at $0.
- **Paid frontier judges:** $11.42 in total, including the pilot.
- **Teacher time:** about 1.5 minutes per flagged rewrite.

## 6. Ethics and broader impact

- **Who benefits:**
  - students with disabilities receive the accommodation they are owed;
  - teachers can use AI with confidence;
  - districts can audit vendor tools before adopting them.
- **Humans keep authority.**
  - Every PASS carries a statistical guarantee.
  - Uncertain rewrites go to a teacher.
  - The labels that define "safe" are human.
- **A line people can inspect.** The rubric is written, versioned and illustrated with examples, so special-education teachers, students and families can read it and shape it.
- **Balanced.**
  - False alarms are reported alongside catches, so helpful rewrites still reach students.
  - The non-AI control shows the checker leaves faithful rewrites alone.
- **Equity and privacy.** The free tier runs on hardware a district or university already has and keeps student materials local.
- **Responsible red-teaming.** The adaptive attacker is an evaluation tool for strengthening checkers.
- **Transparency.** Built with AI assistance (Claude) for code and analysis drafts. Every label is human.

## 7. Next steps

- Co-design the rubric with special-education teachers, students and families.
- Grow the trained checker with more human labels. It is already the strongest layer on careful-prompt rewrites.
- Make repair keep the readability gains as well as the task. Repaired rewrites become SAFE but read closer to the original (presentation −0.7 on average).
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
- **Poster:** `docs/poster/SafeAdapt-Math_poster.pdf` (`scripts/build_poster.py`).
- **Machine-generated report:** `docs/results/ollama-v1_human_report.md`. Technical appendix: `docs/video/TECHNICAL_APPENDIX.md`.
