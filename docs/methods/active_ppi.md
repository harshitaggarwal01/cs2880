# Active labelling + prediction-powered inference for unsafe rates

`src/active_ppi.py` · tests `tests/test_active_ppi.py` · output `analysis/active_ppi.csv` (aggregates only)

## Why

`ppi.py` labels a *uniform* random subset and corrects a cheap predictor with it. For a new rewriter or tool we can do better by choosing *which* items to label. Labels are worth most where the predictor is unsure (active inference) and in prompt conditions whose unsafe rate is itself uncertain (stratification). This module provides three things: a seeded **planner** that says which items of a new pool to label, **estimators** that stay unbiased whatever the predictor's errors, and a **semi-synthetic evaluation** on our 610 labelled first-pass AI rewrites showing how many labels each design saves.

## Method

Pool of `N` items; predictor `f_i ∈ [0, 1]` on every item; human label `y_i` (UNSAFE = 1 − SAFE from `evaluate.derive`) on the items we label. Item `i` is labelled with a known probability `π_i` (`ξ_i = 1` if labelled).

**Active PPI** (Zrnic & Candès 2024). `θ̂ = mean_i [ g(f_i) + ξ_i (y_i − g(f_i)) / π_i ]`. Because `E[ξ_i/π_i] = 1`, this is unbiased for any fixed `g`, so a biased predictor costs width, not validity. `g = a + λ f` is power-tuned as in PPI++ (Angelopoulos, Duchi & Zrnic 2023): `(a, λ)` minimise the variance term `E[(1 − π)/π (y − g)²]` and are fitted by inverse-probability-weighted least squares on the labelled items (weights `(1 − π)/π²`), with `λ` clipped to [0, 1] as in `ppi.ppi_lambda`. Two exact special cases are tested. With uniform `π` and a fixed sample size the estimator *is* PPI++ (`ppi.ppi_pp_mean`). With an uninformative (constant) predictor it *is* the classical mean, with the same CI. `lam=1, intercept=False` gives the paper's plain estimator.

**Stratified PPI** (Fisch et al. 2024). The same estimator inside each stratum `h` (rewriter × prompt condition, with its own `a_h, λ_h`), combined as `Σ_h (N_h/N) θ̂_h`. With uniform `π` inside strata this is stratified PPI++; with active `π` it is *stratified active* inference. Every stratum needs ≥ 2 labels: the function raises an error rather than silently renormalising weights.

**CI.** `θ̂ ± z·se`, with `se² = Σ_i φ_i²` and `φ_i = (ψ_i − mean)/N`. For the stratified estimator, ψ is centred within its stratum. Labelled residuals are inflated by `n/(n − p)` for the `p` tuned parameters; that makes the constant-predictor case reproduce `s²/n` exactly. `cluster=source_id` switches to the cluster-robust `k/(k−1) Σ_c (Σ_{i∈c} φ_i)²`. Use it when one source contributes several items to the pool.

**Planner** (`plan_labels`, `plan_audit`). Uncertainty `u_i = sqrt(p̂_i (1 − p̂_i))`, the heuristic of Zrnic & Candès for a binary target. It is mixed with a uniform floor, `w_i = (1 − mix) u_i/ū + mix` (default `mix = 0.2`, so `π_i ≥ 0.2·n/N`), and scaled so `Σ π_i = n` with `π_min ≤ π_i ≤ 1` (explicit `pi_min` optional). Labels are drawn by randomised systematic PPS sampling (Hartley & Rao 1962), which gives exactly `n` labels with `P(i labelled) = π_i` exactly. Designs:

- `uniform`
- `active`
- `stratified`: Neyman-type allocation `n_h ∝ N_h·sqrt(mean_h p̂(1 − p̂))`, mixed with proportional allocation, uniform within strata.
- `stratified_prop`
- `stratified_active` (default): per-stratum budget = the active weights summed over the stratum, then active sampling inside each stratum.

Every stratified design gives each stratum at least `min_per_stratum = 5` labels. `p̂` must be a probability: `calibrate()` maps a raw checker output (0/1 flag or score), plus the prompt condition, to `P(UNSAFE)` by logistic regression fitted on labels we already have.

## Assumptions

- `π` is fixed before any pool label is seen, and it is stored with the pool: the estimators need the probabilities actually used. The paper's sequential variant (re-fitting the uncertainty model as labels arrive) is not implemented.
- Every item has `π_i > 0` (the mixture guarantees it). The predictor and `p̂` are computed identically on labelled and unlabelled items.
- Intervals are CLT-based: asymptotically valid, and rough with ~5 labels per stratum. The `(a, λ)` tuning adds an O(1/n) bias (≤ 0.003 below).
- The variance treats labelling as independent (Poisson) sampling. Under the fixed-size systematic design this is an approximation, conservative in theory for rejective-type designs; empirically coverage is near nominal (tests and below).

