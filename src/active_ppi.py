"""Active labelling + prediction-powered inference: choose which items to label, then estimate a rate with a valid CI.

  python src/active_ppi.py evaluate --run data/outputs/ollama-v1            # semi-synthetic evaluation on our labels
  python src/active_ppi.py evaluate --synthetic --reps 100                   # same pipeline on planted data
  python src/active_ppi.py plan --pool pool.csv --score-col p --strata generator transformation --budget 100 \
      --out plan.csv                                                         # which items of a new pool to label
  python src/active_ppi.py estimate --plan plan.csv --y-col UNSAFE --score-col p --strata generator transformation

Setting. A pool of N items, a cheap predictor f_i in [0, 1] on every item, and a human label y_i (UNSAFE = 1 - SAFE from
evaluate.derive) on the items we choose to label. Item i is labelled with a known probability pi_i (xi_i = 1 if labelled).

Estimators (all are means of per-item terms psi_i, so one variance formula covers them):
  active        psi_i = g(f_i) + (xi_i / pi_i) (y_i - g(f_i)),   theta = mean(psi)       Zrnic & Candes (2024) arXiv:2403.03208
                g = a + lam f is the power-tuned predictor (PPI++, arXiv:2311.01453): (a, lam) minimise the variance
                term E[(1 - pi)/pi (y - g)^2], fitted by inverse-probability-weighted least squares on the labelled
                items. With uniform pi and a fixed sample size this is exactly PPI++; with a constant predictor it
                is exactly the classical mean. intercept=False, lam=1 gives the paper's plain estimator.
  stratified    the same estimator inside each stratum h (own a_h, lam_h), combined as sum_h (N_h / N) theta_h.
                With pi uniform inside each stratum this is stratified PPI++ (Fisch et al. 2024, arXiv:2406.04291).
  classical     mean of the labels (ppi.classical_mean); stratified classical: sum_h (N_h / N) mean_h(y).
Each estimate is unbiased for fixed (a, lam) whatever the predictor's errors, because E[xi_i / pi_i] = 1; tuning (a, lam)
on the same labels adds an O(1/n) bias, as in PPI++. CI: theta +- z se, se^2 = sum_i phi_i^2 with phi_i = (psi_i -
mean)/N (centred within stratum for the stratified estimator), the labelled residuals inflated by n/(n - p) for the p
tuned parameters (exactly the classical s^2/n in the reduction above). With `cluster`, se^2 = k/(k-1) sum_c (sum_{i in c}
phi_i)^2 instead (source-clustered, the repo's resampling unit; use it when one source has several items in the pool).

Designs (the planner, `plan_labels`): uncertainty u_i = sqrt(p_i (1 - p_i)) of a predicted probability p_i (the
heuristic of Zrnic & Candes for a binary target), mixed with a uniform floor, w_i = (1 - mix) u_i / mean(u) + mix, and
scaled so sum_i pi_i = budget with pi_min <= pi_i <= 1. Labels are drawn with randomised systematic PPS sampling, so the
sample size is exactly the budget and P(item i labelled) = pi_i exactly. Stratified designs first allocate the budget to
strata (proportional, Neyman-type N_h sqrt(mean_h p(1 - p)), or the active weights summed per stratum), at least
`min_per_stratum` per stratum, then sample inside each stratum (uniformly, or by the active weights).

Evaluation (`evaluate`): the labelled first-pass AI rewrites are the population; in each repetition a pool of the same
size is redrawn with replacement inside every rewriter x prompt stratum ("resampled": a fresh pool from the same
distribution, target = the population mean), or the population itself is the pool ("finite"), and every design labels
`budget` items. Predictors: the free checker's REJECT-or-REVIEW flag and the learned checker's cross-fitted
(leave-source-out) score, each mapped to P(UNSAFE | predictor, prompt condition) by a logistic calibration fitted on the
OTHER rewriters' labels (so a rewriter's own labels never shape its design). Writes aggregates only.
"""
from __future__ import annotations

import argparse
import sys
import time
import warnings
from pathlib import Path
from typing import NamedTuple

import numpy as np
import pandas as pd
from scipy.stats import norm

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ppi  # noqa: E402  existing estimators: classical_mean, ppi_pp_mean

SEED = 0
MIX = 0.2                 # uniform share of the design weights (defensive mixture; pi_i >= MIX * budget / N)
MIN_PER_STRATUM = 5       # labels every stratum gets under a stratified design
CLIP = (0.0, 1.0)         # lam range, as ppi.ppi_lambda
BUDGETS = (50, 100, 200, 300)
N_REP = 500
DESIGNS = ("uniform", "active", "stratified", "stratified_prop", "stratified_active")
FLAG_DECISIONS = ("REJECT", "REVIEW")
STRATA = ("generator", "transformation")


class Estimate(NamedTuple):
    est: float
    lo: float
    hi: float
    se: float
    lam: float
    n_lab: int


class LabelPlan(NamedTuple):
    labelled: np.ndarray      # bool, one per pool item
    pi: np.ndarray            # inclusion probability actually used to draw `labelled`
    n_h: dict | None          # labels per stratum (stratified designs)
    design: str


