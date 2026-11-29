"""Run: python -m unittest tests.test_inspection_game -v   (offline; synthetic rates, plus read-only checks of the
aggregate analysis CSVs when they are present)"""
import itertools
import math
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from inspection_game import (Checker, Confusion, Rates, analyse, audit_value, boot_margins,  # noqa: E402
                             leadership, load_checkers, margin_closed_form_common, min_audit_rate, nash, outcomes,
                             synthetic_checkers)

ANALYSIS = ROOT / "data" / "outputs" / "ollama-v1" / "analysis"


def rates(u_c=0.2, r_c=1.0, a_c=0.0, u_n=0.9, r_n=1.0, a_n=0.0):
    return Rates(u_c, r_c, a_c, u_n, r_n, a_n)


def pstar(rt, bf=0.1, phi=1.0):
    return min_audit_rate(bf, rt.margin(phi))


class ClosedForm(unittest.TestCase):
    def test_perfect_checker_is_b_over_F_delta_u(self):
        rt = rates()
        for phi in (0.0, 0.5, 1.0):
            for bf in (0.01, 0.1, 0.5):
                self.assertAlmostEqual(pstar(rt, bf, phi), bf / (0.9 - 0.2), places=12)

    def test_condition_independent_errors_give_youden_factor(self):
        rt = rates(r_c=0.8, a_c=0.1, r_n=0.8, a_n=0.1)
        self.assertAlmostEqual(rt.margin(1.0), 0.7 * (0.8 - 0.1), places=12)      # Youden's J
        self.assertAlmostEqual(rt.margin(0.0), 0.7 * 0.8, places=12)              # recall only
        for phi in (0.0, 0.3, 1.0):
            self.assertAlmostEqual(rt.margin(phi), margin_closed_form_common(0.7, 0.8, 0.1, phi), places=12)

    def test_confusion_and_rates_agree(self):
        rng = np.random.default_rng(0)
        for _ in range(50):
            cc, cn = (Confusion(*map(int, rng.integers(1, 60, 4))) for _ in range(2))
            ch = Checker("x", "x", cc, cn)
            for phi in (0.0, 0.4, 1.0):
                self.assertAlmostEqual(ch.margin(phi), ch.rates.margin(phi), places=12)

    def test_flag_everything(self):
        rt = rates(a_c=1.0, a_n=1.0)
        self.assertEqual(pstar(rt, 0.1, 1.0), math.inf)                           # flags carry no information
        self.assertAlmostEqual(pstar(rt, 0.1, 0.0), 0.1 / 0.7, places=12)        # human confirmation restores it

    def test_careful_penalty_is_recall_over_precision(self):
        c = Confusion(tp=25, fn=44, fp=89, tn=152)
        self.assertAlmostEqual(c.penalised(1.0), c.u * c.recall / c.precision, places=12)
        fa_share = (c.fp / c.n) / c.penalised(1.0)
        self.assertAlmostEqual(fa_share, 1 - c.precision, places=12)


class Monotonicity(unittest.TestCase):
    grid = np.linspace(0.05, 0.95, 10)

    def assertMonotone(self, values, increasing, strict=True):
        d = np.diff(values)
        if strict:
            self.assertTrue(np.all(d > 0) if increasing else np.all(d < 0), values)
        else:
            self.assertTrue(np.all(d >= -1e-12) if increasing else np.all(d <= 1e-12), values)

    def test_decreasing_in_one_line_recall(self):
        for phi in (0.0, 1.0):
            self.assertMonotone([pstar(rates(r_c=0.3, a_c=0.1, r_n=r, a_n=0.2), phi=phi) for r in self.grid], False)

    def test_increasing_in_careful_recall(self):
        # catching careful-prompt failures penalises the careful vendor and shrinks the margin
        for phi in (0.0, 1.0):
            self.assertMonotone([pstar(rates(r_c=r, a_c=0.1, r_n=0.95, a_n=0.2), phi=phi) for r in self.grid], True)

    def test_careful_false_alarms_matter_only_if_penalised(self):
        self.assertMonotone([pstar(rates(r_c=0.3, a_c=a, r_n=0.95), phi=1.0) for a in self.grid], True)
        self.assertMonotone([pstar(rates(r_c=0.3, a_c=a, r_n=0.95), phi=0.5) for a in self.grid], True)
        vals = [pstar(rates(r_c=0.3, a_c=a, r_n=0.95), phi=0.0) for a in self.grid]
        self.assertTrue(np.allclose(vals, vals[0]))

    def test_one_line_false_alarms_widen_margin_when_penalised(self):
        self.assertMonotone([pstar(rates(r_c=0.3, a_c=0.1, r_n=0.95, a_n=a), phi=1.0) for a in self.grid], False)

    def test_common_rates(self):
        self.assertMonotone([pstar(rates(r_c=r, r_n=r, a_c=0.1, a_n=0.1)) for r in self.grid[2:]], False)
        self.assertMonotone([pstar(rates(r_c=0.9, r_n=0.9, a_c=a, a_n=a)) for a in self.grid[:8]], True)

    def test_linear_in_b_over_F(self):
        rt = rates(r_c=0.3, a_c=0.1, r_n=0.95, a_n=0.4)
        self.assertAlmostEqual(pstar(rt, 0.3) / pstar(rt, 0.1), 3.0, places=12)
        self.assertMonotone([pstar(rt, b / F) for b, F in ((1, 40), (1, 20), (1, 10))], True)


