#!/usr/bin/env python3
"""Unit tests for mxy.food.LogParser 2026.log Meta-DSL grammar."""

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

from mxy import food  # noqa: E402  # LogParser, Paths


class TestLogParser(unittest.TestCase):
    """Verify day/meal/food headers, metadata tags, modifiers, and units."""

    def test_normSlug(self) -> None:
        """Normalize mixed case, spaces, and hyphens into snake_case slugs."""
        self.assertEqual(food.LogParser.normSlug("Chicken-Breast "), "chicken_breast")
        self.assertEqual(food.LogParser.normSlug("  Greek  Yogurt"), "greek_yogurt")

    def test_toGrams(self) -> None:
        """Convert explicit SI, imperial, and catalog unit overrides to grams."""
        lp = food.LogParser
        self.assertEqual(lp.toGrams(80, "g"), 80.0)
        self.assertEqual(lp.toGrams(0.5, "kg"), 500.0)
        self.assertEqual(lp.toGrams(2, "tbsp"), 30.0)
        self.assertAlmostEqual(lp.toGrams(4, "oz"), 113.398, places=2)
        self.assertEqual(lp.toGrams(2, "scoop", {"scoop": 31.0}), 62.0)
        self.assertIsNone(lp.toGrams(1, "unknown_unit"))

    def test_extractMeta(self) -> None:
        """Extract % HH:MM, bare or quoted @ location, and #: note cleanly."""
        m_quoted = food.LogParser.extractMeta(
            'oats 80 % 7:05 @ "Lethbridge Home" #: morning fuel'
        )
        self.assertEqual(m_quoted["body"], "oats 80")
        self.assertEqual(m_quoted["time_hm"], "07:05")
        self.assertEqual(m_quoted["location"], "Lethbridge Home")
        self.assertEqual(m_quoted["note"], "morning fuel")

        m_bare = food.LogParser.extractMeta("salmon 150 @ Calgary")
        self.assertEqual(m_bare["body"], "salmon 150")
        self.assertEqual(m_bare["location"], "Calgary")
        self.assertIsNone(m_bare["time_hm"])

    def test_parseIngredient(self) -> None:
        """Parse +, -, % modifiers, explicit units, and unitless gram fallback."""
        lp = food.LogParser
        base = lp.parseIngredient("oats 80")
        self.assertEqual(base["slug"], "oats")
        self.assertEqual(base["amount"], 80.0)
        self.assertEqual(base["unit"], "g")
        self.assertTrue(base["unitless"])

        added = lp.parseIngredient("+walnuts 28")
        self.assertEqual(added["op"], "add")
        self.assertEqual(added["modifier"], "+")
        self.assertEqual(added["amount"], 28.0)

        subbed = lp.parseIngredient("-chia_seeds 5g")
        self.assertEqual(subbed["op"], "sub")
        self.assertEqual(subbed["modifier"], "-")
        self.assertFalse(subbed["unitless"])

        scaled = lp.parseIngredient("protein_oats 120%")
        self.assertEqual(scaled["modifier"], "%")
        self.assertEqual(scaled["scale_pct"], 120.0)

        prefixed = lp.parseIngredient("1.5 tbsp olive_oil")
        self.assertEqual(prefixed["slug"], "olive_oil")
        self.assertEqual(prefixed["amount"], 1.5)
        self.assertEqual(prefixed["unit"], "tbsp")

    def test_parseText(self) -> None:
        """Parse day, meal, food headers, scoped notes, and location inheritance."""
        src = (
            "# ignored comment\n"
            'day: 2026-10-05 @ "Hays Farm"\n'
            "#: day scoped note\n"
            "breakfast % 08:15\n"
            "  #: meal scoped note\n"
            "  protein_oats 100%, +walnuts 28, -chia_seeds 5 #: leaf note\n"
            "meal: postworkout % 17:00 @ gym\n"
            "  food: shake: whey_protein 1 scoop, banana 118\n"
        )
        doc = food.LogParser.parseText(src, source="mem")
        self.assertEqual(len(doc["days"]), 1)
        day = doc["days"][0]
        self.assertEqual(day["date_ymd"], "2026-10-05")
        self.assertEqual(day["location"], "Hays Farm")
        self.assertEqual(day["notes"], ["day scoped note"])
        self.assertEqual(len(day["meals"]), 2)

        bfast = day["meals"][0]
        self.assertEqual(bfast["name"], "breakfast")
        self.assertEqual(bfast["notes"], ["meal scoped note"])
        entry0 = bfast["entries"][0]
        self.assertEqual(entry0["time_hm"], "08:15")
        self.assertEqual(entry0["location"], "Hays Farm")
        self.assertEqual(entry0["note"], "leaf note")
        self.assertEqual(len(entry0["ingredients"]), 3)

        post = day["meals"][1]
        self.assertEqual(post["name"], "postworkout")
        self.assertEqual(post["entries"][0]["label"], "shake")
        self.assertEqual(post["entries"][0]["location"], "gym")

    def test_parseFile(self) -> None:
        """Parse tracked sample_2026.log fixture and verify dri_bounds.json."""
        paths = food.Paths()
        doc = food.LogParser.parseFile(paths.sampleLogPath())
        self.assertEqual(len(doc["days"]), 9)
        months = {d["date_ymd"][:7] for d in doc["days"]}
        self.assertEqual(months, {"2026-10", "2026-11", "2026-12"})
        self.assertEqual(doc["warnings"], [])

        dri = json.loads(paths.driBoundsPath().read_text(encoding="utf-8"))
        self.assertIn("51-70", dri["profiles"]["M"])
        self.assertIn("51-70", dri["profiles"]["F"])

    def test_parseText_warns(self) -> None:
        """Record non-fatal warning when food appears before any day header."""
        with tempfile.TemporaryDirectory() as tmp:
            fp = Path(tmp).resolve() / "orphan.log"
            fp.write_text("oats 80\n2026-12-01\n  lunch\n    egg 100\n", encoding="utf-8")
            doc = food.LogParser.parseFile(fp)
            self.assertEqual(len(doc["warnings"]), 1)
            self.assertEqual(doc["warnings"][0]["reason"], "line_before_day")
            self.assertEqual(len(doc["days"]), 1)

    def test_flow_export(self) -> None:
        """Verify PEP 549 package export unwraps LogParser cleanly."""
        importlib.import_module("mxy.food.LogParser")
        self.assertTrue(isinstance(food.LogParser, type))


if __name__ == "__main__":
    unittest.main()
