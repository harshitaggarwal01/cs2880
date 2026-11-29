"""Solve test: do unsafe rewrites make a problem easier (or a different problem) for a weak solver?

Two weak open models solve every ORIGINAL problem and every labelled first-pass REWRITE with one fixed prompt
(prompts/solve_v1.txt). Every answer is scored against the ORIGINAL problem's gold answer. Per text and solver,
accuracy is the share correct over four solves: one greedy (temperature 0, seed 2880) and k = 3 samples
(temperature 0.7, seeds 1, 2, 3). For each labelled rewrite d = acc(rewrite) - acc(its original); a group's mean d
gets a 95% CI from the source-clustered bootstrap (evaluate.cluster_boot). Method: docs/methods/solve_test.md.

  python src/solve_test.py plan                                   # counts of texts and calls; no model calls
  python src/solve_test.py solve --base-url http://127.0.0.1:PORT/v1   # GPU job only (scripts/solve_test.sbatch)
  python src/solve_test.py analyse                                # CPU: aggregates -> analysis/solve_test.{csv,md}
  python src/solve_test.py synthetic --out-dir DIR                # offline dry run: synthetic labels, fake solver

Solves are cached by (solver, sha256 of the text, draw) in data/outputs/<run>/solve_test/<solver>.jsonl, so an
identical text is solved once and a rerun only does what is missing. Those row-level files hold solver output that
quotes problem text (some from the licensed GSM1K set): they are gitignored. Labels are joined to outputs only
through evaluate.prepare(labels, key), and only aggregates are written or printed.

Groups (human labels on first-pass rewrites; SAFE as in evaluate.derive):
  SAFE            every check clean
  leak_only       unsafe through leakage alone: leakage_level > 0; math PASS, target PASS, solvability NO, no new ambiguity
  changed_math    unsafe with math_fidelity FAIL, target_preserved FAIL or solvability_changed YES
  changed_answer  the part of changed_math with solvability_changed YES (humans judged that the answer changed)
  other_unsafe    the remaining unsafe rewrites (UNSURE calls, new ambiguity only)
  all             every labelled first-pass rewrite
Transformations: plain, chunked, naive (realistic teacher prompt), control (deterministic sentence splitter) and
llm_all (plain + chunked + naive).
"""
from __future__ import annotations

import argparse
import json
import re
import time
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from common import OUTPUTS, ROOT, append_jsonl, read_jsonl, sha256_text
from deterministic_checks import NUM_RE
from evaluate import B, BASELINE, SEED, _primary, cluster_boot, load_source_rows, md, prepare, write_analysis
from llm import call_with_one_retry, fill, load_prompt

RUN_ID = "ollama-v1"
PROMPT = "solve_v1"
MODELS = ("llama3.2:3b", "gemma3:1b")          # CCV store has no ~1-2B Qwen (smallest: qwen3:4b, qwen3.5:4b)
DRAWS = (("greedy", 0.0, 2880), ("s1", 0.7, 1), ("s2", 0.7, 2), ("s3", 0.7, 3))   # (name, temperature, seed)
MAX_TOKENS = 1024
REWRITE_FILES = ("generations.jsonl", "ablation_generations.jsonl", "baseline.jsonl")
SUBDIR = "solve_test"
LLM_TFS = ("plain", "chunked", "naive")
TRANSFORMS = (*LLM_TFS, "control", "llm_all")
GROUPS = ("SAFE", "leak_only", "changed_math", "changed_answer", "other_unsafe", "all")
HYPOTHESIS = {"SAFE": "=0", "leak_only": ">0", "changed_math": "<0", "changed_answer": "<0"}
PRIMARY_GROUPS = ("SAFE", "leak_only", "changed_math")   # primary cells: these x llm_all x mean4, per solver
METRICS = ("mean4", "greedy")
TOL = Fraction(1, 10 ** 6)                       # relative tolerance for a numeric match
KEEP = ("raw_output", "error", "returned_model", "response_id", "usage", "latency_s", "stop_reason", "settings",
        "timestamp")

Factory = Callable[[str, dict], object]          # (model tag, settings) -> object with .generate(system, user)


# ------------------------------------------------------------------ answers

ANSWER_RE = re.compile(r"\b(?:final\s+)?answer\b\**\s*(?:is\b|:|=)", re.I)
BOXED_RE = re.compile(r"\\boxed\s*\{([^{}]*)\}")
GOLD_RE = re.compile(r"\s*\$?\s*(-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)\s*%?\s*(?:\([^()]*\))?\s*")


