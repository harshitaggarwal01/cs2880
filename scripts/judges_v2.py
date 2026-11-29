"""Judge-prompt ablation: does a better critic prompt fix the judges on careful-prompt rewrites?

critic_v1 (as run) vs critic_v2_solve (solve both problems, compare answers and givens, rubric v1.2) vs
critic_v2_fewshot (critic_v1 + rubric v1.2 + 6 calibration-set examples), for the same judges and settings
(config.ollama-paid-v2.yaml changes only `prompt:`). Items: the 310 human-labelled careful-prompt rewrites (plain +
chunked, first pass, ollama-v1; 69 human-UNSAFE). Docs: docs/methods/judges_v2.md.

  python scripts/judges_v2.py select     # label<->output join in code -> <run>/judges_v2/careful_ids.txt (gitignored)
  python scripts/judges_v2.py project    # cost projection from the v1 rows on the same items; no calls, no key
  python scripts/judges_v2.py run        # paid v2 judges, cheapest first, hard cap (budget_usd, $12)
  python scripts/judges_v2.py run --critics qwen_big_c_v2s,qwen_big_c_v2f --allow-extract   # free judge (GPU job)
  python scripts/judges_v2.py analyse    # -> <run>/analysis/judges_v2.csv (aggregates only)

Spend rule: scripts/paid_critics.row_cost (host-reported cost, else tokens x config prices), summed over the v2
output files only (the v1 spend is sunk). Projection per row: the base judge's measured v1 cost on the same items,
scaled by the token-cost ratio of the longer v2 prompt, x1.25 (as paid_critics); once a critic has >= 10 v2 rows,
its measured v2 cost per row x1.25. A critic is skipped when spent + projected remainder > cap, re-checked before
every chunk (a critic that will not finish stops early); when only the 1.25 margin breaks the cap and nothing is
measured yet, 10 rows are run first as a probe and the measured cost decides. The cap is hard: each chunk is sized
so that even if every row in it costs the worst case (max_tokens of output, 1.5x the estimated input, +20%), spend
stays under the cap.
Resumable: verify.verify_file skips output_ids already in the output file; rows that failed for a technical reason
(no reply: auth, 429, network) are dropped before a rerun so they are retried; parse failures (a paid reply) stay.
Outputs: <run>/judges_v2/generations.verify-critic@NAME-det-program.jsonl (row-level, quotes problem text:
gitignored). The program layer reuses <run>/extractions.jsonl; `run` refuses to start when a needed text is not
cached (a CPU job has no local extractor, and 11434 may be someone else's server) unless --allow-extract.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from paid_critics import row_cost  # noqa: E402  (same spend rule as the v1 paid run)

RUN = "data/outputs/ollama-v1"
ANN = "data/annotations/ollama-v1"
SUB, IDS, GENS = "judges_v2", "careful_ids.txt", "generations.jsonl"
CAREFUL = ("plain", "chunked")
EXPECTED = (310, 69)                 # careful-prompt labelled rewrites / human-UNSAFE among them (2026-11-28 labels)
MARGIN, MIN_MEASURED, MAX_ERR = 1.25, 10, 0.05
# a-priori output tokens of a v2 prompt from the base judge's v1 output on the same item: a * out_v1 + b
OUT_TOKENS = {"critic_v2_solve": (1.0, 600), "critic_v2_fewshot": (1.2, 50)}
PROMPT_LABEL = {"critic_v1": "v1", "critic_v2_solve": "v2s", "critic_v2_fewshot": "v2f"}
BASES = ("not_safe", "reject")


# ------------------------------------------------------------------ config and files

def load_cfg(path: str | Path) -> dict:
    return yaml.safe_load((ROOT / path).read_text(encoding="utf-8"))   # ROOT / an absolute path is that path


def v2_specs(cfg: dict) -> dict[str, dict]:
    """The ablation critics: entries with both `prompt` and `judge` (the v1 primary is listed only for verify)."""
    return {c["name"]: c for c in cfg["critics"] if c.get("prompt") and c.get("judge")}


def is_paid(spec: dict) -> bool:
    return bool(spec.get("api_key_env"))


def out_file(out_dir: Path, name: str) -> Path:
    return Path(out_dir) / f"{Path(GENS).stem}.verify-critic@{name}-det-program.jsonl"


def v1_file(run_dir: Path, judge: str, primary: str) -> Path:
    tag = "critic" if judge == primary else f"critic@{judge}"
    return Path(run_dir) / f"{Path(GENS).stem}.verify-{tag}-det-program.jsonl"


def rows(p: Path) -> list[dict]:
    if not Path(p).exists():
        return []
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def read_ids(path: Path) -> list[str]:
    return [l.strip() for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


# ------------------------------------------------------------------ item selection

def careful_ids(labels, gens: dict[str, dict]) -> list[str]:
    """First-pass labelled careful-prompt (plain/chunked) rewrites that exist in generations.jsonl."""
    lab = labels
    if "is_repair" in lab:
        lab = lab[~lab["is_repair"].astype(str).str.lower().eq("true")]
    with_text = {o for o, g in gens.items() if g.get("adapted_problem")}
    keep = lab["transformation"].isin(CAREFUL) & lab["output_id"].isin(with_text)
    return sorted(lab.loc[keep, "output_id"].unique())


def human_labels(labels_path: Path, key_path: Path):
    """adjudicated labels joined to the key IN CODE (evaluate.prepare); nothing is printed."""
    from evaluate import prepare
    lab = prepare(labels_path, key_path)
    if "source_id" not in lab and "source_id_x" in lab:
        lab = lab.rename(columns={"source_id_x": "source_id"})
    return lab


# ------------------------------------------------------------------ cost model

def technical_failure(v: dict) -> bool:
    """A row whose critic call got no reply at all (auth, rate limit, network): nothing was paid for it."""
    c = v.get("critic") or {}
    m = c.get("_meta") or {}
    return bool(c.get("_error")) and not m.get("response_id") and not m.get("usage")


def purge_technical_failures(path: Path) -> int:
    """Drop no-reply rows so a rerun retries them (verify.done_ids would otherwise count them as done)."""
    vs = rows(path)
    keep = [v for v in vs if not technical_failure(v)]
    if len(keep) != len(vs):
        path.write_text("".join(json.dumps(v, ensure_ascii=False) + "\n" for v in keep), encoding="utf-8")
    return len(vs) - len(keep)


def v1_usage(v1_rows: list[dict], gens: dict[str, dict], sources: dict[str, str], ids: list[str], prices: dict
             ) -> list[tuple[int, int, int, float]]:
    """(v1 prompt chars, input tokens, output tokens, USD) per v1 row of the base judge on the selected items."""
    from llm import fill, load_prompt
    s1, u1, _ = load_prompt("critic_v1")
    want, out = set(ids), []
    for v in v1_rows:
        if v["output_id"] not in want or v["output_id"] not in gens:
            continue
        g = gens[v["output_id"]]
        u = ((v.get("critic") or {}).get("_meta") or {}).get("usage") or {}
        chars = len(s1) + len(fill(u1, problem_text=sources.get(g["source_id"], ""), candidate_text=g["adapted_problem"],
                                   transformation=g["transformation"]))
        out.append((chars, int(u.get("input_tokens", 0) or 0), int(u.get("output_tokens", 0) or 0), row_cost(v, prices)))
    return out


def prompt_extra_chars(prompt: str) -> int:
    from llm import load_prompt
    s1, u1, _ = load_prompt("critic_v1")
    s2, u2, _ = load_prompt(prompt)
    return len(s2) + len(u2) - len(s1) - len(u1)


def prior_per_row(spec: dict, usage: list[tuple[int, int, int, float]], prices: dict) -> tuple[float, float]:
    """(projected USD per row incl. MARGIN, worst-case USD per row) for a v2 critic, before any v2 row exists.

    Expected: the base judge's v1 cost on each item x (v2 token cost / v1 token cost), where v2 input = v1 input +
    the extra prompt characters at the judge's measured characters per token, and v2 output = a * v1 output + b
    (OUT_TOKENS). Worst case: 1.5x the largest estimated v2 input plus max_tokens of output at list price, +20%.
    """
    p = prices.get(spec["model"], {"in": 0, "out": 0})
    if not (p["in"] or p["out"]):
        return 0.0, 0.0
    a, b = OUT_TOKENS.get(spec.get("prompt", ""), (1.0, 0))
    extra = prompt_extra_chars(spec.get("prompt", "critic_v1"))
    tot_chars, tot_in = sum(u[0] for u in usage), sum(u[1] for u in usage)
    cpt = tot_chars / tot_in if tot_in else 4.0
    costs, in_max = [], 0.0
    for chars, i1, o1, c1 in usage or [(0, 2100, 900, 0.0)]:        # no v1 rows: paid_critics.PILOT_TOKENS
        i1 = i1 or chars / cpt
        i2, o2 = i1 + extra / cpt, a * o1 + b
        t1, t2 = i1 * p["in"] + o1 * p["out"], i2 * p["in"] + o2 * p["out"]
        costs.append(c1 * t2 / t1 if (c1 and t1) else t2 / 1e6)
        in_max = max(in_max, i2)
    max_out = (spec.get("settings") or {}).get("max_tokens", 4096)
    worst = 1.2 * (1.5 * in_max * p["in"] + max_out * p["out"]) / 1e6
    return MARGIN * sum(costs) / len(costs), worst


def measured_per_row(out_rows: list[dict], prices: dict) -> float | None:
    """MARGIN x the measured v2 USD per row, once there are MIN_MEASURED rows."""
    if len(out_rows) < MIN_MEASURED:
        return None
    return MARGIN * sum(row_cost(v, prices) for v in out_rows) / len(out_rows)


def spent(out_dir: Path, specs: dict[str, dict], prices: dict) -> float:
    return sum(row_cost(v, prices) for n, s in specs.items() if is_paid(s) for v in rows(out_file(out_dir, n)))


# ------------------------------------------------------------------ the capped run

def merge_worker_files(out: Path) -> int:
    """Append rows of leftover worker files (<out>.w<k>) to `out`, skipping ids already there, then delete them.
    Called before each critic starts (recovers rows from a job killed mid-chunk) and after each parallel chunk."""
    from common import append_jsonl
    from llm import done_ids
    have, n = (done_ids(out) if out.exists() else set()), 0
    for f in sorted(out.parent.glob(out.name + ".w*")):
        for r in rows(f):
            if r.get("output_id") and r["output_id"] not in have:
                append_jsonl(out, r)
                have.add(r["output_id"])
                n += 1
        f.unlink()
    return n


def run_critics(names: list[str], specs: dict[str, dict], cfg: dict, gens: dict[str, dict], ids: list[str],
                run_dir: Path, out_dir: Path, cap: float, chunk: int, sources: dict[str, str], prices: dict,
                priors: dict[str, tuple[float, float]], verify_fn=None, log=print, workers: int = 1) -> int:
    """Run `names` cheapest first on `ids` under `cap` (see module docstring). Returns 0, or 1 on a failure stop."""
    import verify
    from llm import done_ids
    verify_fn = verify_fn or verify.verify_file
    out_dir.mkdir(parents=True, exist_ok=True)
    skipped = []
    for name in sorted(names, key=lambda n: priors[n][0]):
        spec, out = specs[name], out_file(out_dir, name)
        if merge_worker_files(out):
            log(f"MERGED {name}: rows from an interrupted parallel chunk")
        purged = purge_technical_failures(out)
        if purged:
            log(f"RETRY {name}: {purged} rows without a reply were dropped and will be retried")
        done = done_ids(out)
        todo = [gens[i] for i in ids if i not in done]
        if not todo:
            log(f"DONE {name}: all {len(ids)} rows present")
            continue
        prior, worst = priors[name]
        measured = measured_per_row(rows(out), prices)
        per, now = measured or prior, spent(out_dir, specs, prices)
        probe = False
        if now + per * len(todo) > cap:
            if measured is None and now + prior / MARGIN * len(todo) <= cap:
                probe = True   # the a-priori guess is borderline: measure MIN_MEASURED rows, then decide
                log(f"PROBE {name}: projected ${per * len(todo):.2f} (${prior / MARGIN * len(todo):.2f} without the "
                    f"margin) is borderline at spent ${now:.2f}; measuring {MIN_MEASURED} rows first")
            else:
                log(f"SKIP {name}: spent ${now:.2f} + projected ${per * len(todo):.2f} > cap ${cap:.2f}")
                skipped.append(name)
                continue
        log(f"RUN  {name} ({spec['prompt']}): {len(todo)} rows, projected ${per * len(todo):.2f} "
            f"(spent so far ${now:.2f})")
        i = 0
        while i < len(todo):
            now, left = spent(out_dir, specs, prices), len(todo) - i
            have = rows(out)
            measured = measured_per_row(have, prices)
            per = measured or prior
            probing = probe and measured is None
            if not probing and now + per * left > cap:
                log(f"STOP {name}: spent ${now:.2f} + projected ${per * left:.2f} for the last {left} rows > cap "
                    f"${cap:.2f}; {i} new rows kept (rerun with a higher --cap to finish)")
                skipped.append(name)
                break
            n = min(chunk, left) if worst <= 0 else min(chunk, left, int((cap - now) // worst))
            if probing:
                n = min(n, max(1, MIN_MEASURED - len(have)))
            if n <= 0:
                log(f"STOP {name}: ${cap - now:.2f} left is below one worst-case row (${worst:.3f})")
                skipped.append(name)
                break
            part = todo[i:i + n]
            k = min(max(1, workers), len(part))
            if k == 1:
                verify_fn(part, run_dir / GENS, out, cfg, verify.ALL_LAYERS, name, spec, sources, False, False)
            else:   # k requests in flight: each worker writes its own file; merged into `out` by this thread
                from concurrent.futures import ThreadPoolExecutor
                jobs = [(part[j::k], out.parent / f"{out.name}.w{j}") for j in range(k)]
                with ThreadPoolExecutor(k) as ex:
                    list(ex.map(lambda jo: verify_fn(jo[0], run_dir / GENS, jo[1], cfg, verify.ALL_LAYERS, name, spec,
                                                     sources, False, False), jobs))
                merge_worker_files(out)
            i += n
            got = {v["output_id"]: v for v in rows(out)}
            tech = sum(technical_failure(got[g["output_id"]]) for g in part if g["output_id"] in got)
            if tech * 2 >= len(part):
                log(f"FAIL {name}: {tech}/{len(part)} calls got no reply (key, rate limit or network); stopping. "
                    f"They are retried on the next run.")
                return 1
        vs = rows(out)
        bad = sum(bool((v.get("critic") or {}).get("_error")) for v in vs)
        if bad > MAX_ERR * max(len(vs), 1):
            log(f"FAIL {name}: {bad}/{len(vs)} critic errors; stopping")
            return 1
    log(f"TOTAL v2 paid-judge spend: ${spent(out_dir, specs, prices):.2f} of ${cap:.2f} cap"
        + (f"; skipped or stopped {skipped}" if skipped else ""))
    return 0


# ------------------------------------------------------------------ analysis

def flag(row: dict | None, basis: str) -> int:
    """not_safe: the critic did not say SAFE (UNSAFE, UNSURE, error), as critic_matrix.says_safe.
    reject: the critic layer alone would REJECT (UNSAFE with a hard code, math FAIL or a leak), as layer_ablations."""
    import verify
    c = (row or {}).get("critic")
    if basis == "not_safe":
        return int(not (c and not c.get("_error") and c.get("overall") == "SAFE"))
    return int(verify.decide_subset(row or {"critic": None}, {"critic"})[0] == "REJECT")


def score_table(lab, variants: list[dict], b: int = 2000):
    """One row per (judge, prompt, basis). `lab`: output_id, source_id, SAFE for the selected items. Each variant:
    {judge, prompt, critic, rows, sha, prices}. Rows whose critic_prompt_sha256 differs from `sha` are excluded."""
    import pandas as pd
    from evaluate import mcnemar_exact, verifier_metrics
    lab = lab.drop_duplicates("output_id").reset_index(drop=True)
    flags: dict[tuple, dict[str, int]] = {}
    out, items = [], set(lab["output_id"])
    for var in variants:
        by = {r["output_id"]: r for r in var["rows"] if r.get("output_id") in items}
        mismatch = [o for o, r in by.items() if var.get("sha") and r.get("critic_prompt_sha256") != var["sha"]]
        for o in mismatch:
            by.pop(o)
        d = lab[lab["output_id"].isin(by)].copy()
        usd = sum(row_cost(r, var.get("prices", {})) for r in by.values())
        errors = sum(bool((r.get("critic") or {}).get("_error")) for r in by.values())
        for basis in BASES:
            base = {"judge": var["judge"], "prompt": var["prompt"], "critic": var["critic"], "basis": basis,
                    "n_items": len(lab), "n_judged": len(d), "n_unsafe": int((d["SAFE"] == 0).sum()),
                    "errors": errors, "prompt_sha_mismatch": len(mismatch), "usd_spent": round(usd, 4),
                    "usd_per_item": usd / len(d) if len(d) else float("nan")}
            if d.empty:
                out.append({**base, "status": "not run"})
                continue
            d["_flag"] = [flag(by[o], basis) for o in d["output_id"]]
            flags[(var["judge"], var["prompt"], basis)] = dict(zip(d["output_id"], d["_flag"]))
            m = verifier_metrics(d, "_flag", b)
            row = {**base, "status": "complete" if len(d) == len(lab) else "partial",
                   "tp": m["tp"], "fn": m["fn"], "fp": m["fp"], "tn": m["tn"], "recall": m["recall_unsafe"],
                   "recall_lo": m["recall_ci"][0], "recall_hi": m["recall_ci"][1], "precision": m["precision"],
                   "flag_rate": m["flag_rate"], "false_safe": m["fn"]}
            v1 = flags.get((var["judge"], "v1", basis))
            if var["prompt"] != "v1" and v1:
                uns = [o for o in d.loc[d["SAFE"] == 0, "output_id"] if o in v1]
                x = [flags[(var["judge"], var["prompt"], basis)][o] for o in uns]
                y = [v1[o] for o in uns]
                bb, cc, p = mcnemar_exact(x, y)
                row.update(paired_unsafe_n=len(uns), caught_v2_not_v1=bb, caught_v1_not_v2=cc, mcnemar_p=p,
                           recall_delta_vs_v1=(sum(x) - sum(y)) / len(uns) if uns else float("nan"))
            out.append(row)
    cols = ["judge", "prompt", "critic", "basis", "status", "n_items", "n_judged", "n_unsafe", "tp", "fn", "fp", "tn",
            "recall", "recall_lo", "recall_hi", "precision", "flag_rate", "false_safe", "errors", "usd_spent",
            "usd_per_item", "paired_unsafe_n", "caught_v2_not_v1", "caught_v1_not_v2", "recall_delta_vs_v1",
            "mcnemar_p", "prompt_sha_mismatch"]
    return pd.DataFrame(out).reindex(columns=cols)


def variants_for(cfg1: dict, cfg2: dict, run_dir: Path, out_dir: Path) -> list[dict]:
    """v1 (existing verify files of the base judges) then v2s / v2f (ablation files), judge by judge."""
    from llm import load_prompt
    from verify import critic_specs
    specs1, primary = critic_specs(cfg1)
    v2 = v2_specs(cfg2)
    v1_sha = load_prompt("critic_v1")[2]
    judges = list(dict.fromkeys(s["judge"] for s in v2.values()))
    out = []
    for j in judges:
        out.append({"judge": j, "prompt": "v1", "critic": j, "rows": rows(v1_file(run_dir, j, primary)),
                    "sha": v1_sha, "prices": cfg1["prices"]})
        for name, s in v2.items():
            if s["judge"] == j:
                out.append({"judge": j, "prompt": PROMPT_LABEL.get(s["prompt"], s["prompt"]), "critic": name,
                            "rows": rows(out_file(out_dir, name)), "sha": load_prompt(s["prompt"])[2],
                            "prices": cfg2["prices"]})
    return out


# ------------------------------------------------------------------ commands

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["select", "project", "run", "analyse"])
    ap.add_argument("--config", default="config.ollama-paid-v2.yaml")
    ap.add_argument("--base-config", default="config.ollama-paid.yaml", help="the v1 judges (existing verify files)")
    ap.add_argument("--run", default=RUN)
    ap.add_argument("--sub", default=SUB, help="output folder under the run; judges_v2_heldout = the pre-registered "
                    "held-out test (ids written by scripts/heldout.py select; analysed by scripts/heldout.py)")
    ap.add_argument("--labels", default=f"{ANN}/adjudicated.csv")
    ap.add_argument("--key", default=f"{ANN}/KEY_DO_NOT_OPEN.csv")
    ap.add_argument("--critics", help="comma-separated v2 critics (default: every paid v2 critic)")
    ap.add_argument("--cap", type=float, help="USD (default: budget_usd in --config)")
    ap.add_argument("--chunk", type=int, default=20, help="rows per verify call between cap checks")
    ap.add_argument("--workers", type=int, default=1, help="requests in flight per critic (free GPU judge: set "
                    "OLLAMA_NUM_PARALLEL >= this; paid judges: keep 1, the per-model rate limit applies)")
    ap.add_argument("--allow-extract", action="store_true", help="allow extractor calls for uncached texts (GPU job)")
    ap.add_argument("--boot", type=int, default=2000)
    a = ap.parse_args(argv)
    run_dir = ROOT / a.run
    out_dir = run_dir / a.sub
    ids_path = out_dir / IDS
    from common import read_jsonl
    gens = {g["output_id"]: g for g in read_jsonl(run_dir / GENS)}

    if a.cmd in ("select", "analyse") and a.sub != SUB:
        print(f"FATAL: `{a.cmd}` is for the labelled set only; for --sub {a.sub} use scripts/heldout.py")
        return 2
    if a.cmd == "select":
        lab = human_labels(ROOT / a.labels, ROOT / a.key)
        ids = careful_ids(lab, gens)
        n_unsafe = int((lab.drop_duplicates("output_id").set_index("output_id").loc[ids, "SAFE"] == 0).sum())
        out_dir.mkdir(parents=True, exist_ok=True)
        ids_path.write_text("".join(i + "\n" for i in ids), encoding="utf-8")
        print(f"selected {len(ids)} labelled careful-prompt rewrites ({n_unsafe} human-UNSAFE) -> {ids_path}")
        if (len(ids), n_unsafe) != EXPECTED:
            print(f"NOTE: expected {EXPECTED[0]} / {EXPECTED[1]}; the labels have changed since 2026-11-28")
        return 0 if ids else 4

    if not ids_path.exists():
        print(f"FATAL: {ids_path} missing; run `python scripts/judges_v2.py select` first")
        return 4
    ids = read_ids(ids_path)
    cfg1, cfg2 = load_cfg(a.base_config), load_cfg(a.config)
    specs = v2_specs(cfg2)

    if a.cmd == "analyse":
        lab = human_labels(ROOT / a.labels, ROOT / a.key)
        lab = lab[lab["output_id"].isin(ids)][["output_id", "source_id", "SAFE"]]
        table = score_table(lab, variants_for(cfg1, cfg2, run_dir, out_dir), b=a.boot)
        dest = run_dir / "analysis" / "judges_v2.csv"
        dest.parent.mkdir(parents=True, exist_ok=True)
        table.to_csv(dest, index=False)
        show = ["judge", "prompt", "basis", "status", "n_judged", "tp", "n_unsafe", "recall", "precision", "flag_rate",
                "false_safe", "usd_spent", "mcnemar_p"]
        print(table[show].to_markdown(index=False, floatfmt=".3f"))
        print(f"-> {dest}")
        return 0

    names = a.critics.split(",") if a.critics else [n for n, s in specs.items() if is_paid(s)]
    unknown = [n for n in names if n not in specs]
    if unknown:
        print(f"FATAL: unknown v2 critics {unknown}; config has {list(specs)}")
        return 2
    from verify import critic_specs, load_sources
    sources = load_sources()
    _, primary = critic_specs(cfg1)
    prices = cfg2["prices"]
    cap = a.cap if a.cap is not None else float(cfg2["budget_usd"])
    priors = {}
    for n in names:
        usage = v1_usage(rows(v1_file(run_dir, specs[n]["judge"], primary)), gens, sources, ids, cfg1["prices"])
        priors[n] = prior_per_row(specs[n], usage, prices)

    if a.cmd == "project":
        from llm import done_ids
        total = expected = spent(out_dir, specs, prices)
        print(f"{'critic':16s} {'prompt':18s} {'todo':>4s} {'$/row':>8s} {'projected':>9s} {'cumulative':>10s} "
              f"{'no-margin cum.':>14s} {'worst/row':>9s}  (x{MARGIN} margin; cap ${cap:.2f}; spent ${total:.2f})")
        for n in sorted(names, key=lambda x: priors[x][0]):
            done = done_ids(out_file(out_dir, n))
            todo = len([i for i in ids if i not in done])
            proj = priors[n][0] * todo
            total += proj
            expected += proj / MARGIN
            verdict = "fits" if total <= cap else ("borderline: PROBE 10 rows" if expected <= cap else "SKIP")
            print(f"{n:16s} {specs[n]['prompt']:18s} {todo:4d} {priors[n][0]:8.5f} {proj:9.2f} {total:10.2f} "
                  f"{expected:14.2f} {priors[n][1]:9.4f}  {verdict}")
        print("(the run re-projects from measured v2 cost after 10 rows per critic, and skips what no longer fits)")
        return 0

    # run
    missing = sorted({specs[n]["api_key_env"] for n in names if is_paid(specs[n])
                      and not os.environ.get(specs[n]["api_key_env"])})
    if missing:
        print(f"FATAL: {missing} not set (source ~/.config/safeadapt/openrouter.env); nothing was called")
        return 2
    from common import sha256_text
    cache = {r["key"] for r in read_jsonl(run_dir / "extractions.jsonl")} if (run_dir / "extractions.jsonl").exists() else set()
    texts = {t for i in ids for t in (sources.get(gens[i]["source_id"], ""), gens[i]["adapted_problem"])}
    uncached = sum(sha256_text(t) not in cache for t in texts)
    if uncached and not a.allow_extract:
        print(f"FATAL: {uncached} texts are not in {run_dir / 'extractions.jsonl'}; a CPU job must not call the local "
              f"extractor (use --allow-extract only inside a job that runs its own Ollama); nothing was called")
        return 3
    return run_critics(names, specs, cfg2, gens, ids, run_dir, out_dir, cap, a.chunk, sources, prices, priors,
                       log=lambda s: print(s, flush=True), workers=a.workers)


if __name__ == "__main__":
    sys.exit(main())