## How to run

```bash
# evaluation on our labels (~4.5 min on one core; writes analysis/active_ppi.csv)
.venv/bin/python src/active_ppi.py evaluate --run data/outputs/ollama-v1 [--reps 500 --finite-reps 200 --boot 500]
.venv/bin/python src/active_ppi.py evaluate --synthetic --reps 100          # planted data, nothing written
# a future audit: pool.csv has a calibrated probability column p and generator/transformation columns
.venv/bin/python src/active_ppi.py plan --pool pool.csv --score-col p --budget 100 --seed 0 --out plan.csv
#   ... label the rows with to_label == True (fill a UNSAFE column), keep pi ...
.venv/bin/python src/active_ppi.py estimate --plan plan.csv --y-col UNSAFE --score-col p [--cluster-col source_id]
.venv/bin/python -m unittest tests.test_active_ppi                         # 14 tests, ~20 s
```

In Python: `p = calibrate(score_hist, y_hist, score_pool, cond_hist, cond_pool)` (history = our existing labels), then `plan_audit(pool.assign(p=p), budget, "p")`, then `estimate_audit(...)`. The last returns the overall active and stratified estimates plus one row per stratum.

## Semi-synthetic evaluation

- **Population.** The 610 labelled first-pass AI rewrites of `ollama-v1`: 310 careful-prompt (plain/chunked) and 300 realistic-prompt (naive) rewrites, across 3 rewriters and 112 sources, in 8 rewriter × prompt strata (62 or 100 items each). Mean UNSAFE is 0.567. Labels are joined to outputs in code through `train_checker._load_run`, which calls `evaluate.prepare` and `evaluate._primary`.
- **Predictors.**
  - *Checker flag*: the free full checker's REJECT-or-REVIEW decision (AUC 0.72 raw).
  - *Learned score*: the learned checker's cross-fitted score. This is `train_checker.leave_source_out_scores` (TF-IDF backend; sentence-transformers is not installed) on this population: the `p_trained` construction of `review_extras.py`, extended from the careful prompts to all 610 items. Its AUC is 0.94.

  Both are mapped to `P(UNSAFE | predictor, prompt condition)` by `calibrate` fitted **leave-rewriter-out**: a rewriter's own labels never shape its design or predictor. Calibrated AUCs are 0.85 and 0.93. These calibrated probabilities are the `f` of every PPI method and the `p̂` of every design. `ppi_uniform_raw` is the existing method with the raw predictor.
- **Population models.**
  - *Resampled* (primary, 500 reps per budget): each repetition redraws a pool of the same size with replacement inside each stratum, so `N_h` is fixed. The target is the population mean.
  - *Finite* (check, 200 reps): the pool is the population itself and only the labels are random. The target is the same mean; CIs are conservative here because there is no finite-population correction.

  In both models every design labels exactly `n ∈ {50, 100, 200, 300}` items. Within a repetition all methods share the pool, and the uniform methods share the same labelled items.
- **Methods.**
  - `classical`: uniform labels only, `ppi.classical_mean`.
  - `classical_stratified`: labels only, proportional allocation.
  - `ppi_uniform`: existing `ppi.ppi_pp_mean`, PPI++ with an i.i.d. percentile bootstrap of 500 draws (the repo uses 1000; halved for login-node compute).
  - `active`, `stratified`, `stratified_prop`, `stratified_active`.
- **Label saving.** `1 − (width/width_classical)²` at the same budget, because classical width scales as `1/√n`. "Labels to match" interpolates each method's width curve on a log-log scale to the classical width at n = 300.

## Results (resampled model, learned score; 500 reps, coverage MC s.e. ≈ 0.01)

| method | width n=50 | 100 | 200 | 300 | coverage 50 | 100 | 200 | 300 | labels to match classical@300 |
|---|---|---|---|---|---|---|---|---|---|
| classical | 0.275 | 0.194 | 0.137 | 0.112 | 0.960 | 0.976 | 0.964 | 0.974 | 300 |
| classical_stratified (no predictor) | 0.185 | 0.133 | 0.093 | 0.076 | 0.940 | 0.956 | 0.954 | 0.960 | 140 |
| ppi_uniform (existing PPI++) | 0.180 | 0.136 | 0.106 | 0.093 | 0.972 | 0.978 | 0.976 | 0.988 | 171 |
| active | 0.171 | 0.129 | 0.101 | 0.090 | 0.960 | 0.964 | 0.978 | 0.992 | 150 |
| stratified (PPI++, Neyman) | 0.177 | 0.121 | 0.086 | 0.071 | 0.936 | 0.956 | 0.940 | 0.944 | 116 |
| stratified_active | **0.168** | **0.116** | **0.082** | **0.068** | 0.948 | 0.942 | 0.942 | 0.952 | **107** |