def numbers_in(text: str) -> list[Fraction]:
    """Numeric literals in reading order, via deterministic_checks.NUM_RE (1,234 / 3.5 / 3/4 / $18 / 20%). A minus
    sign counts only when it is not a subtraction: '5-3' gives 5 and 3, ' -3' gives -3. 20% gives 20."""
    out = []
    for m in NUM_RE.finditer(text):
        whole, dec, den, _pct = m.groups()
        v = Fraction(whole.replace(",", ""))
        if dec:
            v += Fraction(int(dec), 10 ** len(dec))
        if den:
            if int(den) == 0:
                continue
            v /= int(den)
        i = m.start()
        if i > 0 and text[i - 1] == "-" and (i < 2 or not text[i - 2].isalnum()):
            v = -v
        out.append(v)
    return out


def parse_answer(text: str | None) -> tuple[Fraction | None, str]:
    """(value, how). how: answer_line (first number after the LAST 'Answer:'/'answer is', after a final '=' on that
    line if there is one; the next non-empty line is tried too), boxed (\\boxed{...}), last_number (last number in
    the reply) or none."""
    if not text:
        return None, "none"
    marks = list(ANSWER_RE.finditer(text))
    if marks:
        for line in [ln for ln in text[marks[-1].end():].splitlines() if ln.strip()][:2]:
            nums = numbers_in(line.rsplit("=", 1)[-1])
            if nums:
                return nums[0], "answer_line"
    boxed = BOXED_RE.findall(text)
    if boxed and (nums := numbers_in(boxed[-1])):
        return nums[0], "boxed"
    nums = numbers_in(text)
    return (nums[-1], "last_number") if nums else (None, "none")


def parse_gold(answer) -> Fraction | None:
    """Gold value of a frozen source answer: '18', '1,500', '6 (loads of clothes)' -> number; '9:5', 'Leon' -> None
    (non-numeric gold: the source is left out of the solve test)."""
    if answer is None:
        return None
    m = GOLD_RE.fullmatch(str(answer))
    return Fraction(m.group(1).replace(",", "")) if m else None


def is_correct(pred: Fraction | None, gold: Fraction | None) -> bool:
    return pred is not None and gold is not None and abs(pred - gold) <= TOL * max(1, abs(gold))


# ------------------------------------------------------------------ items

def tf_label(generator: str, transformation: str) -> str:
    return "control" if generator == BASELINE else transformation


def load_rewrites(run_dir: Path, files: tuple[str, ...] = REWRITE_FILES) -> list[dict]:
    """First-pass rewrites with text: output_id, source_id, generator, transformation (control for the baseline),
    text (stripped). Rows without a rewrite (parse errors) and repair rows are skipped."""
    out = []
    for name in files:
        path = Path(run_dir) / name
        if not path.exists():
            print(f"skip {name}: not in {run_dir}")
            continue
        for r in read_jsonl(path):
            text = r.get("adapted_problem")
            if isinstance(text, str) and text.strip() and "repair_of" not in r:
                out.append({"output_id": r["output_id"], "source_id": r["source_id"], "generator": r["generator"],
                            "transformation": tf_label(r["generator"], r["transformation"]), "text": text.strip()})
    return out


def labelled_ids(key_path: Path) -> set[str]:
    """output_ids of labelled first-pass items (the key is read for ids only)."""
    k = pd.read_csv(key_path, usecols=["output_id", "is_repair"])
    return set(k.loc[~k["is_repair"].astype(str).str.lower().eq("true"), "output_id"])


def select(rewrites: list[dict], sources: dict, keep: set[str] | None) -> tuple[list[dict], Counter]:
    """Rewrites to solve: in `keep` (None = all) and with a source text and a numeric gold answer."""
    stats: Counter = Counter()
    out = []
    for r in rewrites:
        if keep is not None and r["output_id"] not in keep:
            continue
        src = sources.get(r["source_id"]) or {}
        if not src.get("text"):
            stats["no_source_text"] += 1
        elif parse_gold(src.get("answer")) is None:
            stats["non_numeric_gold"] += 1
        else:
            out.append(r)
    return out, stats


def texts_to_solve(rewrites: list[dict], sources: dict) -> dict[str, str]:
    """sha256 -> text for the given rewrites and the original of each of their sources (identical texts once)."""
    texts = {sha256_text(r["text"]): r["text"] for r in rewrites}
    for sid in sorted({r["source_id"] for r in rewrites}):
        t = sources[sid]["text"].strip()
        texts[sha256_text(t)] = t
    return texts


# ------------------------------------------------------------------ solving (GPU job)

def cache_path(cache_dir: Path, model: str) -> Path:
    return Path(cache_dir) / f"{re.sub(r'[^A-Za-z0-9._-]+', '_', model)}.jsonl"


def load_cache(path: Path, prompt_sha: str) -> dict[tuple[str, str], dict]:
    """(text_sha256, draw) -> first successful row for this prompt version. Error rows and rows from another prompt
    version are ignored (an error is retried on the next run); a line cut off by a killed job is skipped."""
    out: dict[tuple[str, str], dict] = {}
    if not Path(path).exists():
        return out
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if r.get("prompt_sha256") == prompt_sha and r.get("raw_output") is not None:
                out.setdefault((r["text_sha256"], r["draw"]), r)
    return out


