"""'If…' prompt-fix experiment (2026-11-29; docs/methods/iffix.md).

chunked_v2 = chunked_v1 + "keep any 'If…' condition inside the question line". Same rewriters, problems and settings
(config.ollama-iffix.yaml, run ollama-v1-iffix); generated and checked by scripts/iffix.sbatch on one GPU.

  python scripts/iffix.py compare         # label-free: v1 vs v2 paired by (rewriter, problem) -> analysis/iffix.csv
  python scripts/iffix.py sheet           # blind spot-label sheet: 40 v2 + 20 v1 rewrites mixed (local only)
  python scripts/iffix.py analyse-labels  # after labelling: human unsafe rate v2 vs v1 on the same pairs

Primary endpoint (fixed before the job ran): among problems whose question carries an "if", the share of chunked
rewrites that drop it from the question (heldout.if_restated), v1 vs v2, paired McNemar test.
"""
from __future__ import annotations

import argparse
import csv
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

RUN1 = ROOT / "data" / "outputs" / "ollama-v1"
RUN2 = ROOT / "data" / "outputs" / "ollama-v1-iffix"
ANN_F = ROOT / "data" / "annotations" / "ollama-v1-iffix"
SEED_F = 2882
N_V2, N_V2_IF, N_V1 = 40, 30, 20


def _first_chunked(path: Path) -> dict[tuple[str, str], dict]:
    from common import read_jsonl
    out = {}
    for g in read_jsonl(path):
        if (g.get("transformation") == "chunked" and g.get("generator") != "deterministic" and not g.get("repair_of")
                and g.get("partition") != "dev"):
            out[(g["generator"], g["source_id"])] = g
    return out


def _verify(run: Path) -> dict[str, dict]:
    from common import primary_verify_files, read_jsonl
    rows = {}
    for f in primary_verify_files(run):
        for r in read_jsonl(f):
            if r["output_id"] not in rows or (r.get("critic") is not None and rows[r["output_id"]].get("critic") is None):
                rows[r["output_id"]] = r
    return rows


def pair_table(v1: dict, v2: dict, ver1: dict, ver2: dict, srcs: dict[str, str]):
    """One row per (rewriter, problem) present in both runs, with label-free outcomes for each version."""
    import pandas as pd

    import distill
    from heldout import _IF, if_restated, question_sentence
    rows = []
    for k in sorted(set(v1) & set(v2)):
        gen, sid = k
        r = {"generator": gen, "source_id": sid, "if_question": int(bool(_IF.search(question_sentence(srcs[sid]))))}
        for tag, g, ver in (("v1", v1[k], ver1), ("v2", v2[k], ver2)):
            text = g.get("adapted_problem") or ""
            vr = ver.get(g["output_id"])
            det = distill.det_flags(vr) if vr else (-1, -1)
            r.update({f"{tag}_ok": int(bool(text)), f"{tag}_if_dropped": if_restated(srcs[sid], text) if text else -1,
                      f"{tag}_rules_reject": det[0], f"{tag}_rules_any": det[1],
                      f"{tag}_decision": (vr or {}).get("decision") or "",
                      f"{tag}_critic_unsafe": int(((vr or {}).get("critic") or {}).get("overall") == "UNSAFE"),
                      f"{tag}_output_id": g["output_id"]})
        rows.append(r)
    return pd.DataFrame(rows)


