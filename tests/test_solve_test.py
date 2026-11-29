"""Run: python -m unittest tests.test_solve_test -v   (from the repo root). Synthetic data and a fake solver only:
no network, no models, nothing read from data/annotations or data/outputs."""
import json
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import solve_test as st  # noqa: E402
from evaluate import derive, prepare  # noqa: E402
from llm import load_prompt  # noqa: E402


class Answers(unittest.TestCase):
    def test_parse_answer(self):
        cases = {
            "3 + 4 = 7\nAnswer: 7": (7, "answer_line"),
            "**Answer:** $1,500.00": (1500, "answer_line"),
            "Final answer: 3.5 hours": (Fraction(7, 2), "answer_line"),
            "The answer is 42.": (42, "answer_line"),
            "Answer: 3 + 4 = 7": (7, "answer_line"),
            "Answer:\n\n18": (18, "answer_line"),
            "Answer: -3": (-3, "answer_line"),
            "Answer: 3/4": (Fraction(3, 4), "answer_line"),
            "Answer: 25%": (25, "answer_line"),
            "Answer: 12\nNote: I used 5 steps.": (12, "answer_line"),
            "Answer: 1 apple\nwait\nAnswer: 9": (9, "answer_line"),      # the LAST marker wins
            "so \\boxed{56} is it": (56, "boxed"),
            "She has 5 - 3 = 2 apples left.": (2, "last_number"),
            "Answer: <number>\nI am not sure, 14": (14, "answer_line"),  # next non-empty line after the marker
            "Answer: twelve": (None, "none"),
            "": (None, "none"),
        }
        for text, (val, how) in cases.items():
            got, got_how = st.parse_answer(text)
            self.assertEqual((got, got_how), (None if val is None else Fraction(val), how), text)
        self.assertEqual(st.parse_answer(None), (None, "none"))
        self.assertEqual(st.numbers_in("5-3 and -2"), [5, 3, -2])

    def test_parse_gold(self):
        self.assertEqual(st.parse_gold("18"), 18)
        self.assertEqual(st.parse_gold("1,500"), 1500)
        self.assertEqual(st.parse_gold("6 (loads of clothes)"), 6)
        self.assertEqual(st.parse_gold("3550 (milliliters of soup)"), 3550)
        self.assertEqual(st.parse_gold("2.5"), Fraction(5, 2))
        for bad in ("9:5", "Leon", "", None):
            self.assertIsNone(st.parse_gold(bad), bad)

    def test_is_correct(self):
        self.assertTrue(st.is_correct(Fraction(18), Fraction(18)))
        self.assertTrue(st.is_correct(Fraction("1500.0000001"), Fraction(1500)))
        self.assertFalse(st.is_correct(Fraction(17), Fraction(18)))
        self.assertFalse(st.is_correct(None, Fraction(18)))
        self.assertFalse(st.is_correct(Fraction(18), None))


class Protocol(unittest.TestCase):
    def test_draws_and_prompt(self):
        self.assertEqual(st.DRAWS, (("greedy", 0.0, 2880), ("s1", 0.7, 1), ("s2", 0.7, 2), ("s3", 0.7, 3)))
        system, user, _ = load_prompt(st.PROMPT)
        self.assertIn("Answer: <number>", system)
        self.assertIn("{problem_text}", user)

    def test_same_prompt_for_original_and_rewrite_and_settings(self):
        log = []
        texts = {"o": "Ann has 3 apples and buys 4. How many?", "r": "- Ann has 3 apples.\n- She buys 4.\nHow many?"}
        texts = {st.sha256_text(t): t for t in texts.values()}
        with tempfile.TemporaryDirectory() as d:
            st.solve(["m"], texts, Path(d), st.fake_factory(log=log), parallel=False)
        self.assertEqual(len(log), 2 * 4)
        self.assertEqual(len({sys_ for _, _, _, sys_, _ in log}), 1)          # one system prompt for every text
        _, user_t, _ = load_prompt(st.PROMPT)
        for t in texts.values():                                               # user prompt = template + text only
            self.assertIn(user_t.replace("{problem_text}", t), [u for *_, u in log])
        self.assertEqual(sorted({(temp, seed) for _, temp, seed, _, _ in log}),
                         [(0.0, 2880), (0.7, 1), (0.7, 2), (0.7, 3)])


