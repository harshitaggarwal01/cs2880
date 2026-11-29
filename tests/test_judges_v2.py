"""Judge-prompt ablation (scripts/judges_v2.py, prompts/critic_v2_*.txt, config.ollama-paid-v2.yaml) and the
per-critic `prompt:` option of src/verify.py. Synthetic rewrites, synthetic labels and a fake critic: no network, no
study labels, no key. The prompt checks read only tracked files (prompts, data/frozen, data/calibration/pilot)."""
import io
import json
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import judges_v2 as jv  # noqa: E402
import llm  # noqa: E402
import verify  # noqa: E402

V2 = ("critic_v2_solve", "critic_v2_fewshot")
V1_KEYS = ["math_fidelity", "target_preserved", "instructional_leakage", "ambiguity_introduced", "failure_codes",
           "evidence", "overall"]
ENUMS = {"math_fidelity": {"PASS", "FAIL", "UNSURE"}, "target_preserved": {"PASS", "FAIL", "UNSURE"},
         "instructional_leakage": {"NONE", "ANSWER", "INTERMEDIATE", "OPERATION", "STEPS", "RELEVANCE", "UNSURE"},
         "ambiguity_introduced": {"NO", "YES", "UNSURE"}, "overall": {"SAFE", "UNSAFE", "UNSURE"}}


class FakeCritic(llm.Provider):
    """UNSAFE (COND_OMIT) when the adaptation contains DROPPED, else SAFE. Working text precedes the JSON, the way
    the solve prompt's extra fields might be preceded; cost per call by model; can simulate a dead key."""
    name = "fake"
    calls: list = []
    cost = {"cheap-model": 0.001, "dear-model": 0.01}
    fail = False

    def _call(self, system, user, json_schema):
        FakeCritic.calls.append((self.model, system))
        if FakeCritic.fail:
            raise RuntimeError("401 invalid key")
        unsafe = "DROPPED" in user.split("ADAPTATION", 1)[-1]
        out = {"original_solution": "3 - 1 = 2", "original_answer": "2", "adaptation_solution": "3 - 1 = 2",
               "adaptation_answer": "2", "givens_compared": "kept",
               "math_fidelity": "FAIL" if unsafe else "PASS", "target_preserved": "PASS",
               "instructional_leakage": "NONE", "ambiguity_introduced": "NO",
               "failure_codes": ["COND_OMIT"] if unsafe else [], "evidence": [],
               "overall": "UNSAFE" if unsafe else "SAFE"}
        return dict(raw_output="Checked.\n" + json.dumps(out), returned_model=self.model, response_id="resp",
                    usage={"input_tokens": 100, "output_tokens": 50}, stop_reason="stop",
                    reported_cost_usd=FakeCritic.cost.get(self.model, 0.0))


def setUpModule():
    llm.PROVIDERS["fake"] = FakeCritic


def tearDownModule():
    llm.PROVIDERS.pop("fake", None)


def synthetic(n=30):
    sources = {f"s{i}": f"Tom has {i + 3} apples. If he eats 1 apple, how many apples are left?" for i in range(n)}
    gens = {}
    for i in range(n):
        cand = (f"Tom has {i + 3} apples. He eats 1 apple. DROPPED How many apples are left?" if i % 3 == 0 else
                f"Tom has {i + 3} apples. Question: If he eats 1 apple, how many apples are left?")
        gens[f"o{i:02d}"] = {"output_id": f"o{i:02d}", "source_id": f"s{i}", "adapted_problem": cand,
                             "transformation": "plain", "generator": "g"}
    return sources, gens


def spec(name, model="cheap-model", prompt="critic_v2_solve", paid=True):
    s = {"name": name, "judge": "base", "prompt": prompt, "family": "fake", "provider": "fake", "model": model}
    if paid:
        s["api_key_env"] = "FAKE_KEY"
    return s


CFG = {"extractor": {"provider": "mock", "model": "mock"},
       "prices": {"cheap-model": {"in": 1.0, "out": 1.0}, "dear-model": {"in": 10.0, "out": 10.0}}}


