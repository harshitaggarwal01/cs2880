"""Run: python -m unittest tests.test_active_ppi -v   (offline; planted data only, about half a minute)

The synthetic data is CONSTRUCTED for software testing. Nothing here is a measured model failure rate.
"""
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import ppi  # noqa: E402
from active_ppi import (Estimate, active_ppi_mean, allocate, calibrate, estimate_audit,  # noqa: E402
                        inclusion_probs, leave_group_out_calibration, plan_audit, plan_labels, predictors_for,
                        sample_fixed, simulate, stratified_classical_mean, stratified_ppi_mean, synthetic_population)
from scipy.stats import norm  # noqa: E402

BASE = np.array([-2.0, -0.7, 0.3, 1.8])        # per-stratum logits of the planted UNSAFE rate
SIZES = (400, 300, 300, 200)
Z = norm.ppf(0.975)


def _sig(x):
    return 1 / (1 + np.exp(-x))


def planted(seed, sizes=SIZES, shift=0.0):
    """Fixed stratum sizes; y ~ Bernoulli(sigmoid(b_h + 1.5 x)); an imperfect, miscalibrated score (+ shift)."""
    rng = np.random.default_rng(seed)
    h = np.repeat(np.arange(len(sizes)), sizes)
    x = rng.normal(size=len(h))
    y = (rng.random(len(h)) < _sig(BASE[h] + 1.5 * x)).astype(float)
    score = np.clip(_sig(0.8 * BASE[h] + 1.3 * x + rng.normal(0, 0.7, len(h))) + shift, 0, 1)
    return h.astype(str), y, score


def superpop_mean(sizes=SIZES):
    """Exact E[y] of `planted` (Gauss-Hermite quadrature over x ~ N(0, 1))."""
    t, w = np.polynomial.hermite.hermgauss(80)
    per = [np.sum(w * _sig(b + 1.5 * np.sqrt(2) * t)) / np.sqrt(np.pi) for b in BASE[: len(sizes)]]
    return float(np.dot(sizes, per) / np.sum(sizes))


def estimate(design, y, f, h, n, rng, **kw):
    p = plan_labels(f, n, h, design, rng=rng)
    if design in ("uniform", "active"):
        return active_ppi_mean(y, f, p.labelled, p.pi, **kw)
    return stratified_ppi_mean(y, f, p.labelled, p.pi, h, **kw)