# ------------------------------------------------------------------ design

def uncertainty(p) -> np.ndarray:
    """sqrt(p (1 - p)): the standard deviation of a binary label with predicted probability p."""
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.sqrt(p * (1 - p))


def _scale(w: np.ndarray, budget: float, lo, hi) -> np.ndarray:
    """clip(c * w, lo, hi) with c chosen (bisection) so the entries sum to `budget`; w > 0, sum(lo) <= budget <= sum(hi)."""
    w = np.asarray(w, dtype=float)
    lo, hi = np.broadcast_to(lo, w.shape).astype(float), np.broadcast_to(hi, w.shape).astype(float)
    if lo.sum() > budget + 1e-9 or hi.sum() < budget - 1e-9:
        raise ValueError(f"budget {budget} outside [{lo.sum():.3f}, {hi.sum():.3f}]")
    s = lambda c: np.clip(c * w, lo, hi).sum()  # noqa: E731
    c_lo, c_hi = 0.0, 1.0
    while s(c_hi) < budget and c_hi < 1e15:
        c_hi *= 2
    for _ in range(100):
        mid = 0.5 * (c_lo + c_hi)
        c_lo, c_hi = (mid, c_hi) if s(mid) < budget else (c_lo, mid)
    return np.clip(c_hi * w, lo, hi)


def design_weights(p_hat, mix: float = MIX) -> np.ndarray:
    """(1 - mix) u / mean(u) + mix, u = sqrt(p (1 - p)); all ones when every u is 0 (e.g. a raw 0/1 flag)."""
    u = uncertainty(p_hat)
    rel = u / u.mean() if u.mean() > 0 else np.ones_like(u)
    return (1 - mix) * rel + mix


def inclusion_probs(p_hat, budget: float, mix: float = MIX, pi_min: float | None = None) -> np.ndarray:
    """Active-sampling probabilities pi_i proportional to the design weights, sum = budget, pi_min <= pi_i <= 1.

    pi_min defaults to the floor the mixture implies (>= mix * budget / N); every pi_i must be > 0 so the inverse-
    probability weights exist. budget >= N labels everything.
    """
    w = design_weights(p_hat, mix)
    n = len(w)
    if budget >= n:
        return np.ones(n)
    pi = _scale(w, budget, 0.0 if pi_min is None else float(pi_min), 1.0)
    if (pi <= 0).any():
        raise ValueError("some pi_i = 0: use mix > 0 or pi_min > 0")
    return pi


def sample_fixed(pi, rng: np.random.Generator) -> np.ndarray:
    """Randomised systematic PPS: random order, cumulative pi, points u, u+1, ...; P(i labelled) = pi_i exactly and
    the sample size is sum(pi) (rounded) exactly. Requires 0 <= pi_i <= 1."""
    pi = np.asarray(pi, dtype=float)
    if (pi < 0).any() or (pi > 1 + 1e-12).any():
        raise ValueError("inclusion probabilities must lie in [0, 1]")
    n_items = len(pi)
    order = rng.permutation(n_items)
    c = np.cumsum(pi[order])
    total = c[-1] if n_items else 0.0
    u = rng.random()
    k = int(round(total)) if abs(total - round(total)) < 1e-6 else int(np.floor(total - u)) + 1 if total > u else 0
    j = np.minimum(np.searchsorted(c, u + np.arange(k), side="right"), n_items - 1)
    out = np.zeros(n_items, dtype=bool)
    out[order[j]] = True
    return out


def _codes(strata) -> tuple[np.ndarray, np.ndarray]:
    labels, codes = np.unique(np.asarray(strata).astype(str), return_inverse=True)
    return labels, codes


def allocate(strata, budget: int, demand=None, min_per_stratum: int = MIN_PER_STRATUM) -> dict[str, int]:
    """Integer labels per stratum summing to `budget`, proportional to `demand` (default N_h: proportional allocation),
    at least min(min_per_stratum, N_h) and at most N_h per stratum (largest-remainder rounding)."""
    labels, codes = _codes(strata)
    sizes = np.bincount(codes, minlength=len(labels))
    budget = int(min(budget, sizes.sum()))
    d = sizes.astype(float) if demand is None else np.asarray(demand, dtype=float)
    lo = np.minimum(min_per_stratum, sizes)
    if lo.sum() > budget:
        raise ValueError(f"budget {budget} < {int(lo.sum())} needed for {min_per_stratum} labels in each of {len(labels)} strata")
    real = _scale(np.maximum(d, 1e-12), budget, lo, sizes)
    n_h = np.floor(real + 1e-9).astype(int)
    for i in np.argsort(-(real - n_h), kind="stable"):
        if n_h.sum() >= budget:
            break
        if n_h[i] < sizes[i]:
            n_h[i] += 1
    return dict(zip(labels, n_h.tolist()))


