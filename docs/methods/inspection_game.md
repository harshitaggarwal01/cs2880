# Module: inspection game (`src/inspection_game.py`)

**This is a policy simulation.** No vendor has been observed responding to audits. The unsafe rates and the checkers' confusion counts are measured in one study (610 labelled AI rewrites). The vendor's gain b, the penalty F, the audit cost and the value of an accommodation are **assumptions**. Every result below is a function of those assumptions, never a point claim.

## Why

The Stackelberg audit game (`audit_game.md`) decides where audits go, but the checker enters only as a single `detect` probability. Nothing in it ties checker quality to a vendor's incentives, which is why reviewers called it decorative. This module asks the incentive question directly. A vendor can wrap teacher requests in a careful prompt, or pass the one-line request through. The district audits a share of rewrites with one of our measured checkers and penalises flags. How many audits make careful prompting the vendor's best response, and how does that depend on the checker's recall *and* precision on each prompt condition?

## Model

**Players and actions.**
- The vendor chooses effort e ∈ {C, N}: C is careful prompting (plain or chunked prompt), N is the one-line request.
- A mixed vendor sends a share q of its rewrites through N.
- Unsafe rates are u_C = 69/310 and u_N = 277/300, from `rates.csv` (AI rewriters, not SAFE).
- N gives the vendor a private benefit b per rewrite: its rewrites look more helpful (they often answer the problem), or careful prompting costs b to build and maintain.
- The district audits a share p of rewrites.

