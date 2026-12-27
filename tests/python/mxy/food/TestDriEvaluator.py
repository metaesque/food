#!/usr/bin/env python3
"""Unit tests for mxy.food.DriEvaluator age/sex DRI corridor math."""

import importlib
from pathlib import Path
import sys
import unittest

PROJECT_ROOT = Path(__file__).resolve().parents[4]
PROJECTS_ROOT = PROJECT_ROOT.parent
for _cand in (
    PROJECT_ROOT / "lib" / "python",
    PROJECTS_ROOT / "core" / "lib" / "python",
):
    if _cand.is_dir() and str(_cand) not in sys.path:
        sys.path.insert(0, str(_cand))

from mxy import food  # noqa: E402  # DriEvaluator, NutrientCalculator, Paths


class TestDriEvaluator(unittest.TestCase):
    """Verify age bands, sex profiles, corridor status, and rolling stats."""

    def test_ageBand(self) -> None:
        """Map adult ages into canonical National Academies DRI brackets."""
        ev = food.DriEvaluator
        self.assertEqual(ev.ageBand(25), "19-30")
        self.assertEqual(ev.ageBand(42), "31-50")
        self.assertEqual(ev.ageBand(57), "51-70")
        self.assertEqual(ev.ageBand(75), "71+")

    def test_normSex(self) -> None:
        """Normalize male/female labels and reject invalid sex values."""
        ev = food.DriEvaluator
        self.assertEqual(ev.normSex("male"), "M")
        self.assertEqual(ev.normSex("f"), "F")
        with self.assertRaises(ValueError):
            ev.normSex("unknown")

    def test_profileBounds(self) -> None:
        """Resolve distinct age/sex DRI bounds including calcium and iron."""
        dri = food.DriEvaluator()
        m57 = dri.profileBounds(age=57, sex="M")
        f30 = dri.profileBounds(age=28, sex="F")
        m75 = dri.profileBounds(age=75, sex="M")
        self.assertEqual(m57["kcal"], {"min": 2000.0, "max": 2600.0})
        self.assertEqual(m57["fiber_g"], {"min": 30.0, "max": None})
        self.assertEqual(f30["iron_mg"]["min"], 18.0)
        self.assertEqual(m57["iron_mg"]["min"], 8.0)
        self.assertEqual(m75["vit_d_mcg"]["min"], 20.0)
        self.assertEqual(dri.nutrientUnit("sodium_mg"), "mg")

    def test_classify(self) -> None:
        """Classify below, within, above, and unbounded values accurately."""
        cl = food.DriEvaluator.classify
        self.assertEqual(cl(1800.0, 2000.0, 2600.0), "below")
        self.assertEqual(cl(2200.0, 2000.0, 2600.0), "within")
        self.assertEqual(cl(2900.0, 2000.0, 2600.0), "above")
        self.assertEqual(cl(40.0, 30.0, None), "within")
        self.assertEqual(cl(10.0, None, None), "unbounded")

    def test_evalDay(self) -> None:
        """Evaluate single-day nutrient totals with pct_min and compliance."""
        dri = food.DriEvaluator()
        day = {
            "date_ymd": "2026-10-05",
            "totals": {"kcal": 2300.0, "protein_g": 120.0, "sodium_mg": 3100.0},
        }
        res = dri.evalDay(day, age=57, sex="M")
        self.assertEqual(res["age_band"], "51-70")
        self.assertEqual(res["nutrients"]["kcal"]["status"], "within")
        self.assertEqual(res["nutrients"]["sodium_mg"]["status"], "above")
        self.assertEqual(res["nutrients"]["fiber_g"]["status"], "below")
        self.assertEqual(res["nutrients"]["kcal"]["pct_min"], 115.0)

    def test_evalSeries(self) -> None:
        """Compute rolling averages and compliance across multi-month sample."""
        calc = food.NutrientCalculator()
        ev_doc = calc.evalFile(food.Paths().sampleLogPath())
        dri = food.DriEvaluator()
        rep = dri.evalSeries(ev_doc, age=57, sex="M", window=3)
        self.assertEqual(rep["day_count"], 9)
        self.assertEqual(rep["profile"], {"age": 57, "sex": "M", "age_band": "51-70"})
        prot = rep["series"]["protein_g"]
        self.assertEqual(len(prot["values"]), 9)
        self.assertEqual(len(prot["rolling_avg"]), 9)
        expected_r2 = round(sum(prot["values"][:3]) / 3.0, 2)
        self.assertAlmostEqual(prot["rolling_avg"][2], expected_r2, places=2)
        self.assertGreater(rep["overall_compliance_pct"], 0.0)

    def test_flow_export(self) -> None:
        """Verify PEP 549 package export unwraps DriEvaluator cleanly."""
        importlib.import_module("mxy.food.DriEvaluator")
        self.assertTrue(isinstance(food.DriEvaluator, type))


if __name__ == "__main__":
    unittest.main()