def plan_labels(p_hat, budget: int, strata=None, design: str = "stratified_active", mix: float = MIX,
                pi_min: float | None = None, min_per_stratum: int = MIN_PER_STRATUM, seed: int = SEED,
                rng: np.random.Generator | None = None) -> LabelPlan:
    """Which items of an unlabelled pool to label. p_hat: predicted P(y = 1) per item (calibrate raw scores first,
    e.g. with `calibrate`); budget: number of labels (exact). design: uniform | active | stratified (Neyman-type
    allocation from p_hat, uniform inside strata) | stratified_prop (proportional) | stratified_active.

    Keep the returned `pi` with the pool: the estimators need the probabilities the labels were drawn with.
    """
    rng = rng if rng is not None else np.random.default_rng(seed)
    p_hat = np.clip(np.asarray(p_hat, dtype=float), 0.0, 1.0)
    n_items = len(p_hat)
    budget = int(min(budget, n_items))
    if design not in DESIGNS:
        raise ValueError(f"unknown design {design!r} ({' | '.join(DESIGNS)})")
    if design == "uniform":
        lab = np.zeros(n_items, dtype=bool)
        lab[rng.choice(n_items, budget, replace=False)] = True
        return LabelPlan(lab, np.full(n_items, budget / n_items), None, design)
    if design == "active":
        pi = inclusion_probs(p_hat, budget, mix, pi_min)
        return LabelPlan(sample_fixed(pi, rng), pi, None, design)
    if strata is None:
        raise ValueError(f"design {design!r} needs strata")
    labels, codes = _codes(strata)
    sizes = np.bincount(codes, minlength=len(labels))
    if design == "stratified_prop":
        demand = None
    elif design == "stratified":
        sd = np.sqrt(np.bincount(codes, weights=p_hat * (1 - p_hat), minlength=len(labels)) / sizes)
        rel = sd / (sizes @ sd / sizes.sum()) if (sizes @ sd) > 0 else np.ones(len(labels))
        demand = sizes * ((1 - mix) * rel + mix)
    else:  # stratified_active: the active weights summed per stratum
        demand = np.bincount(codes, weights=design_weights(p_hat, mix), minlength=len(labels))
    n_h = allocate(strata, budget, demand, min_per_stratum)
    lab, pi = np.zeros(n_items, dtype=bool), np.zeros(n_items)
    for h, name in enumerate(labels):
        idx = np.flatnonzero(codes == h)
        k = n_h[name]
        if design == "stratified_active":
            pi[idx] = inclusion_probs(p_hat[idx], k, mix, pi_min)
            lab[idx] = sample_fixed(pi[idx], rng)
        else:
            pi[idx] = k / len(idx)
            lab[rng.choice(idx, k, replace=False)] = True
    return LabelPlan(lab, pi, n_h, design)


def plan_audit(pool: pd.DataFrame, budget: int, score_col: str, strata_cols=STRATA, design: str = "stratified_active",
               mix: float = MIX, pi_min: float | None = None, min_per_stratum: int = MIN_PER_STRATUM,
               seed: int = SEED) -> pd.DataFrame:
    """`plan_labels` on a DataFrame: returns a copy with columns `pi` and `to_label` (keep both for `estimate_audit`)."""
    strata = _stratum_key(pool, strata_cols) if strata_cols else None
    plan = plan_labels(pool[score_col].to_numpy(float), budget, strata, design, mix, pi_min, min_per_stratum, seed)
    return pool.assign(pi=plan.pi, to_label=plan.labelled)


def _stratum_key(df: pd.DataFrame, cols) -> np.ndarray:
    return df[list(cols)].astype(str).agg("|".join, axis=1).to_numpy()


# ------------------------------------------------------------------ estimators

def _check(y, f, labelled, pi):
    f = np.asarray(f, dtype=float)
    lab = np.asarray(labelled, dtype=bool)
    pi = np.broadcast_to(np.asarray(pi, dtype=float), f.shape)
    y = np.asarray(y, dtype=float)
    if not (len(y) == len(f) == len(lab)):
        raise ValueError("y, f, labelled and pi need one entry per pool item")
    if (pi[lab] <= 0).any() or (pi > 1 + 1e-12).any():
        raise ValueError("pi must be in (0, 1] for labelled items")
    if np.isnan(y[lab]).any():
        raise ValueError("a labelled item has no label")
    return np.where(lab, y, 0.0), f, lab, pi


def _tune(y, f, lab, pi, intercept: bool, clip) -> tuple[float, float, int]:
    """(a, lam, n_params): the variance-minimising affine predictor a + lam f, fitted on labelled items by least squares
    with weights (1 - pi) / pi^2 (population weight (1 - pi)/pi times the inverse-probability weight 1/pi)."""
    yl, fl, pl = y[lab], f[lab], pi[lab]
    w = (1 - pl) / pl ** 2
    if w.sum() <= 1e-12:                    # everything labelled with certainty: g is irrelevant
        w = np.ones_like(pl)
    if len(yl) == 0:
        return 0.0, 0.0, 0
    if intercept:
        fm, ym = np.average(fl, weights=w), np.average(yl, weights=w)
        vf = np.average((fl - fm) ** 2, weights=w)
        lam = np.average((fl - fm) * (yl - ym), weights=w) / vf if vf > 1e-12 else 0.0
        lam = float(np.clip(lam, *clip))
        k = 2 if vf > 1e-12 else 1
        return float(np.average(yl - lam * fl, weights=w)), lam, k
    sff = np.sum(w * fl * fl)
    lam = float(np.clip(np.sum(w * fl * yl) / sff, *clip)) if sff > 1e-12 else 0.0
    return 0.0, lam, 1