def summarise(t, boot: int = 2000):
    import pandas as pd

    from evaluate import cluster_boot, mcnemar_exact
    out = []

    def paired(name, sub, col1, col2):
        s = sub[(sub[col1] >= 0) & (sub[col2] >= 0)]
        if s.empty:
            return
        b, c, p = mcnemar_exact(list(s[col2]), list(s[col1]))
        diff = cluster_boot(s, lambda x: float(x[col2].mean() - x[col1].mean()), boot)
        out.append({"outcome": name, "n_pairs": len(s), "v1": float(s[col1].mean()), "v2": float(s[col2].mean()),
                    "diff": diff[0], "diff_lo": diff[1], "diff_hi": diff[2], "v2_only": b, "v1_only": c,
                    "mcnemar_p": p})

    for tag in ("v1", "v2"):
        t[f"{tag}_flag"] = t[f"{tag}_decision"].isin(["REJECT", "REVIEW"]).astype(int).where(t[f"{tag}_decision"] != "", -1)
        t[f"{tag}_reject"] = (t[f"{tag}_decision"] == "REJECT").astype(int).where(t[f"{tag}_decision"] != "", -1)
    iq = t[t.if_question == 1]
    paired("PRIMARY: 'if' dropped from the question (problems whose question has 'if')", iq, "v1_if_dropped",
           "v2_if_dropped")
    for name, a, b in (("rules REJECT", "v1_rules_reject", "v2_rules_reject"),
                       ("rules REJECT or REVIEW", "v1_rules_any", "v2_rules_any"),
                       ("full free checker REJECT or REVIEW", "v1_flag", "v2_flag"),
                       ("full free checker REJECT", "v1_reject", "v2_reject"),
                       ("critic UNSAFE", "v1_critic_unsafe", "v2_critic_unsafe"),
                       ("format-valid rewrite", "v1_ok", "v2_ok")):
        paired(name + " (all problems)", t, a, b)
    paired("full free checker REJECT or REVIEW ('if' problems)", iq, "v1_flag", "v2_flag")
    return pd.DataFrame(out)


def cmd_compare(boot: int) -> int:
    import pandas as pd

    from evaluate import load_source_rows
    srcs = {s: (r.get("text") if isinstance(r, dict) else r) for s, r in load_source_rows().items()}
    v2_path = RUN2 / "generations.jsonl"
    if not v2_path.exists():
        print(f"FATAL: {v2_path} missing; run scripts/iffix.sbatch first")
        return 4
    t = pair_table(_first_chunked(RUN1 / "generations.jsonl"), _first_chunked(v2_path), _verify(RUN1), _verify(RUN2),
                   srcs)
    res = summarise(t, boot)
    for gen, g in t.groupby("generator"):   # the primary endpoint per rewriter
        sub = summarise(g.copy(), boot)
        row = sub[sub.outcome.str.startswith("PRIMARY")].assign(outcome=lambda x: x.outcome + f" | {gen}")
        res = pd.concat([res, row], ignore_index=True)
    dest = RUN1 / "analysis" / "iffix.csv"
    res.to_csv(dest, index=False)
    (RUN1 / "analysis" / "iffix.md").write_text(res.to_markdown(index=False, floatfmt=".3f") + "\n")
    print(f"{len(t)} pairs ({int(t.if_question.sum())} with an 'if' question)\n"
          + res.to_markdown(index=False, floatfmt=".3f") + f"\n-> {dest}")
    return 0


def cmd_sheet(force: bool) -> int:
    import pandas as pd

    import heldout
    import judges_v2 as jv
    from evaluate import load_source_rows
    from sheets_xlsx import export
    srcs = {s: (r.get("text") if isinstance(r, dict) else r) for s, r in load_source_rows().items()}
    labelled = set(jv.read_ids(RUN1 / jv.SUB / jv.IDS))
    v1, v2 = _first_chunked(RUN1 / "generations.jsonl"), _first_chunked(RUN2 / "generations.jsonl")
    t = pair_table(v1, v2, {}, {}, srcs)
    t = t[t.v1_output_id.isin(labelled) & (t.v2_ok == 1)]           # v1 twin has a human label
    iq, other = t[t.if_question == 1], t[t.if_question == 0]
    pick = (iq.sample(min(N_V2_IF, len(iq)), random_state=SEED_F).index.tolist()
            + other.sample(min(N_V2 - min(N_V2_IF, len(iq)), len(other)), random_state=SEED_F).index.tolist())
    v2_items = [v2[(t.loc[i, "generator"], t.loc[i, "source_id"])] for i in pick]
    rest = t.drop(index=pick)
    v1_items = [v1[(rest.loc[i, "generator"], rest.loc[i, "source_id"])]
                for i in rest.sample(min(N_V1, len(rest)), random_state=SEED_F).index]
    items = v2_items + v1_items
    ANN_F.mkdir(parents=True, exist_ok=True)
    if (ANN_F / "sheet_F.xlsx").exists() and not force:
        print(f"FATAL: {ANN_F / 'sheet_F.xlsx'} exists (it may hold labels); use --force")
        return 4
    rows = heldout.sheet_rows(items, srcs, SEED_F)
    with open(ANN_F / "sheet_F.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(ANN_F / "KEY_DO_NOT_OPEN.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["annotation_id", "output_id", "source_id", "generator", "version"])
        for g in items:
            w.writerow([heldout.annotation_id(g["output_id"], SEED_F), g["output_id"], g["source_id"], g["generator"],
                        "v2" if g["output_id"].startswith("ollama-v1-iffix|") else "v1"])
    export(ANN_F / "sheet_F.csv", force=True)
    print(f"spot sheet: {len(v2_items)} v2 + {len(v1_items)} v1 (re-label) rewrites, mixed and blind -> "
          f"{ANN_F / 'sheet_F.xlsx'}")
    return 0


