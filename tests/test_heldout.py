"""Tests for scripts/heldout.py: held-out selection, the 'If…' baseline rule and the blind sheet."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

import heldout as H  # noqa: E402


def g(oid, tf="plain", gen="qwen_local", part="main", text="x", **kw):
    return {"output_id": oid, "transformation": tf, "generator": gen, "partition": part, "adapted_problem": text,
            "source_id": "s-" + oid, **kw}


class TestSelection(unittest.TestCase):
    def test_complement_of_labelled_careful_first_pass(self):
        gens = [g("a"), g("b", tf="chunked"), g("c"), g("d", tf="naive"), g("e", gen="deterministic"),
                g("f", repair_of="a"), g("h", part="dev"), g("i", text="")]
        self.assertEqual(H.heldout_ids(gens, {"c"}), ["a", "b"])

    def test_sorted_and_deterministic(self):
        gens = [g("z"), g("a"), g("m")]
        self.assertEqual(H.heldout_ids(gens, set()), ["a", "m", "z"])


class TestIfRule(unittest.TestCase):
    ORIG = "Rani has ten more crabs than Monic. If Bo has 40 crabs, how many crabs do they have?"

    def test_question_sentence(self):
        self.assertEqual(H.question_sentence(self.ORIG), "If Bo has 40 crabs, how many crabs do they have?")
        self.assertEqual(H.question_sentence("- Fact one.\nQuestion: How many?"), "Question: How many?")
        self.assertEqual(H.question_sentence("Find the total."), "Find the total.")
        self.assertEqual(H.question_sentence(""), "")

    def test_flags_restated_condition(self):
        self.assertEqual(H.if_restated(self.ORIG, "- Bo has 40 crabs.\nQuestion: How many crabs do they have?"), 1)

    def test_keeps_condition(self):
        self.assertEqual(H.if_restated(self.ORIG, "- Rani has ten more.\nQuestion: If Bo has 40 crabs, how many?"), 0)

    def test_no_if_in_original(self):
        self.assertEqual(H.if_restated("Bo has 40 crabs. How many?", "Question: How many?"), 0)

    def test_word_boundary(self):
        self.assertEqual(H.if_restated("If Al has 3, how many?", "Question: Cliff asks how many?"), 1)


class TestSheet(unittest.TestCase):
    def test_blind_rows(self):
        items = [g(f"o{i}", tf=("plain", "chunked")[i % 2], status="REWRITTEN") for i in range(6)]
        rows = H.sheet_rows(items, {it["source_id"]: "orig" for it in items})
        self.assertEqual({r["transformation_requested"] for r in rows}, {"hidden"})
        self.assertNotIn("generator", rows[0])
        self.assertTrue(all(r["annotation_id"].startswith("h") for r in rows))
        self.assertEqual(len({r["annotation_id"] for r in rows}), 6)
        again = H.sheet_rows(list(reversed(items)), {it["source_id"]: "orig" for it in items})
        self.assertEqual([r["annotation_id"] for r in rows], [r["annotation_id"] for r in again])

    def test_ids_differ_from_main_sheets(self):
        from make_annotation_sheets import annotation_id as main_id
        self.assertNotEqual(H.annotation_id("x")[1:], main_id("x", 2880)[1:])


if __name__ == "__main__":
    unittest.main()