def _psi(y, f, lab, pi, lam, intercept, clip):
    """(psi for the point estimate, psi with df-inflated residuals for the variance, lam)."""
    if lam is None:
        a, lam, k = _tune(y, f, lab, pi, intercept, clip)
    else:
        a, lam, k = 0.0, float(lam), 0
    g = a + lam * f
    r = np.where(lab, (y - g) / pi, 0.0)
    n = int(lab.sum())
    infl = np.sqrt(n / (n - k)) if n > k else 1.0
    return g + r, g + infl * r, lam


def _variance(phi: np.ndarray, cluster) -> float:
    """sum phi^2, or the cluster-robust k/(k-1) sum_c (sum_{i in c} phi_i)^2 when cluster ids are given."""
    if cluster is None:
        return float(np.sum(phi ** 2))
    codes = pd.factorize(np.asarray(cluster))[0]
    k = int(codes.max()) + 1
    s = np.bincount(codes, weights=phi, minlength=k)
    return float(k / (k - 1) * np.sum(s ** 2)) if k > 1 else np.nan


def _ci(est: float, var: float, alpha: float) -> tuple[float, float, float]:
    se = float(np.sqrt(var)) if np.isfinite(var) else np.nan
    z = norm.ppf(1 - alpha / 2)
    return est - z * se, est + z * se, se


def active_ppi_mean(y, f, labelled, pi, alpha: float = 0.05, lam: float | None = None, intercept: bool = True,
                    clip=CLIP, cluster=None) -> Estimate:
    """Active-inference PPI mean over the pool (Zrnic & Candes 2024): mean_i [g_i + xi_i (y_i - g_i) / pi_i].

    y: labels (ignored where not labelled; NaN allowed there), f: predictor on every item, labelled: bool mask,
    pi: the probabilities the labels were drawn with (scalar or per item). lam=None tunes (a, lam); a given lam uses
    g = lam * f (lam = 1: the paper's plain estimator). cluster: optional source ids for a cluster-robust se.
    """
    y, f, lab, pi = _check(y, f, labelled, pi)
    n_items = len(f)
    psi, psi_v, lam = _psi(y, f, lab, pi, lam, intercept, clip)
    est = float(psi.mean())
    lo, hi, se = _ci(est, _variance((psi_v - psi_v.mean()) / n_items, cluster), alpha)
    return Estimate(est, lo, hi, se, lam, int(lab.sum()))


def stratum_estimates(y, f, labelled, pi, strata, alpha: float = 0.05, lam: float | None = None,
                      intercept: bool = True, clip=CLIP) -> pd.DataFrame:
    """One active-PPI estimate per stratum (own a_h, lam_h): stratum, N_h, n_lab, est, lo, hi, se, lam."""
    y, f, lab, pi = _check(y, f, labelled, pi)
    labels, codes = _codes(strata)
    rows = []
    for h, name in enumerate(labels):
        m = codes == h
        e = active_ppi_mean(y[m], f[m], lab[m], pi[m], alpha, lam, intercept, clip)
        rows.append({"stratum": name, "N_h": int(m.sum()), **e._asdict()})
    return pd.DataFrame(rows)


def stratified_ppi_mean(y, f, labelled, pi, strata, alpha: float = 0.05, lam: float | None = None,
                        intercept: bool = True, clip=CLIP, cluster=None, min_lab: int = 2) -> Estimate:
    """Stratified PPI (Fisch et al. 2024): sum_h (N_h / N) theta_h, theta_h the active-PPI estimate inside stratum h.

    Uniform pi inside each stratum gives stratified PPI++; non-uniform pi gives stratified active inference. Every
    stratum needs >= min_lab labels (a ValueError otherwise; the weights are never silently renormalised).
    Returned lam is the N_h-weighted mean of the per-stratum lam_h.
    """
    y, f, lab, pi = _check(y, f, labelled, pi)
    labels, codes = _codes(strata)
    n_items = len(f)
    psi = np.zeros(n_items)
    phi = np.zeros(n_items)
    lams = np.zeros(len(labels))
    for h, name in enumerate(labels):
        m = codes == h
        if lab[m].sum() < min_lab:
            raise ValueError(f"stratum {name} has {int(lab[m].sum())} labels (< {min_lab})")
        p, pv, lams[h] = _psi(y[m], f[m], lab[m], pi[m], lam, intercept, clip)
        psi[m], phi[m] = p, (pv - pv.mean()) / n_items
    est = float(psi.mean())                         # = sum_h (N_h/N) mean_h(psi)
    lo, hi, se = _ci(est, _variance(phi, cluster), alpha)
    sizes = np.bincount(codes, minlength=len(labels))
    return Estimate(est, lo, hi, se, float(sizes @ lams / n_items), int(lab.sum()))