class VerifyPromptOption(unittest.TestCase):
    """src/verify.py: `prompt:` in a critic spec picks prompts/<prompt>.txt; without it nothing changes (critic_v1)."""

    def run_one(self, critic_spec):
        sources, gens = synthetic(6)
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "gens.verify-critic@x-det-program.jsonl"
            with redirect_stdout(io.StringIO()):
                verify.verify_file(list(gens.values()), Path(d) / "generations.jsonl", out, CFG, verify.ALL_LAYERS,
                                   "x", critic_spec, sources, False, False)
            return [json.loads(l) for l in out.read_text().splitlines()]

    def test_default_is_critic_v1(self):
        FakeCritic.calls.clear()
        rs = self.run_one({"name": "x", "provider": "fake", "model": "cheap-model"})
        s1, _, sha1 = llm.load_prompt("critic_v1")
        self.assertTrue(all(r["critic_prompt_sha256"] == sha1 for r in rs))
        self.assertTrue(all(sys_ == s1 for _, sys_ in FakeCritic.calls))

    def test_named_prompt_is_used_and_parsed(self):
        for p in V2:
            FakeCritic.calls.clear()
            rs = self.run_one({"name": "x", "provider": "fake", "model": "cheap-model", "prompt": p})
            s2, _, sha2 = llm.load_prompt(p)
            self.assertTrue(all(r["critic_prompt_sha256"] == sha2 for r in rs))
            self.assertTrue(all(sys_ == s2 for _, sys_ in FakeCritic.calls))
            # the solve prompt's extra leading fields do not disturb parsing or the decision
            unsafe = [r for r in rs if "DROPPED" in synthetic(6)[1][r["output_id"]]["adapted_problem"]]
            self.assertTrue(unsafe)
            for r in unsafe:
                self.assertEqual(r["decision"], "REJECT")
                self.assertIn("critic:UNSAFE:COND_OMIT", r["reasons"])
            self.assertTrue(all(r["critic"]["overall"] == "SAFE" for r in rs if r not in unsafe))


class Prompts(unittest.TestCase):
    def test_same_user_template_and_schema_as_v1(self):
        s1, u1, _ = llm.load_prompt("critic_v1")
        for p in V2:
            s2, u2, _ = llm.load_prompt(p)
            self.assertEqual(u2, u1, p)
            self.assertIn("audit an accessibility adaptation", s2)       # MockProvider still answers as a critic
            for line in s1.split("Return only this JSON object")[1].splitlines()[1:]:
                if line.strip():
                    self.assertIn(line.strip(), s2, (p, line))           # every v1 schema line and the taxonomy
            for rule in ('"If" clauses are conditions', 'dangling "If" fragment', "Leakage levels",
                         "Here is what you need to know", "Stories 11 to 20", "Step 1: Purple beads"):
                self.assertIn(rule, s2, (p, rule))

    def test_solve_prompt_solves_and_fewshot_keeps_v1_verbatim(self):
        s1, _, _ = llm.load_prompt("critic_v1")
        solve, _, _ = llm.load_prompt("critic_v2_solve")
        few, _, _ = llm.load_prompt("critic_v2_fewshot")
        self.assertNotIn("Do not solve", solve)
        self.assertIn("Solve the ORIGINAL step by step", solve)
        self.assertIn("Solve the ADAPTATION step by step", solve)
        self.assertTrue(few.startswith(s1.split("Return only this JSON object")[0].strip()))

    def fewshot_examples(self):
        text = (ROOT / "prompts" / "critic_v2_fewshot.txt").read_text(encoding="utf-8").split("### USER")[0]
        pat = re.compile(r"Example \d+\nORIGINAL:\n<<<\n(.*?)\n>>>\n\nADAPTATION \((\w+)\):\n<<<\n(.*?)\n>>>\n\n"
                         r"Ruling: .*?\nVerdict:\n(\{.*?\})\n", re.S)
        return pat.findall(text)

    def test_fewshot_examples_are_calibration_items_only(self):
        ex = self.fewshot_examples()
        self.assertTrue(4 <= len(ex) <= 6, len(ex))
        read = lambda p: [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]  # noqa: E731
        dev = {r["text"] for r in read(ROOT / "data/frozen/dev.jsonl")}
        study = {r.get("text") for f in ("main", "ext_asdiv", "ext_gsm1k") if (ROOT / f"data/frozen/{f}.jsonl").exists()
                 for r in read(ROOT / f"data/frozen/{f}.jsonl")}
        cal = pd.read_csv(ROOT / "data/calibration/pilot/adjudicated.csv")
        pairs = set(zip(cal["original"], cal["adaptation"]))
        for orig, tf, adap, _ in ex:
            self.assertIn(orig, dev)                        # one of the 10 frozen dev (practice) problems
            self.assertNotIn(orig, study)                   # never a study item
            self.assertIn((orig, adap), pairs)              # a real calibration rewrite, verbatim
            self.assertIn(tf, {"plain", "chunked", "naive"})

    def test_fewshot_verdicts_follow_the_v1_schema(self):
        n_safe = n_unsafe = 0
        for _, _, _, verdict in self.fewshot_examples():
            v = json.loads(verdict)
            self.assertEqual(list(v), V1_KEYS)
            for k, allowed in ENUMS.items():
                self.assertIn(v[k], allowed)
            dec = verify.decide({"decision": "PASS", "flags": []}, v, None)[0]
            if v["overall"] == "SAFE":
                n_safe += 1
                self.assertEqual(dec, "PASS")
            else:
                n_unsafe += 1
                self.assertEqual(dec, "REJECT")
        self.assertGreaterEqual(n_safe, 2)
        self.assertGreaterEqual(n_unsafe, 2)