class TestPlanner(unittest.TestCase):
    def setUp(self):
        self.p = np.random.default_rng(1).beta(0.7, 1.5, 1000)

    def test_inclusion_probs_budget_floor_cap(self):
        for budget in (10, 100, 500, 900):
            pi = inclusion_probs(self.p, budget, mix=0.2)
            self.assertAlmostEqual(pi.sum(), budget, places=6)
            self.assertGreaterEqual(pi.min(), 0.2 * budget / len(pi) - 1e-12)   # the uniform floor
            self.assertLessEqual(pi.max(), 1.0)
        self.assertEqual(inclusion_probs(self.p, 900).max(), 1.0)               # caps bind and the budget still holds
        pi = inclusion_probs(self.p, 100, mix=0.0, pi_min=0.05)
        self.assertGreaterEqual(pi.min(), 0.05 - 1e-12)
        self.assertAlmostEqual(pi.sum(), 100, places=6)
        with self.assertRaises(ValueError):                                     # 1000 * 0.2 > 100: infeasible floor
            inclusion_probs(self.p, 100, pi_min=0.2)
        u = np.sqrt(self.p * (1 - self.p))                                      # more uncertain -> more likely labelled
        pi = inclusion_probs(self.p, 100)
        self.assertGreater(pi[u > np.quantile(u, 0.8)].mean(), pi[u < np.quantile(u, 0.2)].mean())
        np.testing.assert_allclose(inclusion_probs(np.zeros(50), 10), 0.2)       # a raw 0/1 flag carries no u: uniform

    def test_sample_fixed_size_and_marginals(self):
        pi = inclusion_probs(self.p[:60], 15)
        rng = np.random.default_rng(2)
        draws = np.array([sample_fixed(pi, rng) for _ in range(20000)])
        self.assertTrue((draws.sum(axis=1) == 15).all())
        se = np.sqrt(pi * (1 - pi) / len(draws))
        self.assertLess(np.max(np.abs(draws.mean(axis=0) - pi) / np.maximum(se, 1e-9)), 4.5)
        ones = np.r_[np.ones(3), np.full(10, 0.2)]                              # pi = 1 items are always labelled
        self.assertTrue(all(sample_fixed(ones, rng)[:3].all() for _ in range(50)))

    def test_allocate(self):
        strata = np.repeat(["a", "b", "c", "d"], [100, 50, 3, 200])
        n_h = allocate(strata, 60, min_per_stratum=5)
        self.assertEqual(sum(n_h.values()), 60)
        self.assertEqual(n_h["c"], 3)                                           # capped at N_h
        self.assertTrue(all(v >= 5 for k, v in n_h.items() if k != "c"))
        with self.assertRaises(ValueError):
            allocate(strata, 10, min_per_stratum=5)

    def test_plan_seeded_budget_and_strata(self):
        h, _, score = planted(3)
        for design in ("uniform", "active", "stratified", "stratified_prop", "stratified_active"):
            a = plan_labels(score, 120, h, design, seed=7)
            b = plan_labels(score, 120, h, design, seed=7)
            c = plan_labels(score, 120, h, design, seed=8)
            self.assertEqual(int(a.labelled.sum()), 120, design)
            np.testing.assert_array_equal(a.labelled, b.labelled)
            self.assertFalse((a.labelled == c.labelled).all(), design)
            self.assertTrue(((a.pi > 0) & (a.pi <= 1)).all())
            if a.n_h is not None:
                for k, v in a.n_h.items():
                    self.assertEqual(int(a.labelled[h == k].sum()), v)
                    self.assertGreaterEqual(v, 5)
        pool = pd.DataFrame({"generator": h, "transformation": "plain", "p": score})
        out = plan_audit(pool, 80, "p", ("generator", "transformation"), seed=1)
        self.assertEqual(int(out["to_label"].sum()), 80)
        self.assertIn("pi", out)