def stratified_classical_mean(y, labelled, strata, alpha: float = 0.05, cluster=None) -> Estimate:
    """sum_h (N_h / N) mean_h(y_lab): labels only, stratum weights from the pool sizes; se^2 = sum_h w_h^2 s_h^2 / n_h."""
    y = np.asarray(y, dtype=float)
    lab = np.asarray(labelled, dtype=bool)
    labels, codes = _codes(strata)
    n_items = len(y)
    est, phi = 0.0, np.zeros(n_items)
    for h in range(len(labels)):
        m = codes == h
        ml = m & lab
        k = int(ml.sum())
        if k < 2:
            raise ValueError(f"stratum {labels[h]} has {k} labels (< 2)")
        yh = y[ml]
        est += m.sum() / n_items * yh.mean()
        # each labelled item carries (N_h / n_h) (y - mean_h) / N, inflated by sqrt(n_h / (n_h - 1)) -> s_h^2 / n_h
        phi[ml] = m.sum() / k * (yh - yh.mean()) / n_items * np.sqrt(k / (k - 1))
    lo, hi, se = _ci(float(est), _variance(phi, cluster), alpha)
    return Estimate(float(est), lo, hi, se, np.nan, int(lab.sum()))


def estimate_audit(df: pd.DataFrame, y_col: str, score_col: str, pi_col: str = "pi", labelled_col: str = "to_label",
                   strata_cols=STRATA, cluster_col: str | None = None, alpha: float = 0.05) -> pd.DataFrame:
    """After labelling a `plan_audit` pool: active and (if strata) stratified estimates plus per-stratum rows."""
    lab = df[labelled_col].astype(str).str.lower().isin(("true", "1")).to_numpy()
    y, f, pi = df[y_col].to_numpy(float), df[score_col].to_numpy(float), df[pi_col].to_numpy(float)
    cl = df[cluster_col].to_numpy() if cluster_col else None
    rows = [{"estimator": "active_ppi", "stratum": "all", "N": len(df),
             **active_ppi_mean(y, f, lab, pi, alpha, cluster=cl)._asdict()}]
    if strata_cols:
        st = _stratum_key(df, strata_cols)
        rows.append({"estimator": "stratified_ppi", "stratum": "all", "N": len(df),
                     **stratified_ppi_mean(y, f, lab, pi, st, alpha, cluster=cl)._asdict()})
        per = stratum_estimates(y, f, lab, pi, st, alpha).rename(columns={"N_h": "N"})
        rows += [{"estimator": "stratum_ppi", **r} for r in per.to_dict("records")]
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ calibration (design probabilities from raw scores)

def calibrate(score_hist, y_hist, score_new, cond_hist=None, cond_new=None, C: float = 1.0) -> np.ndarray:
    """P(y = 1 | score, condition): logistic regression on logit(score) (+ one-hot condition) fitted on historical labels.

    Works for a 0/1 flag too (logit of the clipped flag is a two-valued feature). Use it to turn a raw checker output
    into the p_hat the planner needs, fitted on labels you already have (never on the pool being audited).
    """
    from sklearn.linear_model import LogisticRegression
    cats = sorted(set(np.asarray(cond_hist).astype(str))) if cond_hist is not None else []

    def design(s, c):
        s = np.clip(np.asarray(s, dtype=float), 0.01, 0.99)
        cols = [np.log(s / (1 - s))]
        if cats:
            c = np.asarray(c).astype(str)
            cols += [(c == k).astype(float) for k in cats]
        return np.column_stack(cols)

    y_hist = np.asarray(y_hist, dtype=int)
    if len(set(y_hist)) < 2:
        return np.full(len(np.asarray(score_new)), float(y_hist.mean()) if len(y_hist) else 0.5)
    model = LogisticRegression(C=C, max_iter=2000).fit(design(score_hist, cond_hist), y_hist)
    return model.predict_proba(design(score_new, cond_new))[:, 1]


def leave_group_out_calibration(score, y, group, cond=None, C: float = 1.0) -> np.ndarray:
    """`calibrate` for each group (rewriter) fitted on the other groups' items only."""
    score, y, group = np.asarray(score, dtype=float), np.asarray(y), np.asarray(group).astype(str)
    out = np.zeros(len(score))
    for g in np.unique(group):
        m = group == g
        out[m] = calibrate(score[~m], y[~m], score[m], None if cond is None else np.asarray(cond)[~m],
                           None if cond is None else np.asarray(cond)[m], C)
    return out


# ------------------------------------------------------------------ data: our labelled population

