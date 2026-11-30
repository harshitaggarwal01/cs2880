"""Pre-registered held-out test (2026-11-29; docs/methods/heldout.md).

The 310 careful-prompt rewrites (plain + chunked, first pass) of the 62 study problems that were never labelled are a
held-out set for everything built after labelling: the rubric judge prompts, the learned checker and conformal risk
control. Everything that does not need labels is frozen and hashed BEFORE anyone labels them.

  python scripts/heldout.py select        # held-out ids -> <run>/judges_v2_heldout/careful_ids.txt (immutable)
  python scripts/heldout.py sheet         # blind sheet (no model, no prompt condition) + key, local only
  python scripts/heldout.py freeze        # label-free decisions + parameters from the labelled set; writes
                                          # docs/methods/heldout_prereg.json (commit it before labelling)
  python scripts/heldout.py freeze-judges # after the paid/free judge jobs: hash their held-out verdict files
  python scripts/heldout.py analyse       # after labelling: held-out metrics -> analysis/heldout.{csv,md}

Rows (texts, ids) stay local; only aggregates and hashes are committed.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

RUN = ROOT / "data" / "outputs" / "ollama-v1"
SUB_H = "judges_v2_heldout"
OUT_H = RUN / "heldout"
ANN_H = ROOT / "data" / "annotations" / "ollama-v1-heldout"
PREREG = ROOT / "docs" / "methods" / "heldout_prereg.json"
DECISIONS = OUT_H / "decisions_LOCAL_ONLY.csv"
SEED_H = 2881
ALPHA = 0.05
CAREFUL = ("plain", "chunked")
# best prompt per judge on the labelled 310 (analysis/judges_v2.csv), fixed here before any held-out label exists
PREREG_CRITICS = {"sol61c": "sol61c_v2s", "haiku55c": "haiku55c_v2f", "sonnet55c": "sonnet55c_v2f",
                  "luna6c": "luna6c_v2f", "qwen_big_c": "qwen_big_c_v2f"}
PRIMARY = "sol61c_v2s"
_IF = re.compile(r"\bif\b", re.I)


# ------------------------------------------------------------------ pure helpers (tested)

def heldout_ids(gens: list[dict], labelled: set[str]) -> list[str]:
    """Careful-prompt first-pass AI rewrites with text, study partitions only, not in the labelled set."""
    return sorted(g["output_id"] for g in gens
                  if g.get("transformation") in CAREFUL and g.get("generator") != "deterministic"
                  and not g.get("repair_of") and g.get("partition") != "dev" and g.get("adapted_problem")
                  and g["output_id"] not in labelled)


def question_sentence(text: str) -> str:
    """The question: last sentence with '?' on the last non-empty line, else that line's last sentence."""
    lines = [ln.strip() for ln in (text or "").strip().splitlines() if ln.strip()]
    last = lines[-1] if lines else ""
    sents = [s for s in re.split(r"(?<=[.?!])\s+", last) if s]
    q = [s for s in sents if "?" in s]
    return q[-1] if q else (sents[-1] if sents else "")


def if_restated(original: str, rewrite: str) -> int:
    """1 if the original's question carries an 'if' and the rewrite's question does not (written before labelling
    of the held-out set; one rule, no tuning)."""
    return int(bool(_IF.search(question_sentence(original))) and not _IF.search(question_sentence(rewrite)))


def annotation_id(output_id: str, seed: int = SEED_H) -> str:
    return "h" + hashlib.sha256(f"{seed}|{output_id}".encode()).hexdigest()[:10]