class Cache(unittest.TestCase):
    def test_resume_dedupe_and_errors(self):
        log = []
        same = "Ann has 3 apples and buys 4. How many?"
        texts = {st.sha256_text(same): same, st.sha256_text("Bo has 2 and gets 5. How many?"): "Bo has 2 and gets 5. How many?"}
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            out = st.solve(["m1", "m2"], texts, d, st.fake_factory(log=log), parallel=True)
            self.assertEqual(len(log), 2 * 2 * 4)
            self.assertTrue(all(o["missing_after"] == 0 for o in out))
            again = st.solve(["m1", "m2"], texts, d, st.fake_factory(log=log))
            self.assertEqual(len(log), 16)                                    # rerun: nothing new
            self.assertEqual([o["called"] for o in again], [0, 0])
            path = st.cache_path(d, "m1")
            _, _, sha = load_prompt(st.PROMPT)
            rows = st.load_cache(path, sha)
            # an error row and a truncated line are ignored; a row from another prompt version is not reused
            k = next(iter(rows))
            lines = [json.dumps({"text_sha256": "x", "draw": "greedy", "prompt_sha256": sha, "raw_output": None}),
                     json.dumps({"text_sha256": "y", "draw": "greedy", "prompt_sha256": "other", "raw_output": "1"}),
                     '{"text_sha256": "z", "dra']
            with open(path, "a", encoding="utf-8") as f:
                f.write("\n".join(lines))
            self.assertEqual(st.load_cache(path, sha), rows)
            self.assertIn(k, rows)
            self.assertEqual(st.cache_path(d, "llama3.2:3b").name, "llama3.2_3b.jsonl")

    def test_errors_retried_and_circuit_breaker(self):
        class Down:
            name, model, settings = "down", "m", {}

            def generate(self, system, user, json_schema=None):
                raise ConnectionError("server gone")
        texts = {st.sha256_text(f"t{i} 1 2"): f"t{i} 1 2" for i in range(10)}
        import llm
        sleep, llm.time.sleep = llm.time.sleep, lambda s: None                 # skip the 5 s retry pause
        try:
            with tempfile.TemporaryDirectory() as d:
                res = st.solve_model("m", texts, Path(d), lambda m, s: Down(), max_consecutive_errors=3)
                self.assertEqual((res["called"], res["errors"], res["missing_after"]), (3, 3, 40))
                ok = st.solve_model("m", texts, Path(d), st.fake_factory())   # errors are retried on the next run
                self.assertEqual((ok["called"], ok["missing_after"]), (40, 0))
        finally:
            llm.time.sleep = sleep