def load_population(run: str | Path, labels: str | Path | None = None, key: str | Path | None = None,
                    backend: str = "tfidf") -> pd.DataFrame:
    """Labelled first-pass AI rewrites of a run with y, the checker flag and the learned checker's cross-fitted score.

    Labels are joined to outputs in code (train_checker._load_run -> evaluate.prepare + _primary); rewrite text comes
    from generations.jsonl and ablation_generations.jsonl (realistic-prompt rewrites). The learned score is
    train_checker.leave_source_out_scores on this population (as review_extras builds p_trained, on all first-pass AI
    rewrites instead of the careful prompts only). Returned columns carry no text and no output ids.
    """
    import distill
    import train_checker as tc
    from common import read_jsonl
    from evaluate import BASELINE
    run = Path(run)
    df, rows_list, srcs, _ = tc._load_run(run, labels, key)
    rows = {r["output_id"]: r for r in rows_list}
    rews: dict[str, str] = {}
    for name in ("generations.jsonl", "ablation_generations.jsonl"):
        if (run / name).exists():
            rews.update({g["output_id"]: g["adapted_problem"] for g in read_jsonl(run / name) if g.get("adapted_problem")})
    pop = df[df["generator"] != BASELINE].drop_duplicates("output_id")
    keep = pop["output_id"].isin(rows) & pop["output_id"].isin(rews) & pop["source_id"].isin(srcs)
    if (~keep).any():
        warnings.warn(f"{int((~keep).sum())} labelled AI rewrites lack a verify row, rewrite or source text; dropped")
    pop = pop[keep].reset_index(drop=True)
    oids, sids = pop["output_id"].tolist(), pop["source_id"].tolist()
    y = (1 - pop["SAFE"].astype(int)).to_numpy()
    det_x = pd.DataFrame([distill.features(rows[o], srcs[s]) for o, s in zip(oids, sids)]).to_numpy(float)
    score = tc.leave_source_out_scores(det_x, [srcs[s] for s in sids], [rews[o] for o in oids], y,
                                       np.asarray(sids), backend)
    flag = np.array([int(rows[o].get("decision") in FLAG_DECISIONS) for o in oids])
    return pd.DataFrame({"source_id": sids, "generator": pop["generator"].astype(str).to_numpy(),
                         "transformation": pop["transformation"].astype(str).to_numpy(), "y": y,
                         "checker_flag": flag, "learned_score": score})


def predictors_for(pop: pd.DataFrame, names=("checker_flag", "learned_score")) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """name -> (raw predictor, leave-rewriter-out calibrated P(UNSAFE | predictor, prompt condition))."""
    return {n: (pop[n].to_numpy(float),
                leave_group_out_calibration(pop[n], pop["y"], pop["generator"], pop["transformation"]))
            for n in names}