def sheet_rows(items: list[dict], sources: dict[str, str], seed: int = SEED_H) -> list[dict]:
    """Blind rows: no model and no prompt condition; order shuffled with `seed`."""
    from make_annotation_sheets import LABEL_COLUMNS
    items = sorted(items, key=lambda g: g["output_id"])
    random.Random(seed).shuffle(items)
    out = []
    for g in items:
        status = g.get("status") or ""
        out.append({"annotation_id": annotation_id(g["output_id"], seed), "transformation_requested": "hidden",
                    "model_status": status if status in ("NO_REWRITE_NEEDED", "REWRITTEN") else "",
                    "original": sources[g["source_id"]], "adaptation": g["adapted_problem"],
                    **{c: "" for c in LABEL_COLUMNS}})
    return out


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# ------------------------------------------------------------------ commands

def _gens() -> list[dict]:
    from common import read_jsonl
    return list(read_jsonl(RUN / "generations.jsonl"))


def cmd_select() -> int:
    import judges_v2 as jv
    labelled = set(jv.read_ids(RUN / jv.SUB / jv.IDS))
    gens = {g["output_id"]: g for g in _gens()}
    ids = heldout_ids(list(gens.values()), labelled)
    lab_src = {gens[i]["source_id"] for i in labelled if i in gens}
    ho_src = {gens[i]["source_id"] for i in ids}
    if lab_src & ho_src:
        print(f"FATAL: {len(lab_src & ho_src)} problems appear in both sets")
        return 4
    dest = RUN / SUB_H / jv.IDS
    text = "".join(i + "\n" for i in ids)
    if dest.exists() and dest.read_text() != text:
        print(f"FATAL: {dest} exists with different ids; the held-out set is immutable")
        return 4
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text)
    by = {}
    for i in ids:
        by[gens[i]["partition"]] = by.get(gens[i]["partition"], 0) + 1
    print(f"held-out: {len(ids)} rewrites of {len(ho_src)} problems {by}; labelled set: {len(labelled)} rewrites of "
          f"{len(lab_src)} problems; no problem in both -> {dest}")
    return 0


def cmd_sheet(force: bool) -> int:
    import judges_v2 as jv
    from evaluate import load_source_rows
    from sheets_xlsx import export
    ids = jv.read_ids(RUN / SUB_H / jv.IDS)
    gens = {g["output_id"]: g for g in _gens()}
    srcs = {s: (r.get("text") if isinstance(r, dict) else r) for s, r in load_source_rows().items()}
    ANN_H.mkdir(parents=True, exist_ok=True)
    csv_path, key_path = ANN_H / "sheet_H.csv", ANN_H / "KEY_DO_NOT_OPEN.csv"
    if (ANN_H / "sheet_H.xlsx").exists() and not force:
        print(f"FATAL: {ANN_H / 'sheet_H.xlsx'} exists (it may hold labels); use --force to overwrite")
        return 4
    rows = sheet_rows([gens[i] for i in ids], srcs)
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(key_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["annotation_id", "output_id", "source_id", "generator", "transformation", "partition"])
        for i in ids:
            g = gens[i]
            w.writerow([annotation_id(i), i, g["source_id"], g["generator"], g["transformation"], g["partition"]])
    export(csv_path, force=True)
    print(f"sheet: {len(rows)} rows, blind to model and prompt condition -> {ANN_H / 'sheet_H.xlsx'} (key written "
          f"alongside; do not open it before the labels are final)")
    return 0


def _labelled_careful():
    """The labelled careful-prompt set exactly as review_extras builds it (labels joined in code)."""
    import distill
    import train_checker as tc
    df, rows_list, srcs, rews = tc._load_run(RUN, None, None)
    rows = {r["output_id"]: r for r in rows_list}
    car = df[df.transformation.isin(CAREFUL) & (df.generator != "deterministic")].drop_duplicates("output_id")
    car = car[car.output_id.isin(rows) & car.output_id.isin(rews) & car.source_id.isin(srcs)].reset_index(drop=True)
    return car, rows, srcs, rews, distill, tc