class TestEstimators(unittest.TestCase):
    def test_unbiased_planted(self):
        """Finite pool, labels drawn again and again: mean estimate = pool mean, even for a shifted (biased) predictor."""
        h, y, score = planted(4, shift=0.15)
        theta = y.mean()
        rng = np.random.default_rng(5)
        errs = {k: [] for k in ("active_lam1", "active_tuned", "stratified_active_lam1", "stratified_active_tuned")}
        for _ in range(1500):
            p = plan_labels(score, 100, None, "active", rng=rng)
            errs["active_lam1"].append(active_ppi_mean(y, score, p.labelled, p.pi, lam=1.0).est - theta)
            errs["active_tuned"].append(active_ppi_mean(y, score, p.labelled, p.pi).est - theta)
            q = plan_labels(score, 100, h, "stratified_active", rng=rng)
            errs["stratified_active_lam1"].append(stratified_ppi_mean(y, score, q.labelled, q.pi, h, lam=1.0).est - theta)
            errs["stratified_active_tuned"].append(stratified_ppi_mean(y, score, q.labelled, q.pi, h).est - theta)
        for k, e in errs.items():
            e = np.asarray(e)
            mcse = e.std() / np.sqrt(len(e))
            self.assertLess(abs(e.mean()), 3.5 * mcse + (0.003 if "tuned" in k else 0.0), k)
        self.assertGreater(abs(score.mean() - theta), 0.1)                     # the predictor alone is badly biased

    def test_reduces_to_classical(self):
        h, y, score = planted(6)
        rng = np.random.default_rng(7)
        p = plan_labels(score, 150, None, "uniform", rng=rng)
        c_est, c_lo, c_hi = ppi.classical_mean(y[p.labelled])
        e = active_ppi_mean(y, np.full(len(y), 0.3), p.labelled, p.pi)          # constant predictor: exact
        self.assertAlmostEqual(e.est, c_est, places=12)
        self.assertAlmostEqual(e.hi - e.lo, c_hi - c_lo, places=10)
        q = plan_labels(score, 150, h, "stratified_prop", rng=rng)
        s = stratified_ppi_mean(y, np.full(len(y), 0.3), q.labelled, q.pi, h)
        sc = stratified_classical_mean(y, q.labelled, h)
        self.assertAlmostEqual(s.est, sc.est, places=12)
        self.assertAlmostEqual(s.se, sc.se, places=10)
        diffs, ratios = [], []                                                  # uninformative noise predictor: close
        for _ in range(300):
            p = plan_labels(score, 150, None, "uniform", rng=rng)
            noise = rng.random(len(y))
            c_est, c_lo, c_hi = ppi.classical_mean(y[p.labelled])
            e = active_ppi_mean(y, noise, p.labelled, p.pi)
            diffs.append(abs(e.est - c_est))
            ratios.append((e.hi - e.lo) / (c_hi - c_lo))
        self.assertLess(np.mean(diffs), 0.003)
        self.assertLess(abs(np.mean(ratios) - 1), 0.03)

    def test_uniform_design_is_ppipp(self):
        """Uniform pi with a fixed sample size: the active estimator is exactly PPI++ (when lam is not clipped)."""
        h, y, score = planted(8)
        rng = np.random.default_rng(9)
        checked = 0
        for _ in range(20):
            p = plan_labels(score, 200, None, "uniform", rng=rng)
            e = active_ppi_mean(y, score, p.labelled, p.pi)
            if 0 < e.lam < 1:
                q = ppi.ppi_pp_mean(y[p.labelled], score[p.labelled], score[~p.labelled], n_boot=50)
                self.assertAlmostEqual(e.est, q[0], places=10)
                checked += 1
        self.assertGreater(checked, 10)

    def test_coverage_superpopulation(self):
        """Fresh planted pool per repetition, target = exact super-population mean: coverage near 95%."""
        theta = superpop_mean()
        rng = np.random.default_rng(10)
        cov = {d: [] for d in ("uniform", "active", "stratified", "stratified_active")}
        for r in range(400):
            h, y, score = planted(1000 + r)
            for d in cov:
                e = estimate(d, y, score, h, 150, rng)
                cov[d].append(e.lo <= theta <= e.hi)
        for d, c in cov.items():
            self.assertGreater(np.mean(c), 0.915, d)
            self.assertLess(np.mean(c), 0.985, d)

    def test_active_narrower_than_uniform_with_good_predictor(self):
        rng = np.random.default_rng(11)
        w = {d: [] for d in ("uniform", "active", "stratified_active")}
        for r in range(100):
            h, y, score = planted(2000 + r)
            for d in w:
                e = estimate(d, y, score, h, 150, rng)
                w[d].append(e.hi - e.lo)
        cr = []
        for r in range(100):
            h, y, score = planted(3000 + r)
            c = ppi.classical_mean(y[plan_labels(score, 150, None, "uniform", rng=rng).labelled])
            cr.append(c[2] - c[1])
        self.assertLess(np.mean(w["uniform"]), np.mean(cr))
        self.assertLess(np.mean(w["stratified_active"]), np.mean(w["uniform"]))

    def test_cluster_robust_se(self):
        h, y, score = planted(12)
        p = plan_labels(score, 200, None, "active", seed=1)
        iid = active_ppi_mean(y, score, p.labelled, p.pi)
        single = active_ppi_mean(y, score, p.labelled, p.pi, cluster=np.arange(len(y)))
        self.assertAlmostEqual(single.se ** 2, iid.se ** 2 * len(y) / (len(y) - 1), places=12)
        y2, s2, lab2, pi2 = (np.repeat(a, 2) for a in (y, score, p.labelled, p.pi))   # every item duplicated
        dup = active_ppi_mean(y2, s2, lab2, pi2, cluster=np.repeat(np.arange(len(y)), 2))
        self.assertGreater(dup.se / active_ppi_mean(y2, s2, lab2, pi2).se, 1.3)

    def test_input_errors(self):
        h, y, score = planted(13)
        p = plan_labels(score, 50, h, "stratified_prop", seed=0)
        bad_pi = p.pi.copy()
        bad_pi[np.flatnonzero(p.labelled)[0]] = 0.0
        with self.assertRaises(ValueError):
            active_ppi_mean(y, score, p.labelled, bad_pi)
        y_nan = y.copy()
        y_nan[np.flatnonzero(p.labelled)[0]] = np.nan
        with self.assertRaises(ValueError):
            active_ppi_mean(y_nan, score, p.labelled, p.pi)
        one = np.zeros(len(y), dtype=bool)
        one[np.flatnonzero(h == "0")[0]] = True
        one[np.flatnonzero(h != "0")[:40]] = True
        with self.assertRaises(ValueError):                                    # a stratum with one label
            stratified_ppi_mean(y, score, one, 0.1, h)
        y_unl = np.where(p.labelled, y, np.nan)                                # NaN where unlabelled is fine
        self.assertIsInstance(active_ppi_mean(y_unl, score, p.labelled, p.pi), Estimate)

    def test_everything_labelled(self):
        h, y, score = planted(14)
        e = active_ppi_mean(y, score, np.ones(len(y), bool), 1.0)
        self.assertAlmostEqual(e.est, y.mean(), places=12)


