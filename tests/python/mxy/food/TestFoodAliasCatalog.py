#!/usr/bin/env python3
"""Unit tests for mxy.food.FoodAliasCatalog two-tier resolution."""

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

from mxy import food  # noqa: E402  # FoodAliasCatalog, Paths


class TestFoodAliasCatalog(unittest.TestCase):
    """Verify USDA lookups, branded aliases, recipes, overlays, and search."""

    def test_summary(self) -> None:
        """Load tracked seed catalog with >=35 USDA foods and >=15 aliases."""
        cat = food.FoodAliasCatalog()
        st = cat.summary()
        self.assertGreaterEqual(st["usda_count"], 35)
        self.assertGreaterEqual(st["branded_count"], 15)
        self.assertGreaterEqual(st["recipe_count"], 5)
        self.assertEqual(st["nutrient_count"], 20)
        self.assertIn("kcal", cat.nutrientKeys())
        self.assertEqual(cat.nutrientUnits()["vitamin_d" if False else "vit_d_mcg"], "mcg")

    def test_resolveFood(self) -> None:
        """Resolve Tier-1 USDA and Tier-2 branded aliases case-insensitively."""
        cat = food.FoodAliasCatalog()
        oats = cat.resolveFood("OATS")
        assert oats is not None
        self.assertEqual(oats["tier"], "usda")
        self.assertEqual(oats["per_100g"]["kcal"], 389.0)

        whey = cat.resolveFood("Optimum-Whey")
        assert whey is not None
        self.assertEqual(whey["tier"], "branded")
        self.assertEqual(whey["usda_ref"], "whey_protein")
        self.assertEqual(whey["default_serving_g"], 31.0)
        self.assertEqual(whey["unit_grams"]["scoop"], 30.0)

        fair = cat.resolveFood("fairlife_milk")
        assert fair is not None
        self.assertEqual(fair["tier"], "branded")
        self.assertEqual(fair["per_100g"]["protein_g"], 5.4)
        self.assertIsNone(cat.resolveFood("no_such_item"))

    def test_resolveRecipe(self) -> None:
        """Resolve composite recipes and prioritize recipe in resolveAny."""
        cat = food.FoodAliasCatalog()
        rec = cat.resolveRecipe("protein_oats")
        assert rec is not None
        self.assertEqual(rec["tier"], "recipe")
        self.assertEqual(len(rec["ingredients"]), 4)
        any_rec = cat.resolveAny("protein_oats")
        assert any_rec is not None
        self.assertEqual(any_rec["kind"], "recipe")
        any_food = cat.resolveAny("salmon_atlantic")
        assert any_food is not None
        self.assertEqual(any_food["kind"], "food")

    def test_fromDict(self) -> None:
        """Merge optional local overlay onto seed catalog cleanly."""
        with tempfile.TemporaryDirectory() as tmp:
            ov = Path(tmp).resolve() / "local_override.json"
            ov.write_text(
                json.dumps(
                    {
                        "branded_aliases": {
                            "my_bar": {
                                "brand": "Custom",
                                "serving_g": 45.0,
                                "per_100g": {"kcal": 400, "protein_g": 30},
                            }
                        }
                    }
                ),
                encoding="utf-8",
            )
            cat = food.FoodAliasCatalog(override_path=ov)
            self.assertTrue(cat.override_loaded)
            bar = cat.resolveFood("my_bar")
            assert bar is not None
            self.assertEqual(bar["per_100g"]["protein_g"], 30.0)

        mem = food.FoodAliasCatalog.fromDict(
            {"nutrients": {"kcal": "kcal"}, "usda_foods": {"x": {"per_100g": {"kcal": 100}}}},
            override={"usda_foods": {"x": {"per_100g": {"kcal": 120}}}},
        )
        self.assertEqual(mem.resolveFood("x")["per_100g"]["kcal"], 120.0)

    def test_search(self) -> None:
        """Filter catalog entries across USDA, branded, and recipe tiers."""
        cat = food.FoodAliasCatalog()
        hits = cat.search("salmon", limit=10)
        slugs = {h["slug"] for h in hits}
        self.assertIn("salmon_atlantic", slugs)
        self.assertIn("salmon_bowl", slugs)

    def test_flow_export(self) -> None:
        """Verify PEP 549 package export unwraps FoodAliasCatalog cleanly."""
        importlib.import_module("mxy.food.FoodAliasCatalog")
        self.assertTrue(isinstance(food.FoodAliasCatalog, type))


if __name__ == "__main__":
    unittest.main()