def _git_head() -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def cmd_freeze() -> int:
    import numpy as np
    import pandas as pd

    import judges_v2 as jv
    from conformal import crc_threshold, risk_score
    from llm import load_prompt
    car, rows, srcs, rews, distill, tc = _labelled_careful()
    ids = jv.read_ids(RUN / SUB_H / jv.IDS)
    missing = [i for i in ids if i not in rows or i not in rews]
    if missing:
        print(f"FATAL: {len(missing)} held-out rewrites have no verify row or text")
        return 4
    gens = {g["output_id"]: g for g in _gens()}
    backend = tc.resolve_backend("auto")
    y = (1 - car.SAFE.astype(int)).to_numpy()
    groups = car.source_id.to_numpy()
    feat = lambda o, s: distill.features(rows[o], srcs[s])  # noqa: E731
    X_lab = pd.DataFrame([feat(o, s) for o, s in zip(car.output_id, car.source_id)])
    src_lab, rew_lab = [srcs[s] for s in car.source_id], [rews[o] for o in car.output_id]
    p_oof = tc.leave_source_out_scores(X_lab.to_numpy(float), src_lab, rew_lab, y, groups, backend)
    lam_learned = float(crc_threshold(p_oof, y, ALPHA, 1.0, groups))
    r_lab = np.array([risk_score(rows[o]) for o in car.output_id])
    lam_rules = float(crc_threshold(r_lab, y, ALPHA, 1.0, groups))
    # full model on all labelled careful items -> held-out scores (no held-out label exists)
    h_src = [gens[i]["source_id"] for i in ids]
    X_h = pd.DataFrame([feat(o, s) for o, s in zip(ids, h_src)]).reindex(columns=X_lab.columns, fill_value=0)
    f = tc.PairFeaturizer(backend).fit(src_lab, rew_lab)
    p_h = tc._fit_predict(X_lab.to_numpy(float), f.transform(src_lab, rew_lab), y, X_h.to_numpy(float),
                          f.transform([srcs[s] for s in h_src], [rews[o] for o in ids]), 0.5)
    det = np.array([distill.det_flags(rows[o]) for o in ids])
    flag_rate_ref = float(det[:, 1].mean())
    learned_flag, learned_thr = distill.top_k_flags(p_h, flag_rate_ref)
    r_h = np.array([risk_score(rows[o]) for o in ids])
    d = pd.DataFrame({"output_id": ids, "source_id": h_src,
                      "generator": [gens[i]["generator"] for i in ids],
                      "transformation": [gens[i]["transformation"] for i in ids],
                      "rules_reject": det[:, 0], "rules_any": det[:, 1],
                      "full_checker_flag": [int(rows[o].get("decision") in ("REJECT", "REVIEW")) for o in ids],
                      "learned_score": p_h, "learned_flag": learned_flag.astype(int),
                      "crc_pass_learned": (p_h <= lam_learned).astype(int), "risk_score": r_h,
                      "crc_pass_rules": (r_h <= lam_rules).astype(int),
                      "if_regex_flag": [if_restated(srcs[s], rews[o]) for o, s in zip(ids, h_src)]})
    cfg1, cfg2 = jv.load_cfg(ROOT / "config.ollama-paid.yaml"), jv.load_cfg(ROOT / "config.ollama-paid-v2.yaml")
    idset = set(ids)
    for var in jv.variants_for(cfg1, cfg2, RUN, RUN / jv.SUB):
        if var["prompt"] != "v1":
            continue
        by = {r["output_id"]: r for r in var["rows"] if r.get("output_id") in idset
              and r.get("critic_prompt_sha256") == var["sha"]}
        d[f"judge_v1_{var['judge']}"] = [jv.flag(by.get(o), "not_safe") if o in by else -1 for o in ids]
    OUT_H.mkdir(parents=True, exist_ok=True)
    d.to_csv(DECISIONS, index=False)
    specs = jv.v2_specs(cfg2)
    prereg = {
        "frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "git_head_before_freeze": _git_head(),
        "heldout": {"n": len(ids), "n_problems": len(set(h_src)), "ids_sha256": sha256_file(RUN / SUB_H / jv.IDS),
                    "problems_disjoint_from_labelled_set": True},
        "labelled_training_set": {"n": int(len(car)), "n_unsafe": int(y.sum())},
        "learned_checker": {"backend": backend, "C": 0.5, "trained_on": "all labelled careful-prompt rewrites",
                            "flag_rule": "top-k at the rules' REJECT-or-REVIEW flag rate on the held-out pool",
                            "flag_rate": flag_rate_ref, "score_threshold": float(learned_thr)},
        "crc": {"alpha": ALPHA, "lambda_learned": lam_learned, "lambda_rules_risk_score": lam_rules,
                "calibrated_on": "out-of-fold learned scores / rule risk scores of the labelled set",
                "guarantee_checked": "held-out share of rewrites both passed and unsafe <= alpha"},
        "if_regex": "flag if the original's question sentence has 'if' and the rewrite's does not "
                    "(scripts/heldout.py:if_restated)",
        "judges": {n: {"prompt": specs[n]["prompt"], "prompt_sha256": load_prompt(specs[n]["prompt"])[2]}
                   for n in PREREG_CRITICS.values()},
        "primary_endpoint": f"{PRIMARY}: recall on held-out human-UNSAFE and false-alarm rate on held-out SAFE, "
                            "compared with the labelled set (67/69, 32/241)",
        "secondary_endpoints": ["each pre-registered judge, original (v1) vs rubric prompt",
                                "learned checker vs rules at the same flag rate",
                                "CRC: held-out pass rate and share both passed and unsafe (alpha = 0.05)",
                                "if_regex baseline", "held-out unsafe rate and the share that is 'If…'-only"],
        "labels": "one annotator (the first author), blind to model and prompt condition, rubric v1.2 as adjudicated",
        "decisions_LOCAL_ONLY_sha256": sha256_file(DECISIONS),
        "judge_verdicts_sha256": {},
    }
    PREREG.write_text(json.dumps(prereg, indent=2) + "\n")
    print(f"frozen: {len(ids)} held-out rewrites; learned flags {int(learned_flag.sum())} "
          f"({flag_rate_ref:.1%} rate); CRC passes {int(d.crc_pass_learned.sum())} with the learned score, "
          f"{int(d.crc_pass_rules.sum())} with the rule score; if-regex flags {int(d.if_regex_flag.sum())} -> {PREREG}")
    return 0


