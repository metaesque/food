#!/usr/bin/env python3
"""Unit tests for mxy.food.MetafoodCli subcommands and <=80-col output."""

import contextlib
import importlib
import io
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

from mxy import food  # noqa: E402  # MetafoodCli, Paths


class TestMetafoodCli(unittest.TestCase):
    """Verify parse, report, charts, export-qs, catalog, stage-web, and serve."""

    @staticmethod
    def _makePaths(tmp: str) -> food.Paths:
        """Create isolated metafood project tree seeded with tracked fixtures."""
        real = food.Paths()
        ws = (Path(tmp).resolve() / "projects").resolve()
        for sub in (
            "bin",
            "data/catalog",
            "data/fixtures",
            "data/logs",
            "docs",
            "lib",
            "tests",
            "web",
        ):
            (ws / "food" / sub).mkdir(parents=True, exist_ok=True)
        for src, dst in (
            (real.catalogPath(), ws / "food" / "data" / "catalog" / "usda_branded_catalog.json"),
            (real.driBoundsPath(), ws / "food" / "data" / "catalog" / "dri_bounds.json"),
            (real.sampleLogPath(), ws / "food" / "data" / "fixtures" / "sample_2026.log"),
        ):
            dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
        return food.Paths(projects_root=ws, environ={})

    def _runCapture(
        self, paths: food.Paths, argv: list[str]
    ) -> tuple[int, str]:
        """Execute MetafoodCli.main capturing stdout cleanly."""
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = food.MetafoodCli.main(argv, paths=paths)
        return rc, buf.getvalue()

    def _assertWidthAndClean(self, text: str) -> None:
        """Verify <=80-column table lines and zero inline backticks."""
        self.assertFalse("`" in text, "Unexpected backtick in CLI output")
        for line in text.splitlines():
            self.assertLessEqual(len(line), 80, line)

    def test_buildParser(self) -> None:
        """Register all expected subcommands with default profile options."""
        parser = food.MetafoodCli.buildParser()
        ns = parser.parse_args(["report", "--age", "40", "--sex", "F"])
        self.assertEqual(ns.command, "report")
        self.assertEqual(ns.age, 40)
        self.assertEqual(ns.sex, "F")

    def test_runParse(self) -> None:
        """Emit <=80-col parse summary and structured JSON payload."""
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._makePaths(tmp)
            rc, txt = self._runCapture(paths, ["parse"])
            self.assertEqual(rc, 0)
            self.assertTrue("[METAFOOD PARSE]" in txt, txt[:120])
            self._assertWidthAndClean(txt)

            rc_j, jtxt = self._runCapture(paths, ["parse", "--json"])
            self.assertEqual(rc_j, 0)
            doc = json.loads(jtxt)
            self.assertEqual(doc["day_count"], 9)
            self.assertEqual(doc["warning_count"], 0)

    def test_runReport(self) -> None:
        """Render <=80-col DRI corridor table and JSON report."""
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._makePaths(tmp)
            rc, txt = self._runCapture(paths, ["report", "--age", "57", "--sex", "M"])
            self.assertEqual(rc, 0)
            self.assertTrue("[METAFOOD DRI]" in txt, txt[:120])
            self._assertWidthAndClean(txt)

            rc_j, jtxt = self._runCapture(paths, ["report", "--json"])
            self.assertEqual(rc_j, 0)
            doc = json.loads(jtxt)
            self.assertEqual(doc["day_count"], 9)
            self.assertIn("kcal", doc["series"])

    def test_runCharts(self) -> None:
        """Write standalone zero-CDN SVG and HTML charts into isolated dir."""
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._makePaths(tmp)
            out_dir = Path(tmp).resolve() / "rendered_charts"
            rc, txt = self._runCapture(
                paths,
                ["charts", "--out-dir", str(out_dir), "--nutrients", "kcal,protein_g"],
            )
            self.assertEqual(rc, 0)
            self.assertTrue("[METAFOOD CHARTS]" in txt, txt[:120])
            self.assertTrue((out_dir / "index.html").is_file())
            self.assertTrue((out_dir / "kcal.svg").is_file())

    def test_runExport(self) -> None:
        """Export evaluated 2026.log JSONL for QS food stream ingestion."""
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._makePaths(tmp)
            rc, txt = self._runCapture(paths, ["export-qs", "--scope", "wade"])
            self.assertEqual(rc, 0)
            self.assertTrue("[METAFOOD EXPORT-QS]" in txt, txt[:120])
            self._assertWidthAndClean(txt)
            out_fp = paths.exportsDir() / "food_wade.jsonl"
            self.assertTrue(out_fp.is_file())
            first = json.loads(out_fp.read_text(encoding="utf-8").splitlines()[0])
            self.assertEqual(first["scope"], "wade")

    def test_runCatalog(self) -> None:
        """Search USDA, branded, and recipe entries in <=80-col TextTable."""
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._makePaths(tmp)
            rc, txt = self._runCapture(paths, ["catalog", "salmon"])
            self.assertEqual(rc, 0)
            self.assertTrue("salmon_atlantic" in txt, txt[:160])
            self._assertWidthAndClean(txt)

    def test_runStage(self) -> None:
        """Stage BorgWebServer dashboard bundle into portal_bundle."""
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._makePaths(tmp)
            rc, txt = self._runCapture(paths, ["stage-web", "--json"])
            self.assertEqual(rc, 0)
            doc = json.loads(txt)
            self.assertEqual(doc["artifact_count"], 2)

    def test_runServe(self) -> None:
        """Validate port-7712 server boot via --dry-run without socket bind."""
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._makePaths(tmp)
            rc, jtxt = self._runCapture(
                paths, ["serve", "--dry-run", "--local-root", "--json"]
            )
            self.assertEqual(rc, 0)
            doc = json.loads(jtxt)
            self.assertTrue(doc["ok"])
            self.assertEqual(doc["port"], 7712)
            self.assertEqual(doc["url"], "http://127.0.0.1:7712/")
            self.assertTrue(doc["dry_run"])

    def test_flow_export(self) -> None:
        """Verify PEP 549 package export unwraps MetafoodCli cleanly."""
        importlib.import_module("mxy.food.MetafoodCli")
        self.assertTrue(isinstance(food.MetafoodCli, type))


if __name__ == "__main__":
    unittest.main()