class TestCalibrationAndEvaluation(unittest.TestCase):
    def test_calibrate(self):
        h, y, score = planted(15)
        grid = np.linspace(0.05, 0.95, 10)
        p = calibrate(score, y, grid, h, np.full(10, "1"))
        self.assertTrue(((p > 0) & (p < 1)).all())
        self.assertTrue((np.diff(p) > 0).all())
        cal = leave_group_out_calibration(score, y, h, None)
        y2 = y.copy()
        y2[h == "0"] = 1 - y2[h == "0"]                                         # group 0's own labels must not matter
        cal2 = leave_group_out_calibration(score, y2, h, None)
        np.testing.assert_allclose(cal[h == "0"], cal2[h == "0"])

    def test_simulate_and_audit_roundtrip(self):
        pop = synthetic_population(seed=1)
        preds = predictors_for(pop)
        out = simulate(pop, preds, budgets=(60,), n_rep=4, models=("resampled", "finite"), n_boot=50)
        methods = {"classical", "classical_stratified", "ppi_uniform_raw", "ppi_uniform", "active", "stratified",
                   "stratified_prop", "stratified_active"}
        self.assertEqual(set(out["method"]), methods)
        self.assertTrue(((out["coverage"] >= 0) & (out["coverage"] <= 1)).all())
        self.assertTrue((out["mean_n_lab"] == 60).all())
        self.assertTrue(np.isfinite(out["label_saving_vs_classical"]).all())
        self.assertNotIn("output_id", out.columns)
        pool = pop.assign(p=preds["learned_score"][1])
        plan = plan_audit(pool, 60, "p", ("generator", "transformation"), seed=3)
        plan["UNSAFE"] = np.where(plan["to_label"], plan["y"], np.nan)
        est = estimate_audit(plan, "UNSAFE", "p", cluster_col="source_id")
        self.assertEqual(list(est["estimator"][:2]), ["active_ppi", "stratified_ppi"])
        self.assertTrue(np.isfinite(est["est"]).all())
        self.assertTrue((est.loc[:1, "lo"] < pop["y"].mean() + 0.3).all())


if __name__ == "__main__":
    unittest.main()