def settings_for(temperature: float, seed: int) -> dict:
    return {"max_tokens": MAX_TOKENS, "temperature": temperature, "seed": seed}


def solve_model(model: str, texts: dict[str, str], cache_dir: Path, factory: Factory, prompt: str = PROMPT,
                limit: int | None = None, log_every: int = 100, max_consecutive_errors: int = 20,
                workers: int = 1) -> dict:
    """Solve every (text, draw) not yet cached for one solver; append each result to its cache file. Texts are
    taken in a fixed order with all four draws of a text together, so a partial run leaves whole texts. After
    `max_consecutive_errors` failed calls in a row (server gone) the solver stops; a rerun resumes."""
    system, user_t, prompt_sha = load_prompt(prompt)
    path = cache_path(cache_dir, model)
    done = load_cache(path, prompt_sha)
    todo = [(sha, d) for sha in sorted(texts) for d in DRAWS if (sha, d[0]) not in done]
    if limit is not None:
        todo = todo[:limit]
    local = threading.local()   # one provider set per worker thread (no shared client state across threads)

    def call(item):
        sha, (name, temp, seed) = item
        if not hasattr(local, "p"):
            local.p = {n: factory(model, settings_for(t, s)) for n, t, s in DRAWS}
        return item, call_with_one_retry(local.p[name], system, fill(user_t, problem_text=texts[sha]))

    errors, streak, called, t0 = 0, 0, 0, time.time()
    ex = ThreadPoolExecutor(max(1, workers))
    # `workers` requests in flight (Ollama serves them in parallel with OLLAMA_NUM_PARALLEL >= workers); results
    # come back in submission order and only this thread appends to the cache file
    for i, ((sha, (name, temp, seed)), res) in enumerate(ex.map(call, todo), 1):
        pred, how = parse_answer(res.get("raw_output"))
        append_jsonl(path, {"solver": model, "text_sha256": sha, "draw": name, "temperature": temp, "seed": seed,
                            "prompt_version": prompt, "prompt_sha256": prompt_sha,
                            **{k: res.get(k) for k in KEEP},
                            "pred": None if pred is None else str(pred), "parse": how})
        called = i
        failed = res.get("raw_output") is None
        errors += failed
        streak = streak + 1 if failed else 0
        if i % log_every == 0 or i == len(todo):
            el = time.time() - t0
            print(f"[{model}] {i}/{len(todo)} calls, {errors} errors, {el / i:.1f} s/call, "
                  f"~{el / i * (len(todo) - i) / 3600:.1f} h left", flush=True)
        if streak >= max_consecutive_errors:
            print(f"[{model}] STOPPED after {streak} failed calls in a row (last: {res.get('error')}); rerun to resume",
                  flush=True)
            break
    ex.shutdown(wait=True, cancel_futures=True)
    after = load_cache(path, prompt_sha)
    missing = sum((sha, d[0]) not in after for sha in texts for d in DRAWS)
    return {"model": model, "texts": len(texts), "cached_before": len(done), "called": called, "errors": errors,
            "missing_after": missing}


def solve(models: list[str], texts: dict[str, str], cache_dir: Path, factory: Factory, prompt: str = PROMPT,
          limit: int | None = None, parallel: bool = True, log_every: int = 100, workers: int = 1) -> list[dict]:
    """One thread per solver (each writes only its own cache file), each with `workers` requests in flight."""
    Path(cache_dir).mkdir(parents=True, exist_ok=True)
    run = lambda m: solve_model(m, texts, cache_dir, factory, prompt, limit, log_every, workers=workers)  # noqa: E731
    if parallel and len(models) > 1:
        with ThreadPoolExecutor(len(models)) as ex:
            return list(ex.map(run, models))
    return [run(m) for m in models]


def ollama_factory(base_url: str) -> Factory:
    from llm import OpenAICompatibleProvider
    return lambda model, settings: OpenAICompatibleProvider(model, settings, base_url=base_url)


