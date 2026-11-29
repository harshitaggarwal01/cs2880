import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from review_extras import _codes, ltt_trained  # noqa: E402


class ReviewExtrasTest(unittest.TestCase):
    def test_codes_parsing(self):
        self.assertEqual(_codes("COND_OMIT, SOLVABILITY_CHANGE"), {"COND_OMIT", "SOLVABILITY_CHANGE"})
        self.assertEqual(_codes(float("nan")), set())

    def test_ltt_trained_informative_score_passes_some(self):
        rng = np.random.default_rng(0)
        n = 600
        unsafe = (rng.random(n) < 0.2).astype(int)
        good = np.clip(unsafe * 0.8 + rng.normal(0, 0.15, n), 0, 1)      # separates unsafe from safe
        noise = rng.random(n)                                             # carries no information
        car = pd.DataFrame({"output_id": [f"o{i}" for i in range(n)], "source_id": [f"s{i // 3}" for i in range(n)],
                            "unsafe": unsafe, "score_trained": good, "score_checker": noise})
        res = ltt_trained(car, n_splits=20, alphas=(0.05,)).set_index(["score", "method"])
        self.assertGreater(res.loc[("score_trained", "crc"), "pass_rate_mean"], 0.3)
        self.assertLess(res.loc[("score_trained", "crc"), "unsafe_and_passed_mean"], 0.05 + 0.02)
        self.assertLess(res.loc[("score_checker", "crc"), "pass_rate_mean"],
                        res.loc[("score_trained", "crc"), "pass_rate_mean"])


if __name__ == "__main__":
    unittest.main()
