#!/usr/bin/env python3
"""Unit tests for mxy.food.NutrientCalculator gram-weighted math."""

import importlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

PROJECT_ROOT = Path(__file__).resolve().parents[4]
PROJECTS_ROOT = PROJECT_ROOT.parent
for _cand in (
    PROJECT_ROOT / "lib" / "python",
    PROJECTS_ROOT / "core" / "lib" / "python",
):
    if _cand.is_dir() and str(_cand) not in sys.path:
        sys.path.insert(0, str(_cand))

from mxy import food  # noqa: E402  # LogParser, NutrientCalculator, Paths


class TestNutrientCalculator(unittest.TestCase):
    """Verify gram-weighted totals, +, -, % modifiers, unresolved, and JSONL."""

    def test_emptyTotals(self) -> None:
        """Return zeroed totals containing every catalog macro and micronutrient."""
        calc = food.NutrientCalculator()
        z = calc.emptyTotals()
        self.assertEqual(len(z), 20)
        self.assertEqual(z["kcal"], 0.0)
        self.assertEqual(z["omega3_g"], 0.0)

    def test_evalEntry(self) -> None:
        """Apply +, -, and % recipe modifiers with exact gram-weighted math."""
        calc = food.NutrientCalculator()
        doc = food.LogParser.parseText(
            "2026-10-05\n"
            "breakfast\n"
            "  protein_oats 100%, +walnuts 28, -chia_seeds 5\n"
        )
        ev = calc.evalEntry(doc["days"][0]["meals"][0]["entries"][0])
        by_slug = {it["slug"]: it["grams"] for it in ev["items"]}
        self.assertEqual(by_slug["oats"], 80.0)
        self.assertEqual(by_slug["optimum_whey"], 31.0)
        self.assertEqual(by_slug["blueberry"], 100.0)
        self.assertEqual(by_slug["chia_seeds"], 10.0)
        self.assertEqual(by_slug["walnuts"], 28.0)
        self.assertAlmostEqual(ev["total_grams"], 249.0, places=2)
        self.assertGreater(ev["totals"]["protein_g"], 40.0)
        self.assertEqual(ev["unresolved"], [])

    def test_evalEntry_subpct(self) -> None:
        """Subtract percentage of existing recipe ingredient cleanly."""
        calc = food.NutrientCalculator()
        doc = food.LogParser.parseText(
            "2026-10-18\n"
            "dinner\n"
            "  steak_sweet_potato 100%, -kerrygold_butter 50%\n"
        )
        ev = calc.evalEntry(doc["days"][0]["meals"][0]["entries"][0])
        by_slug = {it["slug"]: it["grams"] for it in ev["items"]}
        self.assertAlmostEqual(by_slug["kerrygold_butter"], 7.0, places=2)

    def test_evalEntry_unknown(self) -> None:
        """Record unresolved slugs non-fatally while computing known items."""
        calc = food.NutrientCalculator()
        doc = food.LogParser.parseText(
            "2026-10-10\n"
            "snack\n"
            "  mystery_elixir 50, oats 100\n"
        )
        ev = calc.evalEntry(doc["days"][0]["meals"][0]["entries"][0])
        self.assertEqual(ev["unresolved"], ["mystery_elixir"])
        self.assertAlmostEqual(ev["totals"]["kcal"], 389.0, places=1)

    def test_evalFile(self) -> None:
        """Evaluate tracked sample_2026.log across all 9 days with zero errors."""
        paths = food.Paths()
        calc = food.NutrientCalculator()
        res = calc.evalFile(paths.sampleLogPath())
        self.assertEqual(res["day_count"], 9)
        self.assertEqual(res["unresolved"], [])
        for day in res["days"]:
            self.assertGreater(day["totals"]["kcal"], 1500.0)
            self.assertGreater(day["totals"]["protein_g"], 90.0)

    def test_toExportRecords(self) -> None:
        """Emit deterministic SHA-256 meal and day export records."""
        calc = food.NutrientCalculator()
        doc = food.LogParser.parseText(
            "2026-12-01 @ Lethbridge\n"
            "breakfast % 08:00\n"
            "  oats 80, egg 100\n"
        )
        ev = calc.evalDoc(doc)
        r1 = calc.toExportRecords(ev, scope="wade")
        r2 = calc.toExportRecords(ev, scope="wade")
        self.assertEqual(len(r1), 2)
        self.assertEqual(r1[0]["record_kind"], "food_meal")
        self.assertEqual(r1[1]["record_kind"], "food_day")
        self.assertEqual(r1[0]["content_sha256"], r2[0]["content_sha256"])
        self.assertEqual(len(r1[0]["content_sha256"]), 64)

    def test_writeExportJsonl(self) -> None:
        """Atomically persist JSONL export file readable line-by-line."""
        calc = food.NutrientCalculator()
        ev = calc.evalFile(food.Paths().sampleLogPath())
        with tempfile.TemporaryDirectory() as tmp:
            out_p = Path(tmp).resolve() / "exports" / "food_2026.jsonl"
            summary = calc.writeExportJsonl(ev, out_p, scope="default")
            self.assertTrue(out_p.is_file())
            lines = out_p.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), summary["record_count"])
            first = json.loads(lines[0])
            self.assertEqual(first["schema_version"], 1)
            self.assertIn("content_sha256", first)

    def test_flow_export(self) -> None:
        """Verify PEP 549 package export unwraps NutrientCalculator cleanly."""
        importlib.import_module("mxy.food.NutrientCalculator")
        self.assertTrue(isinstance(food.NutrientCalculator, type))


if __name__ == "__main__":
    unittest.main()