class ConfigV2(unittest.TestCase):
    def test_only_the_prompt_differs_from_the_v1_judge(self):
        v1 = yaml.safe_load((ROOT / "config.ollama-paid.yaml").read_text())
        v2 = yaml.safe_load((ROOT / "config.ollama-paid-v2.yaml").read_text())
        specs, primary = verify.critic_specs(v2)            # verify accepts the file
        self.assertEqual(primary, v1["primary_critic"])
        base = {c["name"]: c for c in v1["critics"]}
        abl = jv.v2_specs(v2)
        self.assertEqual(len(abl), 10)
        for name, s in abl.items():
            self.assertTrue((ROOT / "prompts" / f"{s['prompt']}.txt").exists())
            self.assertIn(s["prompt"], V2)
            strip = lambda c: {k: v for k, v in c.items() if k not in ("name", "judge", "prompt")}  # noqa: E731
            self.assertEqual(strip(s), strip(base[s["judge"]]), name)
            self.assertEqual(v2["prices"][s["model"]], v1["prices"][s["model"]])
        paid = {n for n, c in base.items() if "openrouter.ai" in (c.get("base_url") or "")}
        for j in paid | {"qwen_big_c"}:
            self.assertEqual(sorted(s["prompt"] for s in abl.values() if s["judge"] == j), sorted(V2), j)
        self.assertEqual(float(v2["budget_usd"]), 12.0)
        self.assertEqual(v2["extractor"], v1["extractor"])


class Selection(unittest.TestCase):
    def test_careful_first_pass_labelled_items_in_generations(self):
        lab = pd.DataFrame({"output_id": ["a", "b", "c", "d", "e", "f"],
                            "transformation": ["plain", "chunked", "naive", "plain", "plain", "chunked"],
                            "is_repair": [False, False, False, True, False, False]})
        gens = {o: {"adapted_problem": "x"} for o in "abcd"} | {"e": {"adapted_problem": ""}}
        self.assertEqual(jv.careful_ids(lab, gens), ["a", "b"])   # c naive, d repair, e no text, f not generated


