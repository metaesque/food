#!/usr/bin/env python3
"""Unit tests for mxy.food.BandChartRenderer zero-CDN SVG/HTML charts."""

import importlib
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

from mxy import food  # noqa: E402  # BandChartRenderer, DriEvaluator, NutrientCalculator, Paths


class TestBandChartRenderer(unittest.TestCase):
    """Verify inline SVG DRI corridors, month ticks, escaping, and zero-CDN."""

    @staticmethod
    def _sampleReport() -> dict:
        """Build a real 3-month DRI report from tracked sample_2026.log."""
        calc = food.NutrientCalculator()
        ev_doc = calc.evalFile(food.Paths().sampleLogPath())
        return food.DriEvaluator().evalSeries(ev_doc, age=57, sex="M", window=7)

    def test_renderSvg(self) -> None:
        """Render multi-month SVG with corridor rect, lines, ticks, and points."""
        rep = self._sampleReport()
        svg = food.BandChartRenderer.renderSvg("kcal", rep["series"]["kcal"])
        for needle in (
            'data-nutrient="kcal"',
            'data-role="dri-corridor"',
            'data-role="daily-line"',
            'data-role="rolling-line"',
            "2026-10",
            "2026-11",
            "2026-12",
            "MIN 2000",
            "MAX 2600",
        ):
            self.assertTrue(
                needle in svg,
                f"Missing {needle!r} in {len(svg)}B (head={svg[:120]!r})",
            )
        self.assertFalse("https://" in svg, "Zero-CDN invariant violated in SVG")

    def test_renderSvg_empty(self) -> None:
        """Render clean empty-state SVG when no days have been logged."""
        svg = food.BandChartRenderer.renderSvg(
            "protein_g", {"dates": [], "values": [], "unit": "g"}
        )
        self.assertTrue("No logged days" in svg, f"Missing empty label in {len(svg)}B")

    def test_renderDashboard(self) -> None:
        """Render standalone zero-CDN HTML dashboard with strict HTML escaping."""
        rep = self._sampleReport()
        buf = food.BandChartRenderer.renderDashboard(
            rep,
            nutrients=("kcal", "protein_g"),
            title='Food <tag> "Check"',
        )
        for needle in (
            "<!doctype html>",
            "Food &lt;tag&gt; &quot;Check&quot;",
            'data-nutrient="kcal"',
            'data-nutrient="protein_g"',
            "Profile 57M (51-70)",
        ):
            self.assertTrue(
                needle in buf,
                f"Missing {needle!r} in {len(buf)}B (head={buf[:120]!r})",
            )
        self.assertFalse("<tag>" in buf, "Unescaped tag leaked into dashboard HTML")
        self.assertFalse("https://" in buf, "Zero-CDN invariant violated in HTML")

    def test_writeCharts(self) -> None:
        """Write per-nutrient SVG files and index.html atomically to temp dir."""
        rep = self._sampleReport()
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp).resolve() / "charts"
            res = food.BandChartRenderer.writeCharts(
                rep, out_dir, nutrients=("kcal", "fiber_g")
            )
            self.assertEqual(res["chart_count"], 2)
            self.assertTrue((out_dir / "index.html").is_file())
            self.assertTrue((out_dir / "kcal.svg").is_file())
            self.assertTrue((out_dir / "fiber_g.svg").is_file())

    def test_flow_export(self) -> None:
        """Verify PEP 549 package export unwraps BandChartRenderer cleanly."""
        importlib.import_module("mxy.food.BandChartRenderer")
        self.assertTrue(isinstance(food.BandChartRenderer, type))


if __name__ == "__main__":
    unittest.main()