**Detection, by condition.** An audited rewrite is flagged with probability:
- r_e if it is unsafe (the checker's recall on condition e);
- a_e if it is safe (the false-alarm rate on condition e).

**Penalty.** The vendor pays F for each flag on an unsafe rewrite and φ·F for each false alarm. Two regimes are reported:
- **φ = 1, every checker flag penalised.** There is no human confirmation; the district acts on the checker.
- **φ = 0, only confirmed flags penalised.** A human confirms each flag before any penalty, and is assumed to judge like the study's final labels.

Intermediate φ has a concrete reading. Suppose the confirmer has sensitivity s and specificity t. Then the penalised flags per audit are s·u r + (1 − t)(1 − u) a. That is the same model with F′ = sF and φ = (1 − t)/s. For example, annotator B in the report (s = 1.00, t = 0.90 on shared items) gives φ ≈ 0.1. Use `--phis` to run other values.

**Penalised flags per audited rewrite:**

  π_e(φ) = u_e·r_e + φ·(1 − u_e)·a_e = (tp_e + φ·fp_e) / n_e

**The vendor's best response.** Payoffs per rewrite:

  U_N = b − p·F·π_N  U_C = −p·F·π_C

So careful prompting is a best response iff p·F·m(φ) ≥ b, where the **deterrence margin** is

  m(φ) = π_N(φ) − π_C(φ),

and the minimum audit rate is

  **p\* = (b/F) / m(φ)**.

- If b/F > m, no audit rate up to 1 deters.
- If m ≤ 0, nothing deters (p\* = ∞).
- At p = p\* the vendor is indifferent; any p above p\* makes careful prompting strictly better.
- m is the largest b/F that full auditing (p = 1) can deter.

**Closed forms (checked in the tests).**
- **Perfect checker** (r = 1, a = 0 in both conditions): m = Δu = u_N − u_C, so p\* = b / (F·Δu).
- **Condition-independent errors** (r_N = r_C = r, a_N = a_C = a): m = Δu·(r − φa).
  - With φ = 1 the factor r − a is Youden's J.
  - With φ = 0 the factor is the recall alone.
- **Flag everything** (r = a = 1): m(1) = 0, so p\* = ∞. Flags carry no information about effort. Human confirmation (φ = 0) restores m = Δu.
- **Precision identity**: π_C(1) = u_C·r_C / precision_C. With every flag penalised, a share 1 − precision_C of the careful vendor's expected penalty comes from false alarms.

**The honest subtlety.** Expand the margin:

  m = [u_N·r_N − u_C·r_C] + φ·[(1 − u_N)·a_N − (1 − u_C)·a_C]

Careful prompting lowers the unsafe rate but does not eliminate it. Every careful-prompt failure the checker catches (u_C·r_C) and every false alarm on a careful rewrite ((1 − u_C)·a_C) is a penalty that the careful vendor also pays. Both shrink the margin.

- p\* rises with **careful-condition recall**, with **careful-condition false alarms** (when φ > 0), and as one-line detection falls.
- False alarms on one-line rewrites *widen* the margin.
- With φ = 1 the margin is the difference of the two conditions' flag rates. It does not depend on the labels at all.
- For deterrence, the ideal device flags every one-line reply and no careful one. That is a detector of the prompt condition, not an item-level safety checker.
- In this binary-effort model, catching careful-prompt failures pays off through harm removal (below), not through deterrence.

**Costly audits.** Costs and values are in units of the harm of one unsafe rewrite reaching a student:
- κ is the cost of one audit;
- λ is the value of one safe accommodation delivered.

The district withholds every flagged rewrite. A withheld unsafe rewrite averts its harm; a withheld safe rewrite loses its accommodation. Auditing a condition-e rewrite is worth

  G_e = u_e·r_e − λ·(1 − u_e)·a_e

before the audit cost. The district's loss per rewrite is

  unsafe reaching students + λ·(1 − safe accommodations delivered) + κ·p.

This requires G_N > G_C, which holds for every checker here.

- **Simultaneous moves (Nash; Avenhaus, von Stengel & Zamir 2002).**
  - If p\* ≤ 1 and G_C < κ < G_N, the unique equilibrium is mixed: the district audits p = p\*, and the vendor uses the one-line request on a share q\* = (κ − G_C)/(G_N − G_C).
  - If κ ≤ G_C: audit everything, and the vendor is careful.
  - If κ ≥ G_N: no audits, and the vendor uses the one-line request.
  - If p\* > 1: the vendor uses the one-line request whatever the district does.
  - This is the inspection-game "paradox" (Tsebelis 1989). In the mixed equilibrium a larger penalty lowers the audit rate, not the rate of corner-cutting. q\* depends only on the district's payoffs, and p only on the vendor's.
- **Inspector leadership (commitment).** The district announces p and the vendor best-responds, with ties broken for the district.
  - The loss is linear in p on either side of p\*, so the optimum is p = 0, p = p\* or p = 1.
  - Leadership is never worse for the district than Nash (tested on random instances).
  - Its practical meaning: publish the audit rate, rather than audit only when auditing pays for itself.

## Data: what is measured and what is assumed

All inputs are aggregate CSVs in `data/outputs/ollama-v1/analysis/`; no per-item labels are read.
- Careful condition: 310 rewrites, 69 unsafe.
- One-line condition: 300 rewrites, 277 unsafe.

The loader cross-checks every table against `rates.csv` and `judges_careful.csv`, and fails on any mismatch.

| Checker | Careful condition | One-line condition |
|---|---|---|
| Rules REJECT / REJECT-or-REVIEW | `layer_ablations.csv` det, constrained | measured: det, realistic (REJECT: 276 of 277 unsafe, 21 of 23 safe) |
| Full free checker (rules + critic + program), REJECT / REJECT-or-REVIEW | det+critic+program, constrained | measured: det+critic+program, realistic |
| Learned checker at the rules' REJECT-or-REVIEW flag rate | `train_checker.csv` (55 of 69, 36.8% flagged) | **assumed** equal to Rules REJECT; the checker was scored on careful items only |
| Qwen3 32B judge (free), original prompt | `judges_v2.csv` v1, basis not_safe | measured: critic, realistic, FLAG_ANY |
| GPT-6.1 Sol judge, original prompt | `judges_v2.csv` v1 | derived: `critic_matrix.csv` (all 610) minus careful |
| GPT-6.1 Sol judge, rubric (solve both / + examples) | `judges_v2.csv` v2s / v2f | **assumed** equal to Sol's original prompt; the rubric prompts ran on careful items only |
| Llama 3.2 3B judge (free), as a low-precision example | `judges_careful.csv` | derived: `critic_matrix.csv` minus careful |
| References: perfect checker; flags everything | from the unit counts | from the unit counts |

**How the derivation is validated.** For the Qwen judge, "all 610 minus careful" reproduces the measured `layer_ablations` realistic counts exactly (272/5/15/8); this is a load-time check.

**How much the assumed rows can move.** Every measured checker catches at least 94% of unsafe one-line rewrites (the Llama judge 94.6%, the rest 98% or more), so the assumed one-line behaviour can move the margin by only a few points. The `margin_best_case` and `pstar_best_case` columns bound it: they assume perfect one-line detection and use only measured careful-condition counts. The difference is at most 0.02 for the assumed rows.

**The "If…" rule.** Rows with `label_reading = lenient_if` use `judges_v2_if_split.csv`: the 54 careful failures that break only the "If…" rule become SAFE, so flags on them become false alarms. These rows exist for the judges only, and the one-line counts stay at the strict labels (the report finds the lenient reading barely moves the one-line rate).
- With φ = 1 the margin is unchanged, because flags do not depend on labels.
- With φ = 0 the Sol rubric judge's margin rises from 0.70 to 0.88, because its "If…" catches stop costing the careful vendor.

## Uncertainty

- Margins and p\* carry 95% percentile intervals from 10,000 bootstrap replicates.
- Resampling items with replacement within a condition is a multinomial draw over the four confusion cells. The aggregate counts therefore suffice for an item-level bootstrap. The two conditions are resampled independently, and the unsafe rate is resampled jointly with detection.
- p\* is decreasing in m, so its interval at any b/F is the margin interval inverted: p\*\_lo = (b/F)/m\_hi.

**Limits of these intervals.**
- **Not clustered by source problem.** Items are treated as iid, so the intervals are somewhat too narrow.
- **Marginal per checker.** Differences between checkers need paired, item-level data, which this module does not read.
- **Sampling error only.** The intervals do not cover the assumed one-line rows, or b, F, κ and λ.

## What the current run shows

Numbers come from `inspection_game.csv`. p\* is shown at b/F = 0.2; it scales linearly with b/F.

| Checker | Careful flag rate | Careful precision | m, φ=0 [95% CI] | m, φ=1 [95% CI] | p\* (φ=0) | p\* (φ=1) |
|---|---:|---:|---|---|---:|---:|
| Perfect (reference) | 22% | 100% | 0.70 [0.64, 0.76] | 0.70 [0.64, 0.76] | 0.29 | 0.29 |
| Rules REJECT | 5.5% | 53% | 0.89 [0.85, 0.92] | 0.94 [0.91, 0.96] | 0.22 | 0.21 |
| Rules REJECT or REVIEW | 37% | 22% | 0.84 [0.80, 0.89] | 0.63 [0.58, 0.68] | 0.24 | 0.32 |
| Full free checker REJECT | 14% | 49% | 0.85 [0.81, 0.89] | 0.85 [0.81, 0.89] | 0.23 | 0.23 |
| Full free checker REJECT or REVIEW | 47% | 28% | 0.79 [0.74, 0.84] | 0.54 [0.48, 0.59] | 0.25 | 0.37 |
| Learned checker (one-line assumed) | 37% | 48% | 0.74 [0.69, 0.79] | 0.62 [0.57, 0.68] | 0.27 | 0.32 |
| Qwen3 32B judge (free) | 2.9% | 56% | 0.89 [0.85, 0.92] | 0.93 [0.90, 0.96] | 0.22 | 0.22 |
| GPT-6.1 Sol, original prompt | 8.7% | 56% | 0.87 [0.83, 0.90] | 0.90 [0.86, 0.93] | 0.23 | 0.22 |
| GPT-6.1 Sol, rubric (one-line assumed) | 32% | 68% | 0.70 [0.64, 0.75] | 0.66 [0.61, 0.72] | 0.29 | 0.30 |
| Llama 3.2 3B judge (free) | 88% | 23% | 0.67 [0.61, 0.73] | 0.07 [0.03, 0.11] | 0.30 | never (needs b/F < 0.07) |

**Readings.**
- **The one-line request is easy to deter against with almost any checker.** It is 92% unsafe, and every checker flags 95–100% of it. With confirmed-only penalties, p\* ≈ (1.1–1.5) × b/F across all checkers.
- **Precision matters once false alarms are penalised.** On careful rewrites, 31% (Sol rubric) to 78% (rules REJECT-or-REVIEW) of the careful vendor's expected penalty is false alarms. Low-precision operating points need 1.2–1.5× more audits under φ = 1 than under φ = 0 (rules REJECT-or-REVIEW 1.33×, full checker REJECT-or-REVIEW 1.48×, learned checker 1.19×). The Llama judge needs 9.7× and cannot deter at all once b/F exceeds 0.07.
- **Careful-condition recall also raises p\*.** The Sol rubric judge catches 67 of 69 careful failures, against 15 with its original prompt. It needs 24% (φ = 0) to 35% (φ = 1) more audits to deter the one-line request. The checkers that deter most cheaply (rules REJECT, the Qwen judge) are the ones that almost never flag careful output, and they protect students least from careful-prompt failures.
- **Removal pays where deterrence does not.** Take b/F = 0.2, κ = 0.3, λ = 0.5. Under commitment, the district deters the one-line request with every checker except the Llama judge under φ = 1. Unsafe rewrites reaching students are 157–162 per 1,000 with the Sol rubric judges, against 211–212 with its original prompt and 216–219 with rules REJECT or the Qwen judge. Without commitment (Nash), the vendor cuts corners on 19% of rewrites with the Sol rubric judges, 32% with Sol's original prompt, and 27–38% with the rule-based, full and learned checkers and the free Qwen judge. This is because a checker that catches careful failures makes auditing worth more to the district.

## How to run

```bash
.venv/bin/python src/inspection_game.py --run data/outputs/ollama-v1        # writes analysis/inspection_game.csv
.venv/bin/python src/inspection_game.py --run data/outputs/ollama-v1 --no-write --phis 0,0.1,1
.venv/bin/python src/inspection_game.py --synthetic                         # planted example, no data
.venv/bin/python -m unittest tests.test_inspection_game -v
```

`inspection_game.csv` is long-format, with a `table` column:
- `margin`: one row per checker × label reading × φ. Holds the counts, per-condition rates, π_C split into caught failures and false alarms, π_N, m with its CI, the best-case m, and `audit_multiplier_vs_perfect` = Δu/m.
- `threshold`: p\* with CI and best case, over b/F ∈ {0.01, …, 1}.
- `equilibrium`: Nash regime, p, q and the commitment solution, with unsafe rewrites per 1,000 and safe accommodations delivered per 1,000. It covers b/F ∈ {0.05, 0.2, 0.5}, κ ∈ {0.02, 0.1, 0.3, 0.6, 1} and λ ∈ {0, 0.5}, for the strict reading only.

`inf` means no audit rate deters.

## Positioning

- **Avenhaus, von Stengel & Zamir (2002)** survey inspection games. Their framework covers mixed equilibria with costly inspection, errors of the first and second kind (false alarm and non-detection), and the value of inspector leadership. This module is a small instance of it, with two differences:
  - the inspectee's "violation" (the one-line request) raises the *probability* of an unsafe rewrite rather than being an act the inspector detects;
  - both error rates are measured per condition, so the careful inspectee also faces errors that matter.
- **Blocki, Christin, Datta, Procaccia & Sinha (2013)**, *Audit games* (IJCAI; arXiv:1303.0356), generalise Stackelberg security games. The auditor chooses both inspection coverage and a continuous punishment level, and a high punishment level costs the auditor itself; they compute the commitment with an additive FPTAS.
  - Their adversary picks a target to violate, and an audited violation is found. Our F is exogenous and detection is imperfect and measured.
  - Their point that punishment is not free is one reason we report over b/F instead of assuming F can be made large.
- **Kim, Choo, Neoh & Tambe (2026)**, *Incentive-aware AI safety via strategic resource allocation: a Stackelberg security games perspective* (arXiv:2602.07259), argue that auditing and evaluating AI pipelines should be modelled as Stackelberg security games: auditors against poisoning, evaluators with constrained reviewers, deployers. It is a perspective paper. Its sketched model has covered and uncovered payoffs but no detector error rates, no penalties and no data. This module is the opposite trade-off: a two-action inspection game, deliberately simple, whose inputs are measured detection rates. Its main point is the one such a framing omits: an imperfect checker's false alarms and its catches on the compliant action both erode deterrence.
- **Tsebelis (1989)** describes the inspection-game property that penalties move the inspection rate rather than the violation rate in a mixed equilibrium.

## Limitations

- **Binary effort.** Careful prompting is the best the vendor can do here. With a third option (careful prompting plus self-checking or repair) or continuous effort, catching careful-prompt failures *would* create incentives for more care. In this model that recall only removes harm.
- **The vendor cannot game the checker.** The model assumes the vendor's only lever is the prompt. A vendor that post-processes one-line replies to evade the rules (for example by stripping preambles or answers) changes r_N. The adaptive red team (report §5.7) moved held-out rule recall from 11/15 to 10/15; this module does not model that arms race.
- **One study and one rubric.** Unsafe rates come from three open rewriters on GSM8K-style problems, under rubric v1.2. The careful-prompt rate is between about 22% and 36% depending on annotator correction, and 5% under the lenient "If…" reading. With φ = 0 these move m; with φ = 1 they do not.
- **Assumed one-line detection** for the learned checker and the rubric-prompted Sol judge (bounded above, and small).
- **The human confirmer is idealised.** With φ = 0, the confirmer is assumed to match the final labels. A lenient confirmer (annotator A: sensitivity 0.76) scales F down.
- **Uncalibrated assumptions.** b, F, κ and λ are not calibrated, and are reported as grids. The audit cost is the same for every checker, although a paid judge costs about $0.004 per rewrite and a human confirmation about 1.5 minutes (a planning figure).
- **One period, risk-neutral, one vendor.** There are no reputational dynamics, no learning, no vendor exit, and no budget constraint beyond κ (see `audit_game.md` for budget allocation across tools).
- **Bootstrap limits.** The intervals are item-iid, not source-clustered, and are marginal per checker.

## References

- Avenhaus, R., von Stengel, B. & Zamir, S. (2002). Inspection games. In R. J. Aumann & S. Hart (eds.), *Handbook of Game Theory with Economic Applications*, Vol. 3, ch. 51, pp. 1947–1987. Elsevier.
- Blocki, J., Christin, N., Datta, A., Procaccia, A. D. & Sinha, A. (2013). Audit games. *IJCAI*. arXiv:1303.0356.
- Kim, C. W., Choo, D., Neoh, T. Y. & Tambe, M. (2026). Incentive-aware AI safety via strategic resource allocation: a Stackelberg security games perspective. arXiv:2602.07259.
- Tsebelis, G. (1989). The abuse of probability in political analysis: the Robinson Crusoe fallacy. *American Political Science Review* 83(1), 77–91.
- Youden, W. J. (1950). Index for rating diagnostic tests. *Cancer* 3(1), 32–35.
