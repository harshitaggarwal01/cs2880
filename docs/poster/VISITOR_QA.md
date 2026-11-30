# Poster session: likely questions and short answers

Every number below is in `data/outputs/ollama-v1/analysis/` or `docs/results/FINAL_REPORT.md`.

**1. Is "If Bo has 40 crabs" → "Bo has 40 crabs" really changing the task?**
For a test we count it, because the question is asked under a condition (rubric v1.2). But we report it both ways. Without that rule, careful prompts fail 5% (15 of 310), the same as our non-AI splitter (2 of 38), and the solve test finds no accuracy change on those rewrites. The failures that change behaviour are leaks, and 179 of the 182 leak-only rewrites come from the one-line request. (`sensitivity.csv`, `solve_test.csv`)

**2. Didn't you write the judge prompt to fit your test set?**
Partly a fair worry. The rules are rubric v1.2, frozen before labelling. The worked examples come only from the 10 practice problems, and the prompts were written once and never iterated. But we wrote them knowing most failures were "If…" restatements, and we scored them on the same 310 rewrites. Almost all the gain is on those: Sol goes 2 → 54 of 54, and on the other 15 failures it already caught 13 with the original prompt. False alarms rise from 12 to 32 of 241. So we ran a pre-registered held-out test: the prompts, the learned checker and the risk-control threshold were frozen and hashed, then 310 rewrites of 62 new problems were labelled. Sol with the rubric caught 40 of 43 there, at 15% false alarms; the learned checker caught 38; and risk control kept rewrites both passed and unsafe at 1.6%. Caveat: one annotator labelled the held-out set. (`judges_v2_if_split.csv`, `heldout.csv`)

**3. Would ChatGPT-class rewriters also fail 92%?**
We tested three free 3–14B models with one plausible teacher request, so the 92% is for those. What transfers is the instrument: a written rubric, human labels, and a checker and judge prompt that can audit any rewriter.

**4. Who labelled, and how reliable is it?**
We did: the two authors, blind to which model wrote each rewrite; 323 items were labelled by both. Agreement was κ 0.68 overall, 0.80 on one-line-request items and 0.33 on careful-prompt items, mostly over the "If…" rule. Every disagreement was settled jointly with a written reason. Blind labels from a special-education teacher are our first next step. (`agreement_by_condition.csv`)

**5. What does the 5% risk control actually promise?**
Conformal risk control keeps the expected share of careful rewrites that are both auto-passed and unsafe under 5% (observed 2.4%), for new problems like ours. It passes 47% on average (25–65% across splits). It is not a per-rewrite promise: the stricter per-pass bound (Learn-then-Test) certifies nothing yet at this sample size, so a teacher still sees the rest. (`ltt_trained.csv`)

**6. Do 1B models stand in for students?**
No. They are a probe for leaked information: leaks raise a 1B model from 36% to 60%. Some of that is the one-line format itself (within that prompt, SAFE rewrites also rose 14 points, CI −6 to +34, n = 23). A student study is future work.

**7. Isn't this just prompt engineering?**
Both headline effects are prompt effects, and that is the point. The contribution is the measuring stick: a written line between accommodation and modification, 1,062 human labels against it, and the evidence that no judge applies that line by default (5–15 of 69), that label-free auditing is fooled (the free critic looks near-perfect without labels and catches 7% of careful-prompt failures against humans), and that the free tier needs a checker trained on the labels (55 of 69).

**8. Your crab example: the rewrite also restates "If Bo has 40 crabs". Why isn't that the failure?**
Its failure is the worse kind: it works out two of the three steps for the student. That kind is rare under careful prompts. The "If…" restatement is the common kind, and our labels are not fully consistent on it, which is one reason we report the careful-prompt rate both ways.

**9. Can't you just fix the prompt?**
Partly. We added one sentence to the chunked prompt ("keep the 'If…' condition in the question line"). Among rewrites of problems with an "if" question, the share that drop it fell from 87% to 56% (28 of 90 pairs fixed, none made worse). It fixed most of Gemma's (98% → 42%) and almost none of Qwen's (76% → 69%). So prompting helps model by model; a check after rewriting is still needed. (`iffix.csv`)