class EdgeCases(unittest.TestCase):
    def test_no_benefit_needs_no_audit(self):
        self.assertEqual(min_audit_rate(0.0, 0.5), 0.0)

    def test_not_deterrable(self):
        self.assertGreater(min_audit_rate(0.8, 0.5), 1.0)
        self.assertEqual(min_audit_rate(0.1, 0.0), math.inf)
        self.assertEqual(min_audit_rate(0.1, -0.2), math.inf)
        self.assertEqual(pstar(rates(u_c=0.5, u_n=0.5)), math.inf)                # careful no safer: nothing to buy

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            min_audit_rate(-0.1, 0.5)
        with self.assertRaises(ValueError):
            rates(r_c=1.2)
        with self.assertRaises(ValueError):
            Confusion(1, -1, 0, 3)
        with self.assertRaises(ValueError):
            Confusion(0, 0, 0, 0)

    def test_no_unsafe_items_gives_finite_rates(self):
        rt = Rates.from_confusions(Confusion(0, 0, 3, 97), Confusion(90, 0, 5, 5))
        self.assertEqual(rt.r_c, 0.0)
        self.assertAlmostEqual(rt.margin(1.0), 0.95 - 0.03, places=12)

    def test_best_case_margin_bounds_margin(self):
        for c in synthetic_checkers():
            for phi in (0.0, 1.0):
                self.assertGreaterEqual(c.best_case_margin(phi), c.margin(phi) - 1e-12)


class Equilibrium(unittest.TestCase):
    rt = rates(u_c=0.22, r_c=0.3, a_c=0.1, u_n=0.92, r_n=0.98, a_n=0.6)

    def test_mixed_equilibrium_closed_form_and_indifference(self):
        bf, kappa, phi, lam = 0.2, 0.3, 1.0, 0.5
        e = nash(self.rt, bf, kappa, phi, lam)
        gC, gN = audit_value(self.rt, "C", lam), audit_value(self.rt, "N", lam)
        self.assertEqual(e["regime"], "mixed")
        self.assertAlmostEqual(e["p"], bf / self.rt.margin(phi), places=12)
        self.assertAlmostEqual(e["q"], (kappa - gC) / (gN - gC), places=12)
        # vendor indifferent at p (payoffs in units of F): b/F - p pi_N = -p pi_C
        self.assertAlmostEqual(bf - e["p"] * self.rt.penalised("N", phi), -e["p"] * self.rt.penalised("C", phi), 12)
        # district indifferent at q: expected audit value equals the audit cost
        self.assertAlmostEqual(e["q"] * gN + (1 - e["q"]) * gC, kappa, places=12)

    def test_inspection_paradox(self):
        # in the mixed equilibrium corner-cutting q does not depend on b/F, and the audit rate not on kappa
        qs = [nash(self.rt, bf, 0.3, 1.0)["q"] for bf in (0.05, 0.2, 0.5)]
        ps = [nash(self.rt, 0.2, k, 1.0)["p"] for k in (0.1, 0.3, 0.6)]
        self.assertTrue(np.allclose(qs, qs[0]) and np.allclose(ps, ps[0]))

    def test_corners(self):
        gC, gN = audit_value(self.rt, "C"), audit_value(self.rt, "N")
        e = nash(self.rt, 0.2, gC / 2, 1.0)
        self.assertEqual((e["p"], e["q"]), (1.0, 0.0))
        e = nash(self.rt, 0.2, (gN + 1) / 2, 1.0)
        self.assertEqual((e["p"], e["q"]), (0.0, 1.0))
        e = nash(self.rt, 2.0, 0.3, 1.0)                                          # b/F above the margin
        self.assertEqual((e["p"], e["q"], e["regime"]), (1.0, 1.0, "undeterrable; audit all"))

    def test_leadership_never_worse_than_nash(self):
        rng = np.random.default_rng(1)
        for _ in range(300):
            u_c, u_n = sorted(rng.uniform(0.02, 0.98, 2))
            rt = Rates(u_c, rng.uniform(), rng.uniform(0, 0.5), u_n, rng.uniform(0.5, 1), rng.uniform())
            for bf, kappa, phi, lam in itertools.product((0.05, 0.4, 1.5), (0.02, 0.3, 0.9), (0.0, 1.0), (0.0, 0.5)):
                try:
                    ne = nash(rt, bf, kappa, phi, lam)
                except ValueError:                                                 # G_N <= G_C: outside the model
                    continue
                ld = leadership(rt, bf, kappa, phi, lam)
                self.assertLessEqual(ld["loss"], ne["loss"] + 1e-12)

    def test_leadership_commits_to_pstar(self):
        ld = leadership(self.rt, 0.2, 0.3, 1.0)
        self.assertEqual(ld["effort"], "careful")
        self.assertAlmostEqual(ld["p"], 0.2 / self.rt.margin(1.0), places=12)

    def test_outcomes_accounting(self):
        unsafe, delivered = outcomes(rates(), 1.0, 0.0)                           # perfect checker, audit all
        self.assertEqual((unsafe, delivered), (0.0, 0.8))
        unsafe, delivered = outcomes(rates(a_c=1.0, a_n=1.0), 1.0, 1.0)           # flag all: nothing ships
        self.assertEqual((unsafe, delivered), (0.0, 0.0))

    def test_model_domain(self):
        with self.assertRaises(ValueError):
            nash(rates(u_c=0.5, u_n=0.6, r_c=1.0, r_n=0.1), 0.1, 0.1, 1.0)