def synthetic_population(n_per_stratum=(100, 100, 60, 60, 60, 120), seed: int = SEED) -> pd.DataFrame:
    """Planted population for tests and the --synthetic demo: strata with different UNSAFE rates, a latent difficulty
    x, y ~ Bernoulli(sigmoid(b_h + 1.5 x)), an imperfect score sigmoid(0.7 b_h + 1.2 x + noise) and a 0/1 flag.
    Constructed for software testing; nothing here is a measured failure rate."""
    rng = np.random.default_rng(seed)
    base = np.array([-2.0, -1.2, -0.5, 0.0, 0.8, 2.5])[: len(n_per_stratum)]
    gens = ["gen_a", "gen_b", "gen_c"]
    conds = ["plain", "chunked", "naive"]
    h = np.repeat(np.arange(len(n_per_stratum)), n_per_stratum)
    x = rng.normal(size=len(h))
    y = (rng.random(len(h)) < 1 / (1 + np.exp(-(base[h] + 1.5 * x)))).astype(int)
    score = 1 / (1 + np.exp(-(0.7 * base[h] + 1.2 * x + rng.normal(0, 0.8, len(h)))))
    flag = (score > 0.4).astype(int)
    return pd.DataFrame({"source_id": [f"s{i // 3:04d}" for i in range(len(h))],
                         "generator": [gens[k % 3] for k in h], "transformation": [conds[k // 2 % 3] for k in h],
                         "y": y, "checker_flag": flag, "learned_score": score})


# ------------------------------------------------------------------ semi-synthetic evaluation

def _stats(e, target: float) -> tuple[float, float, float]:
    est, lo, hi = e[0], e[1], e[2]
    return hi - lo, float(lo <= target <= hi), est - target


def simulate(pop: pd.DataFrame, predictors: dict[str, tuple[np.ndarray, np.ndarray]], budgets=BUDGETS,
             n_rep: int = N_REP, models=("resampled",), seed: int = SEED, n_boot: int = 1000, mix: float = MIX,
             min_per_stratum: int = MIN_PER_STRATUM, alpha: float = 0.05, strata_cols=STRATA) -> pd.DataFrame:
    """Width, coverage and bias of every method, per population model, predictor and budget (aggregates only).

    resampled: each repetition redraws the pool with replacement inside each stratum (same N_h), target = population
    mean. finite: the pool is the population itself, only the labels are random. All designs label exactly `budget`
    items; within a repetition every method sees the same pool and the uniform methods the same labelled items.
    """
    strata_all = _stratum_key(pop, strata_cols)
    y_all = pop["y"].to_numpy(float)
    target = float(y_all.mean())
    labels, codes = _codes(strata_all)
    by_h = [np.flatnonzero(codes == h) for h in range(len(labels))]
    res = []
    for mi, model in enumerate(models):
        for n in budgets:
            for rep in range(n_rep):
                rng = np.random.default_rng([seed, mi, n, rep])
                idx = (np.concatenate([rng.choice(ix, len(ix), replace=True) for ix in by_h])
                       if model == "resampled" else np.arange(len(pop)))
                y, st = y_all[idx], strata_all[idx]
                s = int(rng.integers(2**31 - 1))
                srs = plan_labels(np.zeros(len(idx)), n, None, "uniform", rng=rng).labelled
                prop = plan_labels(np.zeros(len(idx)), n, st, "stratified_prop", mix, None, min_per_stratum, rng=rng)
                row = lambda pred, meth, e, k: res.append((model, pred, meth, n, *_stats(e, target), k))  # noqa: E731
                row("none", "classical", ppi.classical_mean(y[srs], alpha=alpha), n)
                row("none", "classical_stratified", stratified_classical_mean(y, prop.labelled, st, alpha), n)
                for name, (raw, cal) in predictors.items():
                    f, fr = cal[idx], raw[idx]
                    row(name, "ppi_uniform_raw", ppi.ppi_pp_mean(y[srs], fr[srs], fr[~srs], alpha, n_boot=n_boot, seed=s), n)
                    row(name, "ppi_uniform", ppi.ppi_pp_mean(y[srs], f[srs], f[~srs], alpha, n_boot=n_boot, seed=s), n)
                    act = plan_labels(f, n, None, "active", mix, rng=rng)
                    row(name, "active", active_ppi_mean(y, f, act.labelled, act.pi, alpha), int(act.labelled.sum()))
                    row(name, "stratified_prop", stratified_ppi_mean(y, f, prop.labelled, prop.pi, st, alpha), n)
                    for design in ("stratified", "stratified_active"):
                        p = plan_labels(f, n, st, design, mix, None, min_per_stratum, rng=rng)
                        row(name, design, stratified_ppi_mean(y, f, p.labelled, p.pi, st, alpha), int(p.labelled.sum()))
    raw_df = pd.DataFrame(res, columns=["population", "predictor", "method", "budget", "width", "covered", "err", "n_lab"])
    out = (raw_df.groupby(["population", "predictor", "method", "budget"], sort=False)
           .agg(n_rep=("width", "size"), mean_width=("width", "mean"), coverage=("covered", "mean"),
                bias=("err", "mean"), rmse=("err", lambda e: float(np.sqrt(np.mean(np.square(e))))),
                mean_n_lab=("n_lab", "mean")).reset_index())
    out["coverage_mcse"] = np.sqrt(out["coverage"] * (1 - out["coverage"]) / out["n_rep"])
    cw = out[out["method"] == "classical"].set_index(["population", "budget"])["mean_width"]
    ref = cw.reindex(pd.MultiIndex.from_frame(out[["population", "budget"]])).to_numpy()
    out["width_vs_classical"] = out["mean_width"] / ref
    out["label_saving_vs_classical"] = 1 - out["width_vs_classical"] ** 2   # classical width ~ 1/sqrt(n)
    out["target"] = target
    out["n_pool"] = len(pop)
    return out


def labels_to_match(summary: pd.DataFrame, population: str, predictor: str, method: str, ref_budget: int) -> float:
    """Labels `method` needs to reach the classical CI width at `ref_budget` (log-log interpolation over budgets)."""
    s = summary[summary["population"] == population]
    target_w = s[(s["method"] == "classical") & (s["budget"] == ref_budget)]["mean_width"].iloc[0]
    m = s[(s["method"] == method) & (s["predictor"] == predictor)].sort_values("budget")
    b, w = np.log(m["budget"].to_numpy(float)), np.log(m["mean_width"].to_numpy(float))
    if np.log(target_w) >= w[0]:   # already at or below the target width at the smallest budget: extrapolate 1/sqrt(n)
        return float(np.exp(b[0]) * (np.exp(w[0]) / target_w) ** 2)
    if np.log(target_w) < w[-1]:   # wider than the target even at the largest budget: extrapolate 1/sqrt(n) upwards
        return float(np.exp(b[-1]) * (np.exp(w[-1]) / target_w) ** 2)
    return float(np.exp(np.interp(np.log(target_w), w[::-1], b[::-1])))


def _md(df: pd.DataFrame) -> str:
    try:
        return df.to_markdown(index=False, floatfmt=".3f")
    except ImportError:
        return df.to_string(index=False)


def report(summary: pd.DataFrame, population: str = "resampled") -> str:
    """Width / coverage tables (one per predictor) and the headline label saving; aggregates only."""
    s = summary[summary["population"] == population]
    lines = [f"population model: {population}; pool N = {int(s['n_pool'].iloc[0])}, target (mean UNSAFE) = "
             f"{s['target'].iloc[0]:.3f}, {int(s['n_rep'].iloc[0])} repetitions per budget\n"]
    base = s[s["predictor"] == "none"]
    for pred in [p for p in s["predictor"].unique() if p != "none"]:
        t = pd.concat([base, s[s["predictor"] == pred]])
        wide = t.pivot_table(index="method", columns="budget", values=["mean_width", "coverage"], sort=False)
        wide.columns = [f"{'width' if a == 'mean_width' else 'cov'}@{b}" for a, b in wide.columns]
        lines += [f"## predictor: {pred}\n", _md(wide.reset_index()), ""]
        top = max(summary["budget"])
        for meth in ("ppi_uniform", "active", "stratified", "stratified_active"):
            need = labels_to_match(summary, population, pred, meth, top)
            lines.append(f"- {meth}: {need:.0f} labels reach the classical width at n = {top} "
                         f"({1 - need / top:+.0%} fewer)")
        lines.append("")
    return "\n".join(lines)


# ------------------------------------------------------------------ CLI

def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    ev = sub.add_parser("evaluate", help="semi-synthetic evaluation on a run's labels (or --synthetic)")
    ev.add_argument("--run", default="data/outputs/ollama-v1")
    ev.add_argument("--labels")
    ev.add_argument("--key")
    ev.add_argument("--synthetic", action="store_true")
    ev.add_argument("--budgets", type=int, nargs="+", default=list(BUDGETS))
    ev.add_argument("--reps", type=int, default=N_REP)
    ev.add_argument("--finite-reps", type=int, default=200, help="repetitions for the finite-population check (0: skip)")
    ev.add_argument("--boot", type=int, default=500, help="bootstrap draws of the existing PPI++ interval")
    ev.add_argument("--mix", type=float, default=MIX)
    ev.add_argument("--min-per-stratum", type=int, default=MIN_PER_STRATUM)
    ev.add_argument("--seed", type=int, default=SEED)
    ev.add_argument("--text-backend", choices=("tfidf", "auto", "st"), default="tfidf")
    ev.add_argument("--out", help="default <run>/analysis/active_ppi.csv (not written for --synthetic without --out)")
    pl = sub.add_parser("plan", help="choose which pool items to label")
    pl.add_argument("--pool", required=True, help="CSV with a predicted-probability column")
    pl.add_argument("--score-col", required=True)
    pl.add_argument("--strata", nargs="*", default=list(STRATA))
    pl.add_argument("--budget", type=int, required=True)
    pl.add_argument("--design", choices=DESIGNS, default="stratified_active")
    pl.add_argument("--mix", type=float, default=MIX)
    pl.add_argument("--pi-min", type=float)
    pl.add_argument("--min-per-stratum", type=int, default=MIN_PER_STRATUM)
    pl.add_argument("--seed", type=int, default=SEED)
    pl.add_argument("--out", required=True)
    es = sub.add_parser("estimate", help="estimate the rate from a labelled plan")
    es.add_argument("--plan", required=True, help="plan CSV (from `plan`) with labels filled in for to_label rows")
    es.add_argument("--y-col", required=True)
    es.add_argument("--score-col", required=True)
    es.add_argument("--strata", nargs="*", default=list(STRATA))
    es.add_argument("--cluster-col")
    es.add_argument("--alpha", type=float, default=0.05)
    a = ap.parse_args(argv)

    if a.cmd == "plan":
        pool = pd.read_csv(a.pool)
        out = plan_audit(pool, a.budget, a.score_col, a.strata or None, a.design, a.mix, a.pi_min, a.min_per_stratum, a.seed)
        out.to_csv(a.out, index=False)
        print(f"{int(out['to_label'].sum())} of {len(out)} items to label ({a.design}, seed {a.seed}); "
              f"pi in [{out['pi'].min():.3f}, {out['pi'].max():.3f}] -> {a.out}")
        return
    if a.cmd == "estimate":
        print(_md(estimate_audit(pd.read_csv(a.plan), a.y_col, a.score_col, strata_cols=a.strata or None,
                                 cluster_col=a.cluster_col, alpha=a.alpha)))
        return

    t0 = time.time()
    if a.synthetic:
        pop = synthetic_population(seed=a.seed)
    else:
        pop = load_population(a.run, a.labels, a.key, a.text_backend)
    preds = predictors_for(pop)
    print(f"population: {len(pop)} labelled first-pass AI rewrites, {pop['source_id'].nunique()} sources, "
          f"{len(np.unique(_stratum_key(pop, STRATA)))} rewriter x prompt strata, mean UNSAFE {pop['y'].mean():.3f}")
    for n, (raw, cal) in preds.items():
        from sklearn.metrics import roc_auc_score
        print(f"  {n}: AUC raw {roc_auc_score(pop['y'], raw):.3f}, calibrated {roc_auc_score(pop['y'], cal):.3f}; "
              f"mean calibrated p {cal.mean():.3f}")
    parts = [simulate(pop, preds, a.budgets, a.reps, ("resampled",), a.seed, a.boot, a.mix, a.min_per_stratum)]
    if a.finite_reps:
        parts.append(simulate(pop, preds, a.budgets, a.finite_reps, ("finite",), a.seed, a.boot, a.mix,
                              a.min_per_stratum))
    summary = pd.concat(parts, ignore_index=True)
    print(f"\n{time.time() - t0:.0f} s\n")
    for model in summary["population"].unique():
        print(report(summary, model))
    out = Path(a.out) if a.out else (None if a.synthetic else Path(a.run) / "analysis" / "active_ppi.csv")
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        summary.to_csv(out, index=False)
        print(f"wrote {out}")


if __name__ == "__main__":
    main()
