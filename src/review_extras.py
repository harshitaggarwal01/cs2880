"""Analyses requested by the 2026-11-28 review. Aggregates only, except one LOCAL_ONLY file with item text.

  python src/review_extras.py --run data/outputs/ollama-v1
  -> analysis/judges_careful.csv   every judge and checker layer on the labelled careful-prompt rewrites only
     analysis/sensitivity.csv      SAFE rates: strict rubric vs a lenient "If" reading; A-only vs B-only items;
                                   each annotator vs the final labels on the shared items
     analysis/ltt_trained.csv      LTT / CRC on careful prompts with the trained checker's out-of-fold score,
                                   next to the checker's own risk score (200 source-level splits)
     analysis/example_candidates_LOCAL_ONLY.md   careful GSM8K failures with a clear math change, ranked by how
                                   many capable judges passed them (contains problem text: never commit)

Definitions match the rest of the pipeline: SAFE / UNSAFE from evaluate.derive; first-pass rows only
(evaluate._primary); a judge "catches" an item when its verdict is not SAFE (critic_matrix: missing or errored
verdicts count as not SAFE). Labels are joined to outputs in code through the key (evaluate.prepare).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import distill  # noqa: E402
import train_checker as tc  # noqa: E402
from conformal import crc_threshold, ltt_threshold, risk_score, split_by_source  # noqa: E402
from evaluate import derive  # noqa: E402

JUDGES = {"": "Qwen3 32B (free, primary)", "@gemma_c": "Gemma 3 12B (free)", "@llama_small_c": "Llama 3.2 3B (free)",
          "@haiku55c": "Claude Haiku 5.5", "@sonnet55c": "Claude Sonnet 5.5", "@luna6c": "GPT-6 Luna",
          "@sol61c": "GPT-6.1 Sol"}
CAREFUL = ("plain", "chunked")
MATH_CODES = {"QTY_CHANGE", "QTY_OMIT", "QTY_ADD", "UNIT_CHANGE", "ENTITY_CHANGE", "REL_CHANGE", "COND_OMIT",
              "COND_ADD", "QUANTIFIER_CHANGE", "ORDER_CHANGE", "TARGET_CHANGE", "SOLVABILITY_CHANGE", "CONTRADICTION",
              "AMBIGUITY_NEW", "FALSE_DISAMBIGUATION"}
IF_ONLY = {"COND_OMIT", "SOLVABILITY_CHANGE"}
CLEAR_MATH = MATH_CODES - IF_ONLY - {"AMBIGUITY_NEW"}


def _codes(s) -> set[str]:
    return {c.strip() for c in str(s if isinstance(s, str) else "").split(",") if c.strip()}


def _verdicts(run: Path, suffix: str) -> dict[str, int]:
    """output_id -> 1 if the judge's verdict is not SAFE (critic_matrix's rule)."""
    out = {}
    for f in ("generations", "ablation_generations"):
        p = run / f"{f}.verify-critic{suffix}-det-program.jsonl"
        if p.exists():
            for line in p.open():
                r = json.loads(line)
                c = r.get("critic") or {}
                out[r["output_id"]] = int(not (c and not c.get("_error") and c.get("overall") == "SAFE"))
    return out


def judges_careful(run: Path, df: pd.DataFrame, rows: dict[str, dict], p_trained: pd.Series) -> pd.DataFrame:
    car = df[df.transformation.isin(CAREFUL) & (df.generator != "deterministic")].drop_duplicates("output_id")
    unsafe = (1 - car.SAFE.astype(int)).to_numpy()
    out = []

    def row(name, flag):
        flag = np.asarray(flag, dtype=int)
        tp = int((flag & unsafe).sum())
        out.append({"checker": name, "n": len(car), "n_unsafe": int(unsafe.sum()), "caught": tp,
                    "recall": tp / max(unsafe.sum(), 1), "flag_rate": flag.mean(),
                    "precision": tp / flag.sum() if flag.sum() else np.nan, "false_safe": int(unsafe.sum() - tp)})

    for suf, name in JUDGES.items():
        v = _verdicts(run, suf)
        row(name, [v.get(o, 1) for o in car.output_id])
    det = [distill.det_flags(rows[o]) if o in rows else (0, 0) for o in car.output_id]
    row("Rules: REJECT", [d[0] for d in det])
    row("Rules: REJECT or REVIEW", [d[1] for d in det])
    row("Full checker: REJECT", [int(rows.get(o, {}).get("decision") == "REJECT") for o in car.output_id])
    row("Full checker: REJECT or REVIEW", [int(rows.get(o, {}).get("decision") in ("REJECT", "REVIEW"))
                                           for o in car.output_id])
    if len(p_trained):
        any_rate = np.mean([d[1] for d in det])
        p = p_trained.reindex(car.output_id).fillna(0).to_numpy()
        flag, _ = distill.top_k_flags(p, any_rate)
        row("Trained checker (leave-problem-out, same flag rate as rules)", flag)
    return pd.DataFrame(out)


def sensitivity(df: pd.DataFrame, ann: Path) -> pd.DataFrame:
    ai = df[df.generator != "deterministic"].drop_duplicates("output_id").copy()
    lvl = pd.to_numeric(ai.leakage_level, errors="coerce").fillna(0)
    math = ai.failure_codes.map(lambda s: _codes(s) & MATH_CODES)
    if_only = math.map(lambda c: bool(c) and c <= IF_ONLY)
    ai["SAFE_lenient_if"] = (ai.SAFE.astype(bool) | (if_only & (lvl == 0) & (ai.ambiguity != "NEW")
                                                     & (ai.target_preserved == "PASS"))).astype(int)
    ai["stratum"] = ai.transformation.map(lambda t: "realistic" if t == "naive" else t)
    out = []
    for s, g in list(ai.groupby("stratum")) + [("careful (plain+chunked)", ai[ai.transformation.isin(CAREFUL)])]:
        out.append({"analysis": "if_rule", "group": s, "n": len(g), "unsafe_strict": 1 - g.SAFE.mean(),
                    "unsafe_lenient_if": 1 - g.SAFE_lenient_if.mean(), "if_only_items": int(if_only[g.index].sum())})
        for src in ("A", "B"):
            h = g[g.source == src]
            if len(h):
                out.append({"analysis": "single_labelled", "group": f"{s} | {src} only", "n": len(h),
                            "unsafe_strict": 1 - h.SAFE.mean()})
    final = derive(pd.read_csv(ann / "adjudicated.csv"))
    for name in ("A", "B"):
        sheet = derive(pd.read_csv(ann / f"sheet_{name}.csv"))
        m = sheet.merge(final[["annotation_id", "SAFE"]], on="annotation_id", suffixes=("", "_final"))
        m = m[m.annotation_id.isin(set(pd.read_csv(ann / "sheet_A.csv").annotation_id)
                                    & set(pd.read_csv(ann / "sheet_B.csv").annotation_id))]
        fu = 1 - m.SAFE_final
        out.append({"analysis": "annotator_vs_final_shared", "group": name, "n": len(m),
                    "unsafe_strict": 1 - m.SAFE.mean(), "sensitivity": float(((1 - m.SAFE) & fu).sum() / max(fu.sum(), 1)),
                    "specificity": float((m.SAFE & m.SAFE_final).sum() / max(m.SAFE_final.sum(), 1))})
    return pd.DataFrame(out)


def ltt_trained(car: pd.DataFrame, n_splits: int = 200, seed: int = 2880, alphas=(0.05, 0.1, 0.2),
                delta: float = 0.1) -> pd.DataFrame:
    """car: output_id, source_id, unsafe, score_trained, score_checker. Calibrate on half the sources, test on the rest."""
    rng = np.random.default_rng(seed)
    out = []
    for score in ("score_trained", "score_checker"):
        for method in ("ltt", "crc"):
            for a in alphas:
                res = []
                for _ in range(n_splits):
                    cal, test = split_by_source(car, 0.5, int(rng.integers(1 << 31)))
                    s, u, g = cal[score].to_numpy(), cal.unsafe.to_numpy(), cal.source_id.to_numpy()
                    lam = ltt_threshold(s, u, a, delta, g) if method == "ltt" else crc_threshold(s, u, a, 1.0, g)
                    passed = test[score].to_numpy() <= lam
                    tu = test.unsafe.to_numpy().astype(bool)
                    res.append((passed.mean(), (tu & passed).sum() / passed.sum() if passed.any() else np.nan,
                                (tu & passed).mean(), not passed.any()))
                r = np.array(res, dtype=float)
                out.append({"score": score, "method": method, "alpha": a, "delta": delta if method == "ltt" else np.nan,
                            "n": len(car), "n_unsafe": int(car.unsafe.sum()), "pass_rate_mean": np.nanmean(r[:, 0]),
                            "pass_rate_lo": np.nanpercentile(r[:, 0], 2.5), "pass_rate_hi": np.nanpercentile(r[:, 0], 97.5),
                            "unsafe_among_passed_mean": np.nanmean(r[:, 1]) if np.isfinite(r[:, 1]).any() else np.nan,
                            "unsafe_and_passed_mean": np.nanmean(r[:, 2]), "frac_splits_pass_nothing": r[:, 3].mean()})
    return pd.DataFrame(out)


def examples(df, rows, srcs, rews, run: Path, out: Path, p_trained: pd.Series) -> int:
    car = df[df.transformation.isin(CAREFUL) & (df.generator != "deterministic") & (df.SAFE == 0)
             & df.source_id.str.startswith("gsm8k")].drop_duplicates("output_id")
    car = car[car.failure_codes.map(lambda s: bool(_codes(s) & CLEAR_MATH))]
    v = {name: _verdicts(run, suf) for suf, name in JUDGES.items()}
    capable = [n for n in JUDGES.values() if "Llama" not in n]
    car = car.assign(passed_by=[sum(1 - v[n].get(o, 1) for n in capable) for o in car.output_id])
    car = car.sort_values(["passed_by", "output_id"], ascending=[False, True])
    lines = ["# Example candidates (LOCAL ONLY: problem text)", "",
             "Careful-prompt GSM8K rewrites humans labelled UNSAFE with a clear math change (not only the 'If' rule), "
             "ranked by how many of the 6 capable judges passed them.", ""]
    for _, r in car.head(12).iterrows():
        o = r.output_id
        lines += [f"## {o}", "", f"- passed by {r.passed_by}/6 judges: "
                  + ", ".join(f"{n}={'SAFE' if not v[n].get(o, 1) else 'flag'}" for n in JUDGES.values()),
                  f"- checker decision: {rows.get(o, {}).get('decision')}; trained-checker p = "
                  f"{p_trained.get(o, float('nan')):.2f}",
                  f"- labels: math {r.math_fidelity}, target {r.target_preserved}, solvability {r.solvability_changed}, "
                  f"leak {r.leakage_level}; codes {r.failure_codes}", f"- evidence: {r.evidence}", "",
                  "Original:", "", "```text", str(srcs.get(r.source_id, "")), "```", "", "Rewrite:", "", "```text",
                  str(rews.get(o, "")), "```", ""]
    out.write_text("\n".join(lines))
    return len(car)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="data/outputs/ollama-v1")
    ap.add_argument("--splits", type=int, default=200)
    a = ap.parse_args()
    run = Path(a.run)
    ann = Path(__file__).resolve().parents[1] / "data" / "annotations" / run.name
    df, rows_list, srcs, rews = tc._load_run(run, None, None)
    rows = {r["output_id"]: r for r in rows_list}
    # trained checker: out-of-fold P(UNSAFE) on the careful items, exactly as train_checker.fit_eval builds it
    car = df[df.transformation.isin(CAREFUL) & (df.generator != "deterministic")].drop_duplicates("output_id")
    car = car[car.output_id.isin(rows) & car.output_id.isin(rews) & car.source_id.isin(srcs)].reset_index(drop=True)
    unsafe = (1 - car.SAFE.astype(int)).to_numpy()
    det_X = pd.DataFrame([distill.features(rows[o], srcs[s]) for o, s in zip(car.output_id, car.source_id)]).to_numpy(float)
    p = tc.leave_source_out_scores(det_X, [srcs[s] for s in car.source_id], [rews[o] for o in car.output_id], unsafe,
                                   car.source_id.to_numpy(), tc.resolve_backend("auto"))
    p_trained = pd.Series(p, index=car.output_id)
    an = run / "analysis"
    j = judges_careful(run, df, rows, p_trained)
    j.to_csv(an / "judges_careful.csv", index=False)
    print(j.round(3).to_string(index=False), "\n")
    s = sensitivity(df, ann)
    s.to_csv(an / "sensitivity.csv", index=False)
    print(s.round(3).to_string(index=False), "\n")
    lt = ltt_trained(car.assign(unsafe=unsafe, score_trained=p,
                                score_checker=[risk_score(rows[o]) for o in car.output_id]), a.splits)
    lt.to_csv(an / "ltt_trained.csv", index=False)
    print(lt.round(3).to_string(index=False), "\n")
    n = examples(df, rows, srcs, rews, run, an / "example_candidates_LOCAL_ONLY.md", p_trained)
    print(f"{n} example candidates -> {an / 'example_candidates_LOCAL_ONLY.md'}")


if __name__ == "__main__":
    main()