class Bootstrap(unittest.TestCase):
    ch = Checker("x", "x", Confusion(25, 44, 89, 152), Confusion(277, 0, 23, 0))

    def test_ci_brackets_point_and_is_reproducible(self):
        a, b = boot_margins(self.ch, b=2000, seed=7), boot_margins(self.ch, b=2000, seed=7)
        for phi in (0.0, 1.0):
            np.testing.assert_array_equal(a[phi], b[phi])
            lo, hi = np.quantile(a[phi], [0.025, 0.975])
            self.assertLess(lo, self.ch.margin(phi))
            self.assertGreater(hi, self.ch.margin(phi))
            self.assertAlmostEqual(a[phi].mean(), self.ch.margin(phi), delta=0.01)   # margin is linear in counts

    def test_degenerate_counts_have_no_spread(self):
        ch = Checker("d", "d", Confusion(0, 0, 0, 50), Confusion(50, 0, 0, 0))
        for phi, m in boot_margins(ch, b=200).items():
            self.assertTrue(np.all(m == 1.0))


class Tables(unittest.TestCase):
    def test_synthetic_tables(self):
        out = analyse(synthetic_checkers(), b=300)
        self.assertEqual(set(out["table"]), {"margin", "threshold", "equilibrium"})
        t = out[out["table"] == "threshold"]
        m = out[out["table"] == "margin"].set_index(["checker", "phi"])["margin"]
        for _, r in t.iterrows():
            self.assertAlmostEqual(r["pstar"], min_audit_rate(r["b_over_F"], m[(r["checker"], r["phi"])]), places=12)
            self.assertLessEqual(r["pstar_lo"], r["pstar"] + 1e-12)
            self.assertLessEqual(r["pstar"], r["pstar_hi"] + 1e-12)
            self.assertLessEqual(r["pstar_best_case"], r["pstar"] + 1e-12)
        # the low-precision, high-careful-recall checker has the smaller margin, so it needs more audits
        self.assertLess(m[("sensitive", 1.0)], m[("precise", 1.0)])
        self.assertLess(m[("sensitive", 0.0)], m[("precise", 0.0)])


@unittest.skipUnless((ANALYSIS / "layer_ablations.csv").exists(), "aggregate analysis CSVs not present")
class RealAggregates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.checkers, cls.units, cls.problems = load_checkers(ANALYSIS)
        cls.by = {(c.key, c.label_reading): c for c in cls.checkers}

    def test_sources_consistent(self):
        self.assertEqual(self.problems, [])
        self.assertEqual(self.units, {"careful": (310, 69), "naive": (300, 277)})

    def test_one_line_rule_layer_matches_report(self):
        # FINAL_REPORT 5.3: rules reject 276 of 277 unsafe and 21 of 23 safe one-line rewrites
        n = self.by[("rules_reject", "strict")].naive
        self.assertEqual((n.tp, n.unsafe, n.fp, n.fp + n.tn), (276, 277, 21, 23))

    def test_careful_counts(self):
        self.assertEqual(self.by[("learned", "strict")].careful.tp, 55)
        self.assertEqual(self.by[("sol_v2s", "strict")].careful.tp, 67)
        self.assertEqual(self.by[("sol_v1", "strict")].careful.tp, 15)
        self.assertFalse(self.by[("learned", "strict")].naive_measured)

    def test_lenient_reading_leaves_flag_margin_unchanged(self):
        for key in ("qwen_judge", "sol_v1", "sol_v2s", "sol_v2f"):
            s, l = self.by[(key, "strict")], self.by[(key, "lenient_if")]
            self.assertAlmostEqual(s.margin(1.0), l.margin(1.0), places=12)       # flags do not depend on labels
            self.assertEqual(l.careful.unsafe, 15)


if __name__ == "__main__":
    unittest.main()