- **Headline.** Stratified active PPI with the learned checker reaches the classical CI width at n = 300 with about 107 labels, **64% fewer**. Its RMSE is 0.017 vs 0.025 for classical at n = 300.
- **Most of that saving comes from stratification itself.** Classical stratified, with no predictor, already needs only 140 labels (54% fewer), because realistic-prompt strata are 85–98% unsafe and careful-prompt strata 8–40%. On top of stratification, the learned checker with active sampling saves another 18–24% of labels at every budget.
- **The checker flag adds nothing beyond stratification.** Stratified flag-PPI needs 143 labels vs 140 for classical stratified. Its widths are 0.077 vs 0.076 at n = 300. Calibrating the flag by prompt condition does help *uniform* PPI (width 0.235 → 0.199 at n = 50), but only by importing the stratum information.
- **Unstratified methods' intervals are conservative here.** `active` and `ppi_uniform` cover 0.96–0.99, because their i.i.d. variance counts between-stratum spread that a pool with fixed stratum sizes does not have. Their RMSE is close to the stratified methods' (active 0.0173 vs stratified active 0.0168 in a 400-rep check at n = 300). The stratified estimators turn that precision into a correctly sized interval.
- **Validity.** Coverage is 0.936–0.992 across all 112 cells of the resampled model and 0.93–1.00 in the finite check; |bias| ≤ 0.003 in the resampled model. The finite check's largest |bias|, 0.010, is classical at n = 50, about 2 MC s.e.
- **Planted data (tests).** Coverage is in [0.915, 0.985] for uniform, active, stratified and stratified-active designs. The estimates are unbiased with a predictor shifted by +0.15.

**Recommendation for audits:** stratify by rewriter × prompt condition (`stratified_active`, the planner default), use the learned checker's calibrated score for `p̂`, and keep ≥ 5 labels per stratum. With only the free checker flag, plain stratified sampling is as good.

## Limitations

- **The evaluation population is our own labelled set.** Resampling it treats these 610 rewrites as the whole world. The gains depend on this mix (half of it realistic-prompt rewrites that are nearly all unsafe) and on 3 rewriters; a pool with more homogeneous strata gains less from stratification.
- **The learned score is optimistic for a genuinely new rewriter.** It was cross-fitted leave-*source*-out on the same population, so its training folds contained the rewriters being evaluated. The calibration is leave-rewriter-out, but its labels come from the same 610 items. For a new tool, re-train on all existing labels and expect a weaker predictor. Validity is unaffected; only the width is.
- **Clustering.** The evaluation draws items independently, so the i.i.d. variance is right there. In a real audit with several rewrites of one source in the pool, pass `cluster=source_id`. That path is unit-tested but not evaluated on real data.
- **Small strata.** With 8 strata, n = 50 forces 40 of the 50 labels (5 per stratum), so stratified designs are nearly proportional at that budget. Stratum-level CLT intervals rest on about 5 labels each; coverage held (0.94–0.95), but per-stratum rows from `estimate_audit` at such budgets are rough.
- **Fixed design only.** `π` must not depend on pool labels: no adaptive re-planning mid-audit. If labelling stops early, the realised sample is no longer the planned design.
- **Interval details.** The existing PPI++ interval used 500 bootstrap draws (noisier endpoints than the repo's 1000). No finite-population correction is applied, so finite-pool coverage is conservative at large `n/N`.

## References

- Angelopoulos, A. N., Bates, S., Fannjiang, C., Jordan, M. I. & Zrnic, T. (2023). Prediction-powered inference. *Science* 382(6671), 669–674.
- Angelopoulos, A. N., Duchi, J. C. & Zrnic, T. (2023). PPI++: Efficient prediction-powered inference. arXiv:2311.01453.
- Zrnic, T. & Candès, E. J. (2024). Active statistical inference. *ICML 2024*; arXiv:2403.03208.
- Fisch, A., Maynez, J., Hofer, R. A., Dhingra, B., Globerson, A. & Cohen, W. W. (2024). Stratified prediction-powered inference for hybrid language model evaluation. *NeurIPS 2024*; arXiv:2406.04291.
- Hartley, H. O. & Rao, J. N. K. (1962). Sampling with unequal probabilities and without replacement. *Ann. Math. Statist.* 33(2), 350–374.
