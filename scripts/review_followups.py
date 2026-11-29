"""Follow-ups to the 2026-11-29 review: two aggregate tables (no per-item output).

  python scripts/review_followups.py
    analysis/judges_v2_if_split.csv      judge catches on careful-prompt failures that fail ONLY the "If…" rule
                                         vs every other failure, plus false alarms on human-SAFE rewrites,
                                         per judge and prompt (v1 = original, v2s = solve both, v2f = rubric + examples)
    analysis/agreement_by_condition.csv  SAFE agreement on the double-labelled items and each annotator against the
                                         final labels, overall and by prompt condition

Labels are joined to outputs in code (judges_v2.human_labels, the same join as `judges_v2.py analyse`).
"pure If" uses review_extras.sensitivity's definition: math codes only COND_OMIT / SOLVABILITY_CHANGE, no leak,
no new ambiguity, target kept.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

import pandas as pd  # noqa: E402

import judges_v2 as jv  # noqa: E402
from evaluate import cohen_kappa, derive  # noqa: E402
from review_extras import IF_ONLY, MATH_CODES, _codes  # noqa: E402


def if_split(run: Path, ann: Path) -> pd.DataFrame:
    lab = jv.human_labels(ann / "adjudicated.csv", ann / "KEY_DO_NOT_OPEN.csv")
    ids = set(jv.read_ids(run / jv.SUB / jv.IDS))
    lab = lab[lab.output_id.isin(ids)].drop_duplicates("output_id").copy()
    lvl = pd.to_numeric(lab.leakage_level, errors="coerce").fillna(0)
    math = lab.failure_codes.map(lambda s: _codes(s) & MATH_CODES)
    pure_if = (math.map(lambda c: bool(c) and c <= IF_ONLY) & (lvl == 0) & (lab.ambiguity != "NEW")
               & (lab.target_preserved == "PASS"))
    uns = lab.SAFE == 0
    groups = {"pure_if": uns & pure_if, "other_unsafe": uns & ~pure_if, "safe": ~uns}
    cfg1, cfg2 = jv.load_cfg(ROOT / "config.ollama-paid.yaml"), jv.load_cfg(ROOT / "config.ollama-paid-v2.yaml")
    out = []
    for var in jv.variants_for(cfg1, cfg2, run, run / jv.SUB):
        by = {r["output_id"]: r for r in var["rows"] if r.get("output_id") in ids}
        if var.get("sha"):
            by = {o: r for o, r in by.items() if r.get("critic_prompt_sha256") == var["sha"]}
        if not by:
            continue
        f = lab.output_id.map(lambda o: jv.flag(by[o], "not_safe") if o in by else pd.NA)
        row = {"judge": var["judge"], "prompt": var["prompt"], "n_judged": len(by)}
        for k, g in groups.items():
            have = g & f.notna()
            row[f"{k}_n"], row[f"{k}_flagged"] = int(have.sum()), int(f[have].astype(int).sum())
        out.append(row)
    return pd.DataFrame(out)


def agreement(ann: Path) -> pd.DataFrame:
    a, b = (derive(pd.read_csv(ann / f"sheet_{s}.csv")) for s in "AB")
    final = derive(pd.read_csv(ann / "adjudicated.csv"))[["annotation_id", "SAFE"]].rename(columns={"SAFE": "SAFE_F"})
    m = a.merge(b[["annotation_id", "SAFE", "math_fidelity"]], on="annotation_id", suffixes=("_A", "_B"))
    m = m.merge(final, on="annotation_id")
    cond = m["transformation_requested"]
    out = []
    for name, g in (("all shared", m), ("careful (plain+chunked)", m[cond.isin(["plain", "chunked"])]),
                    ("one-line (naive)", m[cond == "naive"])):
        fu = 1 - g.SAFE_F
        row = {"group": name, "n": len(g), "kappa_safe": cohen_kappa(g.SAFE_A, g.SAFE_B),
               "kappa_math_fidelity": cohen_kappa(g.math_fidelity_A, g.math_fidelity_B),
               "unsafe_A": 1 - g.SAFE_A.mean(), "unsafe_B": 1 - g.SAFE_B.mean(), "final_unsafe_n": int(fu.sum())}
        for s in "AB":
            row[f"sensitivity_{s}"] = float(((1 - g[f"SAFE_{s}"]) & fu).sum() / max(fu.sum(), 1))
            row[f"specificity_{s}"] = float((g[f"SAFE_{s}"] & g.SAFE_F).sum() / max(g.SAFE_F.sum(), 1))
        out.append(row)
    return pd.DataFrame(out)


def main() -> None:
    run, ann = ROOT / jv.RUN, ROOT / jv.ANN
    dest = run / "analysis"
    for name, df in (("judges_v2_if_split.csv", if_split(run, ann)), ("agreement_by_condition.csv", agreement(ann))):
        df.to_csv(dest / name, index=False)
        print(df.to_markdown(index=False, floatfmt=".3f"), f"\n-> {dest / name}\n")


if __name__ == "__main__":
    main()
