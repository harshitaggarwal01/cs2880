import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))
import adjudication_sheet as adj  # noqa: E402
from make_annotation_sheets import LABEL_COLUMNS  # noqa: E402

CLEAN = {"adaptation_needed": "YES", "math_fidelity": "PASS", "target_preserved": "PASS",
         "solvability_changed": "NO", "ambiguity": "NONE", "leakage_level": "0", "leakage_type": "NONE",
         "presentation": "2", "abstention_appropriate": "NA", "failure_codes": "", "evidence": "",
         "confidence": "HIGH", "notes": ""}
COND = {**CLEAN, "math_fidelity": "FAIL", "solvability_changed": "YES", "failure_codes": "COND_OMIT",
        "evidence": "He sells 3 bags.", "notes": "If-clause stated as event"}


def _row(aid, a, b):
    r = {"annotation_id": aid, "transformation_requested": "plain", "model_status": "",
         "original": "If he sells 3 bags, how much does he earn?", "adaptation": "He sells 3 bags. How much?"}
    for c in LABEL_COLUMNS:
        r[f"{c}_A"], r[f"{c}_B"] = a[c], b[c]
    r.update({f"{c}_final": "" for c in LABEL_COLUMNS})
    return r


class AdjudicationSheetTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        rows = [_row("g1", CLEAN, COND),                                                  # SAFE differs
                _row("g3", {**COND, "leakage_level": "2", "leakage_type": "OPERATION", "evidence": "add"},
                     {**COND, "leakage_level": "3", "leakage_type": "INTERMEDIATE", "evidence": "36"}),
                _row("g4", {**CLEAN, "presentation": "1"}, {**CLEAN, "presentation": "3"})]
        pd.DataFrame(rows).to_csv(self.dir / adj.CSV, index=False)

    def _fill(self, decisions, adopt):
        from openpyxl import load_workbook
        adj.export(self.dir)
        wb = load_workbook(self.dir / adj.XLSX)
        wb["START HERE"][adj.ADOPT_CELL] = adopt
        ws = wb["Adjudicate"]
        head = [c.value for c in ws[1]]
        for row in ws.iter_rows(min_row=2):
            aid = row[head.index("annotation_id")].value
            for k, v in decisions.get(aid, {}).items():
                row[head.index(k)].value = v
        wb.save(self.dir / adj.XLSX)

    def test_groups_and_suggestions(self):
        t = pd.read_csv(self.dir / adj.CSV, dtype=str, keep_default_na=False)
        got = {r.annotation_id: adj.classify(r) for _, r in t.iterrows()}
        self.assertEqual(got, {"g1": ("G1", ""), "g3": ("G3", "B"), "g4": ("G4", "A")})

    def test_apply_with_tiebreaks(self):
        self._fill({"g1": {"DECISION": "B", "comment": "condition became an event"}}, "YES")
        t = adj.apply(self.dir, today="2026-11-28").set_index("annotation_id")
        self.assertEqual(t.loc["g1", "math_fidelity_final"], "FAIL")
        self.assertIn("condition became an event", t.loc["g1", "notes_final"])
        self.assertEqual(t.loc["g3", "leakage_level_final"], "3")       # T1: higher level
        self.assertEqual(t.loc["g4", "presentation_final"], "1")        # T2: lower presentation
        self.assertIn("TIEBREAK", t.loc["g4", "notes_final"])

    def test_edit_falls_back_to_closest_evidence(self):
        edit = {"DECISION": "EDIT", "final math_fidelity": "FAIL", "final solvability_changed": "YES"}
        self._fill({"g1": edit, "g3": {"DECISION": "A"}, "g4": {"DECISION": "B"}}, "NO")
        t = adj.apply(self.dir).set_index("annotation_id")
        self.assertEqual(t.loc["g1", "evidence_final"], "He sells 3 bags.")
        self.assertEqual(t.loc["g3", "leakage_level_final"], "2")
        self.assertEqual(t.loc["g4", "presentation_final"], "3")

    def test_missing_decision_without_tiebreaks_fails(self):
        self._fill({"g1": {"DECISION": "A"}}, "NO")
        with self.assertRaises(SystemExit) as e:
            adj.apply(self.dir)
        self.assertIn("tie-breaks not adopted", str(e.exception))


if __name__ == "__main__":
    unittest.main()