def native_provider_class():
    from llm import Provider

    class OllamaNativeProvider(Provider):
        """Ollama's own /api/chat. Same messages and sampling settings as the OpenAI-compatible endpoint, plus
        `num_thread`, which that endpoint cannot set. Without it llama.cpp starts one CPU thread per core of the
        whole node; on a 2-core Slurm allocation that oversubscription made small GPU models ~20x slower."""
        name = "ollama_native"

        def __init__(self, model: str, settings: dict | None, base_url: str, num_thread: int | None = None,
                     urlopen=None):
            super().__init__(model, settings)
            root = base_url.rstrip("/")
            self.url = (root[:-3] if root.endswith("/v1") else root) + "/api/chat"
            self.num_thread, self._urlopen = num_thread, urlopen

        def _call(self, system: str, user: str, json_schema: dict | None) -> dict:
            import urllib.request
            opts = {"num_predict": self.settings.get("max_tokens", MAX_TOKENS)}
            opts.update({k: self.settings[k] for k in ("temperature", "seed", "top_p") if k in self.settings})
            if self.num_thread:
                opts["num_thread"] = int(self.num_thread)
            body = {"model": self.model, "stream": False, "options": opts,
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
            req = urllib.request.Request(self.url, data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json"})
            with (self._urlopen or urllib.request.urlopen)(req, timeout=600) as r:
                d = json.load(r)
            return dict(raw_output=(d.get("message") or {}).get("content"), returned_model=d.get("model"),
                        response_id=None, stop_reason=d.get("done_reason"),
                        usage={"input_tokens": d.get("prompt_eval_count", 0) or 0,
                               "output_tokens": d.get("eval_count", 0) or 0})

    return OllamaNativeProvider


def ollama_native_factory(base_url: str, num_thread: int | None) -> Factory:
    cls = native_provider_class()
    return lambda model, settings: cls(model, settings, base_url, num_thread)


# ------------------------------------------------------------------ analysis (CPU, aggregates only)

def label_groups(df: pd.DataFrame) -> pd.DataFrame:
    """One boolean column per group (module docstring) on prepare()'d labels."""
    def up(c: str) -> pd.Series:
        return df[c].fillna("").astype(str).str.strip().str.upper()
    mf, tp, solv, amb = up("math_fidelity"), up("target_preserved"), up("solvability_changed"), up("ambiguity")
    lvl = pd.to_numeric(df["leakage_level"], errors="coerce").fillna(0)
    unsafe = df["SAFE"].astype(int).eq(0)
    clean = mf.eq("PASS") & tp.eq("PASS") & solv.eq("NO") & amb.ne("NEW")
    leak = unsafe & (lvl > 0) & clean
    changed = unsafe & (mf.eq("FAIL") | tp.eq("FAIL") | solv.eq("YES"))
    return pd.DataFrame({"SAFE": ~unsafe, "leak_only": leak, "changed_math": changed,
                         "changed_answer": unsafe & solv.eq("YES"), "other_unsafe": unsafe & ~leak & ~changed,
                         "all": True}, index=df.index)


def _norm(text) -> str:
    return " ".join(str(text).split())


def text_scores(cache: dict, sha: str, gold: Fraction) -> dict:
    """greedy (0/1), mean4 (share correct over the 4 draws; NaN unless all 4 are solved), nonum (share of solved
    draws with no number parsed)."""
    rows = [cache.get((sha, name)) for name, _, _ in DRAWS]
    preds = [None if r is None else parse_answer(r["raw_output"])[0] for r in rows]
    ok = [None if r is None else is_correct(p, gold) for r, p in zip(rows, preds)]
    solved = [p for r, p in zip(rows, preds) if r is not None]
    return {"greedy": float(ok[0]) if ok[0] is not None else np.nan,
            "mean4": float(np.mean(ok)) if all(o is not None for o in ok) else np.nan,
            "nonum": float(np.mean([p is None for p in solved])) if solved else np.nan}


def paired_frame(labels: pd.DataFrame, rewrites: list[dict], sources: dict,
                 caches: dict[str, dict]) -> tuple[pd.DataFrame, Counter]:
    """One row per (solver, labelled first-pass rewrite): groups, transformation, rewrite and original scores."""
    lab = _primary(labels)
    groups = label_groups(lab)
    rw = {r["output_id"]: r for r in rewrites}
    stats: Counter = Counter(labelled_first_pass=len(lab))
    memo: dict = {}

    def score(model: str, sha: str, gold: Fraction) -> dict:
        k = (model, sha, gold)
        if k not in memo:
            memo[k] = text_scores(caches[model], sha, gold)
        return memo[k]

    rows = []
    for idx, r in lab.iterrows():
        item = rw.get(r["output_id"])
        src = sources.get(r["source_id"]) or {}
        gold = parse_gold(src.get("answer"))
        if item is None:
            stats["no_rewrite_record"] += 1
            continue
        if gold is None or not src.get("text"):
            stats["non_numeric_gold"] += 1
            continue
        if "adaptation" in lab and _norm(r["adaptation"]) != _norm(item["text"]):
            stats["label_text_mismatch"] += 1
        stats["paired"] += 1
        sha_rw, sha_or = sha256_text(item["text"]), sha256_text(src["text"].strip())
        flags = {g: bool(groups.at[idx, g]) for g in GROUPS}
        for model in caches:
            a, o = score(model, sha_rw, gold), score(model, sha_or, gold)
            rows.append({"solver": model, "output_id": r["output_id"], "source_id": r["source_id"],
                         "generator": item["generator"], "transformation": item["transformation"], **flags,
                         **{f"rw_{k}": v for k, v in a.items()}, **{f"or_{k}": v for k, v in o.items()}})
    cols = ["solver", "output_id", "source_id", "generator", "transformation", *GROUPS,
            *(f"{p}_{k}" for p in ("rw", "or") for k in ("greedy", "mean4", "nonum"))]
    return pd.DataFrame(rows, columns=cols), stats


def verdict(hyp: str, lo: float, hi: float) -> str:
    if not hyp or np.isnan(lo) or np.isnan(hi):
        return ""
    if hyp == ">0":
        return "supported" if lo > 0 else "contradicted" if hi < 0 else "inconclusive"
    if hyp == "<0":
        return "supported" if hi < 0 else "contradicted" if lo > 0 else "inconclusive"
    return "consistent (CI covers 0)" if lo <= 0 <= hi else "not supported (CI excludes 0)"


def summarise(frame: pd.DataFrame, b: int = B, seed: int = SEED) -> pd.DataFrame:
    """Per solver x metric x group x transformation: mean accuracy of the originals (one entry per paired rewrite),
    of the rewrites, the paired difference and its source-clustered bootstrap 95% CI."""
    cols = ["solver", "metric", "group", "transformation", "hypothesis", "primary", "n_rewrites", "n_sources",
            "acc_original", "acc_rewrite", "diff", "ci_lo", "ci_hi", "n_up", "n_down", "n_tie", "verdict",
            "nonum_rewrite", "nonum_original", "boot"]
    rows = []
    for solver in sorted(frame["solver"].unique()):
        for metric in METRICS:
            f = frame[frame["solver"] == solver].dropna(subset=[f"rw_{metric}", f"or_{metric}"])
            for group in GROUPS:
                for tf in TRANSFORMS:
                    in_tf = f["transformation"].isin(LLM_TFS) if tf == "llm_all" else f["transformation"].eq(tf)
                    cell = f[f[group].astype(bool) & in_tf]
                    if cell.empty:
                        continue
                    d = (cell[f"rw_{metric}"] - cell[f"or_{metric}"]).to_numpy()
                    long = pd.DataFrame({"source_id": cell["source_id"].to_numpy(), "d": d})
                    if long["source_id"].nunique() >= 2:
                        point, lo, hi = cluster_boot(long, lambda x: x["d"].mean(), b, seed)
                    else:
                        point, lo, hi = float(d.mean()), np.nan, np.nan
                    hyp = HYPOTHESIS.get(group, "")
                    rows.append({"solver": solver, "metric": metric, "group": group, "transformation": tf,
                                 "hypothesis": hyp,
                                 "primary": metric == "mean4" and tf == "llm_all" and group in PRIMARY_GROUPS,
                                 "n_rewrites": len(cell), "n_sources": int(cell["source_id"].nunique()),
                                 "acc_original": float(cell[f"or_{metric}"].mean()),
                                 "acc_rewrite": float(cell[f"rw_{metric}"].mean()), "diff": float(point),
                                 "ci_lo": float(lo), "ci_hi": float(hi), "n_up": int((d > 0).sum()),
                                 "n_down": int((d < 0).sum()), "n_tie": int((d == 0).sum()),
                                 "verdict": verdict(hyp, lo, hi), "nonum_rewrite": float(cell["rw_nonum"].mean()),
                                 "nonum_original": float(cell["or_nonum"].mean()), "boot": b})
    return pd.DataFrame(rows, columns=cols)


def _ci(r) -> str:
    if np.isnan(r["ci_lo"]):
        return f"{r['diff']:+.3f}"
    return f"{r['diff']:+.3f} [{r['ci_lo']:+.3f}, {r['ci_hi']:+.3f}]"


def _show(t: pd.DataFrame) -> str:
    if t.empty:
        return "(no rows)"
    t = t.assign(diff_ci=[_ci(r) for _, r in t.iterrows()])
    return md(t[["solver", "group", "transformation", "n_rewrites", "n_sources", "acc_original", "acc_rewrite",
                 "diff_ci", "verdict"]])


def write_md(table: pd.DataFrame, frame: pd.DataFrame, stats: Counter, models: list[str], prompt_sha: str,
             path: Path, b: int = B) -> None:
    """Short markdown summary (aggregates only)."""
    w = [f"# Solve test ({stats.get('run', RUN_ID)})\n",
         "Weak solvers answer each original and each labelled first-pass rewrite with one prompt "
         f"(`prompts/{PROMPT}.txt`, sha256 `{prompt_sha[:12]}`); answers are scored against the ORIGINAL gold. "
         "Accuracy per text = share correct over 4 solves (greedy T=0 seed 2880 + 3 samples T=0.7 seeds 1-3). "
         "diff = acc(rewrite) - acc(original), mean over rewrites; 95% CI: source-clustered bootstrap "
         f"(B={b}). Method: `docs/methods/solve_test.md`.\n",
         f"Solvers: {', '.join(f'`{m}`' for m in models)}. Labelled first-pass rewrites: "
         f"{stats.get('labelled_first_pass', 0)}; paired with a solvable original: {stats.get('paired', 0)} "
         f"(no rewrite record {stats.get('no_rewrite_record', 0)}, non-numeric gold "
         f"{stats.get('non_numeric_gold', 0)}, label text != solved text {stats.get('label_text_mismatch', 0)}).\n"]
    if frame.empty or table.empty:
        w.append("\nNo solves found: run `python src/solve_test.py solve` in the GPU job first.\n")
        Path(path).write_text("\n".join(w), encoding="utf-8")
        return
    w.append("\n## Solver accuracy on the originals\n")
    orig = []
    for m in models:
        f = frame[frame["solver"] == m].drop_duplicates("source_id")
        orig.append({"solver": m, "sources": len(f), "acc_mean4": f["or_mean4"].mean(), "acc_greedy": f["or_greedy"].mean(),
                     "rewrites_with_4_solves": int(frame[frame["solver"] == m]["rw_mean4"].notna().sum()),
                     "no_number_rewrites": frame[frame["solver"] == m]["rw_nonum"].mean()})
    w.append(md(pd.DataFrame(orig)) + "\n")
    t = table[(table["metric"] == "mean4") & (table["transformation"] == "llm_all")]
    w.append("\n## All LLM rewrites (plain + chunked + naive), mean of 4 solves\n")
    w.append("Primary cells: SAFE (=0), leak_only (>0, 'easier to solve'), changed_math (<0, 'the task changed').\n")
    w.append(_show(t) + "\n")
    t = table[(table["metric"] == "mean4") & (table["transformation"] != "llm_all")
              & table["group"].isin(PRIMARY_GROUPS)]
    w.append("\n## By transformation, mean of 4 solves (exploratory; other groups in the CSV)\n")
    w.append(_show(t.sort_values(["solver", "group", "transformation"])) + "\n")
    w.append("\nGreedy-only results and parse-failure rates are in `solve_test.csv` (metric = greedy). "
             "No correction for multiple comparisons outside the primary cells.\n")
    Path(path).write_text("\n".join(w), encoding="utf-8")


def analyse(labels_path: Path, key_path: Path, rewrites: list[dict], sources: dict, cache_dir: Path,
            models: list[str], out_dir: Path, b: int = B, prompt: str = PROMPT, run: str = RUN_ID) -> pd.DataFrame:
    _, _, prompt_sha = load_prompt(prompt)
    labels = prepare(labels_path, key_path)
    caches = {m: load_cache(cache_path(cache_dir, m), prompt_sha) for m in models}
    frame, stats = paired_frame(labels, rewrites, sources, caches)
    stats["run"] = run
    table = summarise(frame, b)
    csv_path = write_analysis(out_dir, "solve_test", table)
    write_md(table, frame, stats, models, prompt_sha, Path(out_dir) / "solve_test.md", b)
    print(f"paired rewrites {stats['paired']} of {stats['labelled_first_pass']} labelled first-pass; "
          f"cached solves per solver: {', '.join(f'{m}={len(c)}' for m, c in caches.items())}")
    prim = table[table["primary"]]
    if len(prim):
        print(md(prim[["solver", "group", "n_rewrites", "acc_original", "acc_rewrite", "diff", "ci_lo", "ci_hi",
                       "verdict"]]))
    print(f"-> {csv_path} and {Path(out_dir) / 'solve_test.md'}")
    return table


# ------------------------------------------------------------------ synthetic data and fake solver (offline)

class FakeSolver:
    """Offline stand-in for a weak solver (tests, synthetic dry run). Reads the problem from the solve prompt: if it
    says 'the answer is N' it answers N, otherwise it adds the problem's numbers and is wrong (+7) with probability
    `p_wrong`, decided by a hash of (model, temperature, seed, prompt), so reruns are identical. No network."""

    name = "fake"

    def __init__(self, model: str, settings: dict, p_wrong: float = 0.4, log: list | None = None):
        self.model, self.settings, self.p_wrong = model, settings, p_wrong
        self.log = log if log is not None else []

    def generate(self, system: str, user: str, json_schema: dict | None = None) -> dict:
        self.log.append((self.model, self.settings["temperature"], self.settings["seed"], system, user))
        m = re.search(r"the answer is (\d+)", user)
        if m:
            ans = int(m.group(1))
        else:
            ans = sum(int(x) for x in re.findall(r"\d+", user))
            u = int(sha256_text(f"{self.model}|{self.settings['temperature']}|{self.settings['seed']}|{user}")[:8],
                    16) / 16 ** 8
            ans += 7 if u < self.p_wrong else 0
        style = ans % 3   # exercise the parser: marker line, bold marker with $, no marker at all
        text = ("Add the amounts.\nAnswer: {a}" if style == 0 else "So the total is {a}.\n**Answer:** ${a}"
                if style == 1 else "Adding gives {a} apples.").format(a=ans)
        return {"raw_output": text, "returned_model": f"fake-{self.model}", "response_id": None,
                "usage": {"input_tokens": 0, "output_tokens": 0}, "latency_s": 0.0, "stop_reason": "stop",
                "settings": self.settings}


def fake_factory(p_wrong: float = 0.4, log: list | None = None) -> Factory:
    return lambda model, settings: FakeSolver(model, settings, p_wrong, log)


def synthetic(n_sources: int = 48, seed: int = 0) -> tuple[list[dict], dict, pd.DataFrame, pd.DataFrame]:
    """(rewrites, sources, labels, key) with known effects for FakeSolver: SAFE rewrites reword, leak-only rewrites
    state the answer, changed-math rewrites change one quantity, UNSURE ones reword; the control keeps the text."""
    rng = np.random.default_rng(seed)
    rewrites, sources, labels, key = [], {}, [], []
    lab = {"safe": ("PASS", "PASS", "NO", "NONE", 0), "leak": ("PASS", "PASS", "NO", "NONE", 2),
           "changed": ("FAIL", "PASS", "YES", "NONE", 0), "unsure": ("UNSURE", "PASS", "UNSURE", "NEW", 0)}

    def add(sid, gen, tf, kind, text, repair=False):
        oid = f"syn|{gen}|{tf}|{sid}" + ("|repair1" if repair else "")
        aid = f"a{len(labels):05d}"
        mf, tp, solv, amb, lvl = lab[kind]
        labels.append({"annotation_id": aid, "annotator": "ADJ", "adaptation": text, "math_fidelity": mf,
                       "target_preserved": tp, "solvability_changed": solv, "ambiguity": amb, "leakage_level": lvl,
                       "presentation": 2, "abstention_appropriate": "NA", "failure_codes": ""})
        key.append({"annotation_id": aid, "output_id": oid, "source_id": sid, "generator": gen,
                    "transformation": "chunked" if gen == BASELINE else tf, "partition": "syn", "is_repair": repair,
                    "repair_of": oid.rsplit("|", 1)[0] if repair else ""})
        if not repair:
            rewrites.append({"output_id": oid, "source_id": sid, "generator": gen,
                             "transformation": tf_label(gen, tf), "text": text})

    for i in range(n_sources):
        sid = f"syn-{i:03d}"
        a, b = int(rng.integers(3, 60)), int(rng.integers(3, 60))
        sources[sid] = {"source_id": sid, "text": f"Ann has {a} apples. She buys {b} more apples. "
                                                  "How many apples does Ann have now?", "answer": str(a + b)}
        for gen in ("gen_a", "gen_b"):
            for tf in LLM_TFS:
                p = [0.2, 0.35, 0.35, 0.1] if tf == "naive" else [0.55, 0.2, 0.2, 0.05]
                kind = str(rng.choice(["safe", "leak", "changed", "unsure"], p=p))
                tag = f"({gen}, {tf})"                   # digit-free, so every rewrite text is distinct
                text = {"safe": f"Ann has {a} apples.\nShe gets {b} more apples {tag}.\nHow many apples now?",
                        "leak": f"Ann has {a} apples and gets {b} more. Put them together: the answer is {a + b}. "
                                f"How many apples now? {tag}",
                        "changed": f"Ann has {a} apples. She buys {b + 1} more apples. How many apples now? {tag}",
                        "unsure": f"Ann has {a} apples, maybe {b} more {tag}. How many apples now?"}[kind]
                if kind == "safe" and i % 8 == 0 and gen == "gen_a" and tf == "plain":
                    text = sources[sid]["text"]          # an abstention: the original returned unchanged
                add(sid, gen, tf, kind, text)
        add(sid, BASELINE, "chunked", "safe", f"- Ann has {a} apples.\n- She buys {b} more apples.\n"
                                              "Question: How many apples does Ann have now?")
    add("syn-000", "gen_a", "plain", "changed", "a repair row: never solved, never analysed", repair=True)
    return rewrites, sources, pd.DataFrame(labels), pd.DataFrame(key)


def dry_run(out_dir: Path, b: int = 500, n_sources: int = 48, models: tuple[str, ...] = ("fake-a", "fake-b")) -> pd.DataFrame:
    """Whole pipeline offline: synthetic labels/key CSVs -> FakeSolver solves (cached) -> analysis, all in out_dir."""
    out_dir = Path(out_dir)
    rewrites, sources, labels, key = synthetic(n_sources)
    out_dir.mkdir(parents=True, exist_ok=True)
    labels.to_csv(out_dir / "adjudicated.csv", index=False)
    key.to_csv(out_dir / "KEY.csv", index=False)
    keep = labelled_ids(out_dir / "KEY.csv")
    chosen, _ = select(rewrites, sources, keep)
    texts = texts_to_solve(chosen, sources)
    for s in solve(list(models), texts, out_dir / SUBDIR, fake_factory(), log_every=10 ** 9):
        print(s)
    return analyse(out_dir / "adjudicated.csv", out_dir / "KEY.csv", rewrites, sources, out_dir / SUBDIR,
                   list(models), out_dir / "analysis", b=b, run="synthetic")


# ------------------------------------------------------------------ cli

def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("plan", "solve", "analyse"):
        p = sub.add_parser(name)
        p.add_argument("--run", default=RUN_ID)
        p.add_argument("--models", nargs="+", default=list(MODELS), help="Ollama model tags of the solvers")
        p.add_argument("--labels", help="default data/annotations/<run>/adjudicated.csv")
        p.add_argument("--key", help="default data/annotations/<run>/KEY_DO_NOT_OPEN.csv")
        p.add_argument("--all-rewrites", action="store_true", help="solve unlabelled first-pass rewrites too")
        if name == "plan":
            p.add_argument("--sec-per-call", type=float, default=7.0)
        if name == "solve":
            p.add_argument("--base-url", required=True, help="Ollama OpenAI-compatible endpoint, e.g. .../v1")
            p.add_argument("--limit", type=int, help="at most this many new calls per solver (smoke test)")
            p.add_argument("--sequential", action="store_true", help="one solver at a time")
            p.add_argument("--native-threads", type=int, default=None,
                           help="use Ollama's native /api/chat with this num_thread (set to the job's CPU count)")
            p.add_argument("--workers", type=int, default=1,
                           help="requests in flight per solver (set OLLAMA_NUM_PARALLEL >= this on the server)")
        if name == "analyse":
            p.add_argument("--boot", type=int, default=B)
            p.add_argument("--analysis-dir", help="default data/outputs/<run>/analysis")
    p = sub.add_parser("synthetic", help="offline dry run with synthetic labels and a fake solver")
    p.add_argument("--out-dir", required=True)
    p.add_argument("--boot", type=int, default=500)
    args = ap.parse_args(argv)

    if args.cmd == "synthetic":
        dry_run(Path(args.out_dir), args.boot)
        return
    run_dir = OUTPUTS / args.run
    ann = ROOT / "data" / "annotations" / args.run
    labels = Path(args.labels) if args.labels else ann / "adjudicated.csv"
    key = Path(args.key) if args.key else ann / "KEY_DO_NOT_OPEN.csv"
    rewrites = load_rewrites(run_dir)
    sources = load_source_rows()
    cache_dir = run_dir / SUBDIR
    if args.cmd == "analyse":
        analyse(labels, key, rewrites, sources, cache_dir, args.models,
                Path(args.analysis_dir) if args.analysis_dir else run_dir / "analysis", args.boot, run=args.run)
        return
    keep = None if args.all_rewrites else labelled_ids(key)
    chosen, dropped = select(rewrites, sources, keep)
    texts = texts_to_solve(chosen, sources)
    by_tf = Counter(r["transformation"] for r in chosen)
    n_orig = len({r["source_id"] for r in chosen})
    calls = len(texts) * len(DRAWS)
    print(f"rewrites to solve: {len(chosen)} ({', '.join(f'{k} {v}' for k, v in sorted(by_tf.items()))}); "
          f"dropped: {dict(dropped) or 'none'}; originals: {n_orig}; unique texts: {len(texts)}; "
          f"calls per solver: {calls} ({len(DRAWS)} draws); solvers: {', '.join(args.models)}")
    if args.cmd == "plan":
        h = calls * args.sec_per_call / 3600
        print(f"estimate at {args.sec_per_call:.1f} s/call: {h:.1f} h per solver; {h:.1f} h wall if the "
              f"{len(args.models)} solvers run concurrently without slowing each other, {h * len(args.models):.1f} h "
              "if sequential")
        return
    factory = (ollama_native_factory(args.base_url, args.native_threads) if args.native_threads
               else ollama_factory(args.base_url))
    results = solve(args.models, texts, cache_dir, factory, limit=args.limit,
                    parallel=not args.sequential, workers=args.workers)
    for s in results:
        print(s)
    if any(s["missing_after"] for s in results):
        raise SystemExit(10)   # incomplete: the sbatch skips the analysis and a chained job resumes


if __name__ == "__main__":
    main()