def cmd_analyse_labels(boot: int) -> int:
    import pandas as pd

    import train_checker as tc
    from evaluate import cluster_boot, derive
    from sheets_xlsx import import_xlsx
    import_xlsx(ANN_F / "sheet_F.xlsx", ANN_F / "sheet_F_labels.csv")
    lab = derive(pd.read_csv(ANN_F / "sheet_F_labels.csv").fillna(""))
    key = pd.read_csv(ANN_F / "KEY_DO_NOT_OPEN.csv")
    lab = lab.merge(key, on="annotation_id")
    df, _, _, _ = tc._load_run(RUN1, None, None)
    final = df.drop_duplicates("output_id").set_index("output_id").SAFE
    # v1 twin of each v2 item: same rewriter and problem
    v1_ids = {(g, s): o for o, g, s in zip(df.output_id, df.generator, df.source_id) if "|chunked|" in o}
    v2 = lab[lab.version == "v2"].copy()
    v2["v1_final_SAFE"] = [final.get(v1_ids.get((g, s))) for g, s in zip(v2.generator, v2.source_id)]
    v2 = v2.dropna(subset=["v1_final_SAFE"])
    diff = cluster_boot(v2, lambda x: float((1 - x.SAFE).mean() - (1 - x.v1_final_SAFE).mean()), boot)
    re_ = lab[lab.version == "v1"].copy()
    re_["final"] = [final.get(o) for o in re_.output_id]
    out = pd.DataFrame([
        {"outcome": "human unsafe rate, v2 vs v1 twin (same rewriter and problem)", "n": len(v2),
         "v1": float((1 - v2.v1_final_SAFE).mean()), "v2": float((1 - v2.SAFE).mean()), "diff": diff[0],
         "diff_lo": diff[1], "diff_hi": diff[2]},
        {"outcome": "re-labelled v1 items: agreement with final labels", "n": len(re_),
         "agreement": float((re_.SAFE == re_.final).mean()),
         "relabel_safe_where_final_unsafe": int(((re_.SAFE == 1) & (re_.final == 0)).sum()),
         "relabel_unsafe_where_final_safe": int(((re_.SAFE == 0) & (re_.final == 1)).sum())}]
        + [{"outcome": f"human unsafe rate, v2 vs v1 twin | {gen}", "n": len(g),
            "v1": float((1 - g.v1_final_SAFE).mean()), "v2": float((1 - g.SAFE).mean())}
           for gen, g in v2.groupby("generator")])
    dest = RUN1 / "analysis" / "iffix_labels.csv"
    out.to_csv(dest, index=False)
    print(out.to_markdown(index=False, floatfmt=".3f"), f"\n-> {dest}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["compare", "sheet", "analyse-labels"])
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--boot", type=int, default=2000)
    a = ap.parse_args(argv)
    return {"compare": lambda: cmd_compare(a.boot), "sheet": lambda: cmd_sheet(a.force),
            "analyse-labels": lambda: cmd_analyse_labels(a.boot)}[a.cmd]()


if __name__ == "__main__":
    raise SystemExit(main())