def cmd_freeze_judges() -> int:
    import judges_v2 as jv
    pre = json.loads(PREREG.read_text())
    ids = set(jv.read_ids(RUN / SUB_H / jv.IDS))
    for name in PREREG_CRITICS.values():
        p = jv.out_file(RUN / SUB_H, name)
        n = sum(1 for r in jv.rows(p) if r.get("output_id") in ids) if p.exists() else 0
        pre["judge_verdicts_sha256"][name] = {"sha256": sha256_file(p) if p.exists() else None, "n_rows": n}
    pre["judges_frozen_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    PREREG.write_text(json.dumps(pre, indent=2) + "\n")
    print(json.dumps(pre["judge_verdicts_sha256"], indent=1))
    return 0


def cmd_analyse(boot: int) -> int:
    import pandas as pd

    import judges_v2 as jv
    from evaluate import cluster_boot, derive, verifier_metrics
    from sheets_xlsx import import_xlsx
    pre = json.loads(PREREG.read_text())
    if sha256_file(DECISIONS) != pre["decisions_LOCAL_ONLY_sha256"]:
        print("FATAL: frozen decisions changed after pre-registration")
        return 4
    done, problems = import_xlsx(ANN_H / "sheet_H.xlsx", ANN_H / "sheet_H_labels.csv")
    if problems:
        print(f"{len(problems)} sheet problems, e.g. {problems[:3]}")
    lab = derive(pd.read_csv(ANN_H / "sheet_H_labels.csv").fillna(""))
    key = pd.read_csv(ANN_H / "KEY_DO_NOT_OPEN.csv")[["annotation_id", "output_id"]]
    lab = lab.merge(key, on="annotation_id")
    d = pd.read_csv(DECISIONS).merge(lab[["output_id", "SAFE", "failure_codes", "leakage_level", "ambiguity",
                                          "target_preserved"]], on="output_id")
    print(f"{len(d)} of {pre['heldout']['n']} held-out rewrites labelled ({done} complete rows)")
    cfg2 = jv.load_cfg(ROOT / "config.ollama-paid-v2.yaml")
    specs = jv.v2_specs(cfg2)
    from paid_critics import row_cost
    spend = {}
    for name in PREREG_CRITICS.values():
        path = jv.out_file(RUN / SUB_H, name)
        if not path.exists():  # judge job not finished: its rows appear on the next run
            print(f"(no verdicts yet for {name})")
            continue
        rows = {r["output_id"]: r for r in jv.rows(path)}
        spend[f"judge_v2_{specs[name]['judge']}"] = sum(row_cost(r, cfg2["prices"]) for r in rows.values())
        d[f"judge_v2_{specs[name]['judge']}"] = [jv.flag(rows.get(o), "not_safe") if o in rows else -1
                                                 for o in d.output_id]
    out = []
    flag_cols = (["rules_reject", "rules_any", "full_checker_flag", "learned_flag", "if_regex_flag"]
                 + [c for c in d.columns if c.startswith("judge_")])
    for c in flag_cols:
        g = d[d[c] >= 0].copy()
        if g.empty:
            continue
        m = verifier_metrics(g.assign(_f=g[c].astype(int)), "_f", boot)
        out.append({"method": c, "n": len(g), "n_unsafe": int((g.SAFE == 0).sum()), "tp": m["tp"], "fp": m["fp"],
                    "recall": m["recall_unsafe"], "recall_lo": m["recall_ci"][0], "recall_hi": m["recall_ci"][1],
                    "false_alarm_rate": m["fp"] / max(int((g.SAFE == 1).sum()), 1), "precision": m["precision"],
                    "flag_rate": m["flag_rate"], "usd_spent": spend.get(c)})
    for c in ("crc_pass_learned", "crc_pass_rules"):
        joint = cluster_boot(d, lambda x, c=c: float(((x.SAFE == 0) & (x[c] == 1)).mean()), boot)
        out.append({"method": c, "n": len(d), "n_unsafe": int((d.SAFE == 0).sum()), "pass_rate": float(d[c].mean()),
                    "unsafe_and_passed": joint[0], "unsafe_and_passed_lo": joint[1], "unsafe_and_passed_hi": joint[2],
                    "alpha": ALPHA})
    rate = cluster_boot(d, lambda x: float((x.SAFE == 0).mean()), boot)
    out.append({"method": "heldout_unsafe_rate", "n": len(d), "n_unsafe": int((d.SAFE == 0).sum()),
                "rate": rate[0], "rate_lo": rate[1], "rate_hi": rate[2]})
    res = pd.DataFrame(out)
    dest = RUN / "analysis" / "heldout.csv"
    res.to_csv(dest, index=False)
    (RUN / "analysis" / "heldout.md").write_text(res.to_markdown(index=False, floatfmt=".3f") + "\n")
    print(res.to_markdown(index=False, floatfmt=".3f"), f"\n-> {dest}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["select", "sheet", "freeze", "freeze-judges", "analyse"])
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--boot", type=int, default=2000)
    a = ap.parse_args(argv)
    return {"select": cmd_select, "sheet": lambda: cmd_sheet(a.force), "freeze": cmd_freeze,
            "freeze-judges": cmd_freeze_judges, "analyse": lambda: cmd_analyse(a.boot)}[a.cmd]()


if __name__ == "__main__":
    raise SystemExit(main())
