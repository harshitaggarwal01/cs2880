"""Joint-adjudication workbook for the A/B disagreements, and the step that writes the decisions back.

  python src/adjudicate.py --ann data/annotations/ollama-v1                     # -> TO_ADJUDICATE.csv
  python scripts/adjudication_sheet.py export data/annotations/ollama-v1        # -> ADJUDICATE.xlsx
  # A and B decide every row together (DECISION = A, B, EDIT or TIEBREAK), save, then:
  python scripts/adjudication_sheet.py apply data/annotations/ollama-v1         # fills the *_final columns
  python src/adjudicate.py --ann data/annotations/ollama-v1 --resolved TO_ADJUDICATE.csv   # -> adjudicated.csv

Groups (most important first): G1 the two SAFE calls differ; G2 both not SAFE but a math/target/solvability/ambiguity
label differs; G3 both leak and only the leakage level (and maybe presentation) differs; G4 only presentation differs.
The tie-breaks T1 (G3: higher leakage level) and T2 (G4: lower presentation) are proposals: they apply only if A and B
set "Adopt tie-breaks" to YES on the START HERE tab, and only to rows whose DECISION is blank or TIEBREAK.
The workbook shows no model names, verifier decisions or AI labels.
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sheets_xlsx import ENUMS, SHOWN, validate  # noqa: E402

KEY6 = ["math_fidelity", "target_preserved", "solvability_changed", "ambiguity", "leakage_level", "presentation"]
SHOWN_LABELS = KEY6[:5] + ["leakage_type", "presentation", "adaptation_needed"]
FINAL_LABELS = SHOWN_LABELS + ["abstention_appropriate", "failure_codes", "evidence"]
COPY = ["adaptation_needed", "math_fidelity", "target_preserved", "solvability_changed", "ambiguity", "leakage_level",
        "leakage_type", "presentation", "abstention_appropriate", "failure_codes", "evidence", "confidence", "notes"]
GROUPS = {"G1": "SAFE differs: discuss", "G2": "both not SAFE, a math/target/solvability/ambiguity label differs",
          "G3": "both leak, only the level differs (tie-break T1)", "G4": "only presentation differs (tie-break T2)"}
ADOPT_CELL = "B4"
XLSX, CSV = "ADJUDICATE.xlsx", "TO_ADJUDICATE.csv"


def safe(r: pd.Series | dict, s: str) -> bool:
    return (r[f"math_fidelity_{s}"] == "PASS" and r[f"target_preserved_{s}"] == "PASS"
            and r[f"solvability_changed_{s}"] == "NO" and r[f"ambiguity_{s}"] != "NEW"
            and str(r[f"leakage_level_{s}"]) == "0")


def classify(r: pd.Series) -> tuple[str, str]:
    """(group, suggested annotator or '')."""
    diff = {k for k in KEY6 if r[f"{k}_A"] != r[f"{k}_B"]}
    if safe(r, "A") != safe(r, "B"):
        return "G1", ""
    if diff & {"math_fidelity", "target_preserved", "solvability_changed", "ambiguity"}:
        return "G2", ""
    if "leakage_level" in diff:
        return "G3", "A" if int(r.leakage_level_A) > int(r.leakage_level_B) else "B"
    pa, pb = (int(x) if str(x).strip() else 99 for x in (r.presentation_A, r.presentation_B))
    return "G4", "A" if pa < pb else "B"


def _pair(a: str, b: str) -> tuple[str, bool]:
    return (a, False) if a == b else (f"A {a or '-'}  /  B {b or '-'}", True)


def export(ann: Path) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter as col
    from openpyxl.worksheet.datavalidation import DataValidation

    out = ann / XLSX
    if out.exists():
        raise SystemExit(f"{out} exists (it may hold decisions); move it away first")
    t = pd.read_csv(ann / CSV, dtype=str, keep_default_na=False)
    t[["group", "suggested"]] = t.apply(lambda r: pd.Series(classify(r)), axis=1)
    t = t.sort_values(["group", "transformation_requested", "annotation_id"]).reset_index(drop=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "Adjudicate"
    cols = (["#", "group", "annotation_id", "requested", "ORIGINAL", "ADAPTATION"] + SHOWN_LABELS
            + ["failure codes", "evidence", "notes", "suggested", "DECISION"]
            + [f"final {c}" for c in FINAL_LABELS] + ["comment"])
    ws.append(cols)
    ix = {c: i + 1 for i, c in enumerate(cols)}
    red, yellow, grey = (PatternFill("solid", fgColor=c) for c in ("F8D7DA", "FFF4D6", "EEEEEE"))
    for n, r in t.iterrows():
        row = n + 2
        ws.cell(row, ix["#"], n + 1)
        ws.cell(row, ix["group"], r.group)
        ws.cell(row, ix["annotation_id"], r.annotation_id)
        ws.cell(row, ix["requested"], r.transformation_requested)
        ws.cell(row, ix["ORIGINAL"], r.original)
        ws.cell(row, ix["ADAPTATION"], r.adaptation)
        for c in SHOWN_LABELS:
            v, differs = _pair(r[f"{c}_A"], r[f"{c}_B"])
            cell = ws.cell(row, ix[c], v)
            if differs:
                cell.fill = red
            ws.cell(row, ix[f"final {c}"], "" if differs else v).fill = yellow
        for c, src in (("failure codes", "failure_codes"), ("evidence", "evidence"), ("notes", "notes")):
            a, b = r[f"{src}_A"], r[f"{src}_B"]
            ws.cell(row, ix[c], a if a == b else f"A: {a or '-'}\nB: {b or '-'}")
        ws.cell(row, ix["suggested"], f"{r.suggested} (T{1 if r.group == 'G3' else 2})" if r.suggested else "")
        ws.cell(row, ix["DECISION"]).fill = yellow
        for c in ("abstention_appropriate", "failure_codes", "evidence"):
            ws.cell(row, ix[f"final {c}"]).fill = yellow
        if r.abstention_appropriate_A == r.abstention_appropriate_B:
            ws.cell(row, ix["final abstention_appropriate"], r.abstention_appropriate_A)
        lines = max(len(r.original), len(r.adaptation)) / 50 + r.adaptation.count("\n")
        ws.row_dimensions[row].height = min(330, max(45, 15 * (lines + 1)))
    last = len(t) + 1
    widths = {"#": 5, "group": 6, "annotation_id": 12, "requested": 9, "ORIGINAL": 48, "ADAPTATION": 48,
              "failure codes": 26, "evidence": 34, "notes": 34, "suggested": 10, "DECISION": 11, "comment": 30,
              "final failure_codes": 22, "final evidence": 30}
    for c, i in ix.items():
        ws.column_dimensions[col(i)].width = widths.get(c, 13)
        h = ws.cell(1, i)
        h.font, h.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F3A5F")
        h.alignment = Alignment(wrap_text=True, vertical="center")
        for row in range(2, last + 1):
            ws.cell(row, i).alignment = Alignment(wrap_text=True, vertical="top")
    for row in range(2, last + 1):
        ws.cell(row, ix["group"]).fill = grey
    ws.row_dimensions[1].height = 34
    ws.freeze_panes = ws.cell(2, ix["math_fidelity"])
    ws.auto_filter.ref = f"A1:{col(len(cols))}{last}"
    lists = {"DECISION": ["A", "B", "EDIT", "TIEBREAK"], **{f"final {c}": v for c, v in ENUMS.items()
                                                             if f"final {c}" in ix}}
    for c, vals in lists.items():
        dv = DataValidation(type="list", formula1='"' + ",".join(vals) + '"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"{col(ix[c])}2:{col(ix[c])}{last}")

    counts = t.group.value_counts().to_dict()
    st = wb.create_sheet("START HERE", 0)
    rows = [
        ("Joint adjudication: SafeAdapt-Math main study", ""),
        ("What", f"{len(t)} items where A and B gave different labels. Decide each one together; about 1.5 min per "
                 "G1/G2 row. Red cells show the two answers; empty yellow cells are the ones to decide."),
        ("Tie-breaks", "T1 (G3, both leak, level differs): take the higher leakage level. T2 (G4, only presentation "
                       "differs): take the lower presentation score. Adopt both? Set the cell below to YES; then "
                       "every G3/G4 row with a blank DECISION takes its 'suggested' annotator."),
        ("Adopt tie-breaks", ""),
        ("Groups", "  ".join(f"{g} ({counts.get(g, 0)}): {d}." for g, d in GROUPS.items())),
        ("DECISION", "A = take all of A's labels. B = take all of B's labels. EDIT = use the yellow 'final' cells "
                     "(already filled where you agreed; fill the rest; blank failure codes/evidence fall back to "
                     "the annotator whose labels match yours best). TIEBREAK = apply T1/T2 to this row."),
        ("Rubric v1.2", "'If ...' is a condition: stating it as an event is math FAIL + solvability YES. A dangling "
                        "'If ...' bullet is ambiguity NEW. Level 3 = any value, range or set-up expression the student "
                        "had to work out. Relevance cues are level 2, step labels level 1. Any leak caps presentation "
                        "at 2. Full text: docs/annotation_guide.md."),
        ("Order", "Do G1 first (these decide the headline SAFE rate), then G2. G3 and G4 take one cell if you "
                  "adopt the tie-breaks."),
        ("When done", "Save and send the file back. Every row needs a DECISION (or an adopted tie-break)."),
    ]
    for k, v in rows:
        st.append([k, v])
    st.column_dimensions["A"].width, st.column_dimensions["B"].width = 20, 115
    st["A1"].font = Font(bold=True, size=14)
    for r in st.iter_rows(min_row=2):
        r[0].font, r[0].alignment = Font(bold=True), Alignment(vertical="top")
        r[1].alignment = Alignment(wrap_text=True, vertical="top")
    st[ADOPT_CELL].fill = yellow
    dv = DataValidation(type="list", formula1='"YES,NO"', allow_blank=True)
    st.add_data_validation(dv)
    dv.add(ADOPT_CELL)
    wb.active = 0
    wb.save(out)
    return out


def decide(row: dict, adopt: bool) -> tuple[str, str]:
    """(source of labels: A | B | EDIT, decision text) for one workbook row."""
    d = str(row.get("DECISION") or "").strip().upper()
    sug = str(row.get("suggested") or "").split(" ")[0]
    if d in ("A", "B", "EDIT"):
        return d, d
    if d and d != "TIEBREAK":
        raise ValueError(f"DECISION must be A, B, EDIT or TIEBREAK, not {d!r}")
    if d == "TIEBREAK" or (not d and adopt and sug):
        if not sug:
            raise ValueError("TIEBREAK on a row with no tie-break (G1/G2 rows need A, B or EDIT)")
        return sug, f"TIEBREAK {row['suggested']}"
    raise ValueError("no DECISION" + ("" if adopt else " (tie-breaks not adopted)"))


def apply(ann: Path, today: str | None = None) -> pd.DataFrame:
    from openpyxl import load_workbook

    today = today or date.today().isoformat()
    wb = load_workbook(ann / XLSX, data_only=True)
    adopt = str(wb["START HERE"][ADOPT_CELL].value or "").strip().upper() == "YES"
    ws = wb["Adjudicate"]
    head = [c.value for c in ws[1]]
    t = pd.read_csv(ann / CSV, dtype=str, keep_default_na=False)
    problems, seen = [], set()
    for cells in ws.iter_rows(min_row=2, values_only=True):
        w = {h: ("" if v is None else str(v).strip()) for h, v in zip(head, cells)}
        if not w.get("annotation_id"):
            continue
        aid = w["annotation_id"]
        seen.add(aid)
        i = t.index[t.annotation_id == aid][0]
        r = t.loc[i]
        try:
            src, text = decide(w, adopt)
        except ValueError as e:
            problems.append(f"{aid} ({w['group']}): {e}")
            continue
        if src in ("A", "B"):
            final = {c: r[f"{c}_{src}"] for c in COPY}
        else:
            final = {c: w.get(f"final {c}", "") for c in FINAL_LABELS}
            closest = max("AB", key=lambda s: sum(final[k] == r[f"{k}_{s}"] for k in KEY6))
            for c in ("failure_codes", "evidence", "abstention_appropriate"):
                final[c] = final[c] or r[f"{c}_{closest}"]
            final["confidence"] = "HIGH"
            final["notes"] = ""
        comment = w.get("comment", "")
        final["notes"] = f"Joint adjudication {today} ({text})" + (f": {comment}" if comment else "") + (
            f" | {final['notes']}" if final["notes"] else "")
        rec, probs, complete = validate({**{c: r[c] for c in SHOWN}, **final})
        if probs or not complete:
            problems += [f"{aid}: {p}" for p in probs or ["incomplete"]]
            continue
        for c in COPY:
            t.at[i, f"{c}_final"] = rec.get(c, final.get(c, ""))
    missing = set(t.annotation_id) - seen
    problems += [f"{m}: not in {XLSX}" for m in sorted(missing)]
    if problems:
        raise SystemExit(f"not applied ({len(problems)} problems):\n  " + "\n  ".join(problems[:80]))
    t.to_csv(ann / CSV, index=False)
    return t


def main() -> None:
    if len(sys.argv) != 3 or sys.argv[1] not in ("export", "apply"):
        raise SystemExit(__doc__)
    ann = Path(sys.argv[2])
    if sys.argv[1] == "export":
        print("wrote", export(ann))
    else:
        t = apply(ann)
        print(f"applied {len(t)} decisions to {ann / CSV}; next: "
              f"python src/adjudicate.py --ann {ann} --resolved {CSV}")


if __name__ == "__main__":
    main()