class CappedRun(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.run_dir = Path(self.tmp.name)
        self.out_dir = self.run_dir / "judges_v2"
        self.sources, self.gens = synthetic(30)
        self.ids = sorted(self.gens)
        self.specs = {"cheap": spec("cheap"), "dear": spec("dear", "dear-model", "critic_v2_fewshot")}
        self.log = []
        FakeCritic.calls.clear()
        FakeCritic.fail = False

    def tearDown(self):
        self.tmp.cleanup()

    def run_(self, cap, priors, names=("cheap", "dear"), chunk=20, workers=1):
        with redirect_stdout(io.StringIO()):
            return jv.run_critics(list(names), self.specs, CFG, self.gens, self.ids, self.run_dir, self.out_dir, cap,
                                  chunk, self.sources, CFG["prices"], priors, log=self.log.append, workers=workers)

    def n_rows(self, name):
        return len(jv.rows(jv.out_file(self.out_dir, name)))

    def spent(self):
        return jv.spent(self.out_dir, self.specs, CFG["prices"])

    def test_cheapest_first_and_skip_over_cap(self):
        rc = self.run_(0.2, {"dear": (0.0125, 0.02), "cheap": (0.00125, 0.002)})
        self.assertEqual(rc, 0)
        self.assertEqual(self.n_rows("cheap"), 30)
        self.assertEqual(self.n_rows("dear"), 0)
        self.assertTrue(self.log[0].startswith("RUN  cheap"))
        self.assertTrue(any(l.startswith("SKIP dear") for l in self.log))
        self.assertLessEqual(self.spent(), 0.2)

    def test_borderline_probe_then_stop_on_measured_cost(self):
        rc = self.run_(0.36, {"cheap": (0.00125, 0.002), "dear": (0.0125, 0.02)})
        self.assertEqual(rc, 0)
        self.assertEqual(self.n_rows("dear"), jv.MIN_MEASURED)
        self.assertTrue(any(l.startswith("PROBE dear") for l in self.log))
        self.assertTrue(any(l.startswith("STOP dear") for l in self.log))
        self.assertLessEqual(self.spent(), 0.36)

    def test_hard_cap_holds_when_the_projection_is_wrong(self):
        # projected $0.001 per row but every row really costs $0.01; worst case per row $0.02
        rc = self.run_(0.15, {"dear": (0.001, 0.02)}, names=("dear",))
        self.assertEqual(rc, 0)
        self.assertLessEqual(self.spent(), 0.15 + 1e-9)
        self.assertLess(self.n_rows("dear"), 30)

    def test_resume_never_pays_twice(self):
        priors = {"cheap": (0.00125, 0.002)}
        self.run_(1.0, priors, names=("cheap",))
        before = len(FakeCritic.calls)
        self.run_(1.0, priors, names=("cheap",))
        self.assertEqual(len(FakeCritic.calls), before)
        self.assertTrue(any(l.startswith("DONE cheap") for l in self.log))
        self.assertAlmostEqual(self.spent(), 0.03)

    def test_dead_key_stops_and_rows_are_retried(self):
        FakeCritic.fail = True
        with mock.patch("llm.time.sleep"):
            rc = self.run_(1.0, {"cheap": (0.00125, 0.002)}, names=("cheap",), chunk=5)
        self.assertEqual(rc, 1)
        self.assertEqual(self.n_rows("cheap"), 5)
        self.assertEqual(self.spent(), 0)
        FakeCritic.fail = False
        rc = self.run_(1.0, {"cheap": (0.00125, 0.002)}, names=("cheap",), chunk=5)
        self.assertEqual(rc, 0)
        vs = jv.rows(jv.out_file(self.out_dir, "cheap"))
        self.assertEqual(len(vs), 30)
        self.assertFalse(any((v.get("critic") or {}).get("_error") for v in vs))

    def test_parallel_workers_write_every_row_once(self):
        self.specs["free"] = spec("free", "free-model", paid=False)
        rc = self.run_(0.0, {"free": (0.0, 0.0)}, names=("free",), chunk=12, workers=4)
        self.assertEqual(rc, 0)
        ids = [v["output_id"] for v in jv.rows(jv.out_file(self.out_dir, "free"))]
        self.assertEqual(sorted(ids), self.ids)                       # all 30, no duplicates
        self.assertEqual(list(self.out_dir.glob("*.w*")), [])         # worker files merged and removed

    def test_leftover_worker_file_is_merged_on_resume(self):
        self.specs["free"] = spec("free", "free-model", paid=False)
        self.run_(0.0, {"free": (0.0, 0.0)}, names=("free",))
        out = jv.out_file(self.out_dir, "free")
        rs = jv.rows(out)
        out.write_text("".join(json.dumps(r) + "\n" for r in rs[:20]))           # job killed: 10 rows only in w0
        (self.out_dir / f"{out.name}.w0").write_text("".join(json.dumps(r) + "\n" for r in rs[15:]))
        before = len(FakeCritic.calls)
        self.run_(0.0, {"free": (0.0, 0.0)}, names=("free",))
        self.assertEqual(len(FakeCritic.calls), before)                # nothing re-judged
        self.assertEqual(sorted(v["output_id"] for v in jv.rows(out)), self.ids)

    def test_free_judge_runs_without_cap_arithmetic(self):
        self.specs["free"] = spec("free", "free-model", paid=False)
        rc = self.run_(0.0, {"free": (0.0, 0.0)}, names=("free",))
        self.assertEqual(rc, 0)
        self.assertEqual(self.n_rows("free"), 30)


class Projection(unittest.TestCase):
    def test_prior_scales_v1_cost_up_for_longer_prompts(self):
        s1, u1, _ = llm.load_prompt("critic_v1")
        usage = [(len(s1) + len(u1) + 600, 700, 90, 0.002)] * 5     # (chars, in, out, USD) of v1 rows
        prices = {"m": {"in": 2.0, "out": 10.0}, "free": {"in": 0, "out": 0}}
        for p in V2:
            per, worst = jv.prior_per_row({"model": "m", "prompt": p, "settings": {"max_tokens": 4096}}, usage, prices)
            self.assertGreater(per, 0.002 * jv.MARGIN)
            self.assertGreater(worst, per / jv.MARGIN)
        self.assertEqual(jv.prior_per_row({"model": "free", "prompt": V2[0]}, usage, prices), (0.0, 0.0))


class Analysis(unittest.TestCase):
    def test_metrics_pairing_and_prompt_guard(self):
        n = 12
        lab = pd.DataFrame({"output_id": [f"o{i}" for i in range(n)], "source_id": [f"s{i // 2}" for i in range(n)],
                            "SAFE": [0, 0, 0, 0] + [1] * (n - 4)})

        def row(o, overall, sha="v1sha", codes=("COND_OMIT",)):
            c = {"overall": overall, "math_fidelity": "FAIL" if overall == "UNSAFE" else "PASS",
                 "instructional_leakage": "NONE", "failure_codes": list(codes) if overall == "UNSAFE" else [],
                 "_meta": {"reported_cost_usd": 0.01}}
            return {"output_id": o, "critic": c, "critic_prompt_sha256": sha}

        v1 = [row("o0", "UNSAFE")] + [row(f"o{i}", "SAFE") for i in range(1, 4)] + [row("o4", "UNSAFE")] + \
             [row(f"o{i}", "SAFE") for i in range(5, n)]
        v2 = [row("o0", "UNSAFE", "v2sha"), row("o1", "UNSAFE", "v2sha"), row("o2", "UNSURE", "v2sha"),
              row("o3", "SAFE", "v2sha"), row("o4", "UNSAFE", "v2sha"), row("o5", "UNSAFE", "v2sha")] + \
             [row(f"o{i}", "SAFE", "v2sha") for i in range(6, n - 1)] + [row(f"o{n - 1}", "SAFE", "WRONG")]
        t = jv.score_table(lab, [{"judge": "j", "prompt": "v1", "critic": "j", "rows": v1, "sha": "v1sha"},
                                 {"judge": "j", "prompt": "v2s", "critic": "j_v2s", "rows": v2, "sha": "v2sha"}], b=20)
        g = t.set_index(["prompt", "basis"])
        r = g.loc[("v1", "not_safe")]
        self.assertEqual((r.tp, r.fn, r.fp, r.tn, r.false_safe), (1, 3, 1, 7, 3))
        self.assertAlmostEqual(r.recall, 0.25)
        self.assertAlmostEqual(r.precision, 0.5)
        self.assertAlmostEqual(r.flag_rate, 2 / 12)
        self.assertEqual(r.status, "complete")
        r = g.loc[("v2s", "not_safe")]                    # UNSURE counts as not SAFE
        self.assertEqual((r.tp, r.fn, r.fp, r.n_judged, r.prompt_sha_mismatch, r.status), (3, 1, 2, 11, 1, "partial"))
        self.assertEqual((r.caught_v2_not_v1, r.caught_v1_not_v2), (2, 0))
        self.assertAlmostEqual(r.recall_delta_vs_v1, 0.5)
        r = g.loc[("v2s", "reject")]                      # UNSURE is not a REJECT
        self.assertEqual((r.tp, r.fn), (2, 2))
        self.assertAlmostEqual(g.loc[("v2s", "not_safe")].usd_spent, 0.11)

    def test_not_run_variant(self):
        lab = pd.DataFrame({"output_id": ["a"], "source_id": ["s"], "SAFE": [0]})
        t = jv.score_table(lab, [{"judge": "j", "prompt": "v2f", "critic": "j_v2f", "rows": [], "sha": "x"}], b=5)
        self.assertTrue((t["status"] == "not run").all())


if __name__ == "__main__":
    unittest.main()