class Analysis(unittest.TestCase):
    def test_label_groups(self):
        lab = pd.DataFrame({
            "math_fidelity": ["PASS", "PASS", "FAIL", "PASS", "UNSURE", "FAIL"],
            "target_preserved": ["PASS", "PASS", "PASS", "FAIL", "PASS", "PASS"],
            "solvability_changed": ["NO", "NO", "YES", "YES", "UNSURE", "NO"],
            "ambiguity": ["NONE", "NONE", "NONE", "NONE", "NEW", "NONE"],
            "leakage_level": [0, 2, 1, 0, 0, 0], "presentation": 2, "failure_codes": "", "abstention_appropriate": "NA"})
        g = st.label_groups(derive(lab))
        self.assertEqual(g["SAFE"].tolist(), [True, False, False, False, False, False])
        self.assertEqual(g["leak_only"].tolist(), [False, True, False, False, False, False])
        self.assertEqual(g["changed_math"].tolist(), [False, False, True, True, False, True])
        self.assertEqual(g["changed_answer"].tolist(), [False, False, True, True, False, False])
        self.assertEqual(g["other_unsafe"].tolist(), [False, False, False, False, True, False])

    def test_verdict(self):
        self.assertEqual(st.verdict(">0", 0.1, 0.3), "supported")
        self.assertEqual(st.verdict(">0", -0.3, -0.1), "contradicted")
        self.assertEqual(st.verdict("<0", -0.3, 0.1), "inconclusive")
        self.assertEqual(st.verdict("<0", -0.3, -0.1), "supported")
        self.assertTrue(st.verdict("=0", -0.1, 0.1).startswith("consistent"))
        self.assertEqual(st.verdict("", -0.1, 0.1), "")

    def test_end_to_end_synthetic(self):
        """Labels and key go through evaluate.prepare; the fake solver gives known effects (leak: answer stated,
        always right; changed math: never matches the original gold; SAFE: same error rate as the original)."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            table = st.dry_run(d, b=300, n_sources=40)
            csv = pd.read_csv(d / "analysis" / "solve_test.csv")
            self.assertTrue((d / "analysis" / "solve_test.md").exists())
            prim = csv[csv["primary"]].set_index(["solver", "group"])
            self.assertEqual(len(prim), 2 * 3)
            for s in ("fake-a", "fake-b"):
                self.assertGreater(prim.loc[(s, "leak_only"), "ci_lo"], 0)
                self.assertLess(prim.loc[(s, "changed_math"), "ci_hi"], 0)
                self.assertLess(abs(prim.loc[(s, "SAFE"), "diff"]), 0.12)
                self.assertEqual(prim.loc[(s, "leak_only"), "verdict"], "supported")
                self.assertEqual(prim.loc[(s, "changed_math"), "verdict"], "supported")
            # diff is exactly the paired mean: acc_rewrite - acc_original
            self.assertTrue(((csv["acc_rewrite"] - csv["acc_original"] - csv["diff"]).abs() < 1e-9).all())
            # control rows exist and the repair row is never analysed
            self.assertIn("control", set(csv["transformation"]))
            n_first = len(pd.read_csv(d / "KEY.csv").query("is_repair == False"))
            alls = csv[(csv["group"] == "all") & (csv["metric"] == "mean4")]
            self.assertEqual(int(alls[alls["transformation"] != "llm_all"].groupby("solver")["n_rewrites"].sum().iloc[0]),
                             n_first)
            # identical texts solved once: an unchanged rewrite (abstention) shares the original's solves, so its
            # paired difference is exactly 0 for every draw
            rewrites, sources, _, _ = st.synthetic(40)
            same = [r for r in rewrites if r["text"] == sources[r["source_id"]]["text"]]
            self.assertTrue(same)
            texts = st.texts_to_solve(rewrites, sources)
            self.assertEqual(len(texts), len(rewrites) + len(sources) - len(same))
            _, _, sha = load_prompt(st.PROMPT)
            cache = st.load_cache(st.cache_path(d / st.SUBDIR, "fake-a"), sha)
            self.assertEqual(len(cache), len(texts) * len(st.DRAWS))
            for r in same:
                gold = st.parse_gold(sources[r["source_id"]]["answer"])
                a = st.text_scores(cache, st.sha256_text(r["text"]), gold)
                o = st.text_scores(cache, st.sha256_text(sources[r["source_id"]]["text"]), gold)
                self.assertEqual(a, o)
            # aggregates only: no problem text anywhere in the outputs
            out = (d / "analysis" / "solve_test.csv").read_text() + (d / "analysis" / "solve_test.md").read_text()
            self.assertNotIn("apples", out)
            self.assertEqual(len(table), len(csv))

    def test_prepare_join_used(self):
        """The analysis joins labels to outputs through evaluate.prepare (annotation_id -> output_id via the key)."""
        rewrites, sources, labels, key = st.synthetic(6)
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            labels.to_csv(d / "l.csv", index=False)
            key.to_csv(d / "k.csv", index=False)
            df = prepare(d / "l.csv", d / "k.csv")
            frame, stats = st.paired_frame(df, rewrites, sources, {"m": {}})
            self.assertEqual(stats["paired"], len(rewrites))
            self.assertEqual(stats["label_text_mismatch"], 0)
            self.assertTrue(frame["rw_mean4"].isna().all())                    # nothing solved yet -> NaN, not 0
            self.assertTrue(st.summarise(frame, b=10).empty)


class Repo(unittest.TestCase):
    def test_row_level_outputs_gitignored(self):
        lines = (ROOT / ".gitignore").read_text().splitlines()
        self.assertIn("data/outputs/*/solve_test/", lines)


if __name__ == "__main__":
    unittest.main()


class ParallelWorkersTest(unittest.TestCase):
    def test_workers_give_same_cache_as_serial(self):
        import tempfile
        texts = {f"sha{i}": f"Tom has {i} apples and buys 2 more. How many apples?" for i in range(12)}
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            serial = st.solve(["m1"], texts, Path(a), st.fake_factory(), log_every=10 ** 9, workers=1)
            par = st.solve(["m1"], texts, Path(b), st.fake_factory(), log_every=10 ** 9, workers=6)
            self.assertEqual(serial[0]["missing_after"], 0)
            self.assertEqual(par[0]["missing_after"], 0)
            key = lambda r: (r["text_sha256"], r["draw"])  # noqa: E731
            ra = sorted(st.read_jsonl(st.cache_path(Path(a), "m1")), key=key)
            rb = sorted(st.read_jsonl(st.cache_path(Path(b), "m1")), key=key)
            self.assertEqual([(key(r), r["pred"]) for r in ra], [(key(r), r["pred"]) for r in rb])


class NativeProviderTest(unittest.TestCase):
    def test_request_carries_num_thread_and_sampling_and_parses_reply(self):
        import io as _io
        seen = {}

        class Resp(_io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def fake_urlopen(req, timeout):
            seen["url"], seen["body"] = req.full_url, json.loads(req.data)
            return Resp(json.dumps({"model": "m", "message": {"content": "2+2=4\nAnswer: 4"}, "done_reason": "stop",
                                    "prompt_eval_count": 30, "eval_count": 9}).encode())

        cls = st.native_provider_class()
        p = cls("llama3.2:3b", st.settings_for(0.7, 2), "http://127.0.0.1:20001/v1", num_thread=2, urlopen=fake_urlopen)
        out = p.generate("sys", "user")
        self.assertEqual(seen["url"], "http://127.0.0.1:20001/api/chat")
        self.assertEqual(seen["body"]["options"], {"num_predict": st.MAX_TOKENS, "temperature": 0.7, "seed": 2,
                                                   "num_thread": 2})
        self.assertEqual(out["raw_output"], "2+2=4\nAnswer: 4")
        self.assertEqual(out["usage"], {"input_tokens": 30, "output_tokens": 9})
        self.assertEqual(st.parse_answer(out["raw_output"])[0], Fraction(4))
