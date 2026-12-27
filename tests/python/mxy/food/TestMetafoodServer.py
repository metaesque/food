#!/usr/bin/env python3
"""Unit tests for mxy.food.MetafoodServer on default port 7712."""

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

from mxy import food  # noqa: E402  # MetafoodServer, Paths


class TestMetafoodServer(unittest.TestCase):
    """Verify port 7712 defaults, /api/* routes, SVG charts, and Borg wiring."""

    def _buildServer(self, tmp: str) -> food.MetafoodServer:
        """Create an isolated MetafoodServer backed by tracked sample_2026.log."""
        real_paths = food.Paths()
        ws = (Path(tmp).resolve() / "projects").resolve()
        for sub in ("bin", "data/catalog", "data/fixtures", "data/logs", "docs", "lib", "tests", "web"):
            (ws / "food" / sub).mkdir(parents=True, exist_ok=True)
        for src, dst in (
            (real_paths.catalogPath(), ws / "food" / "data" / "catalog" / "usda_branded_catalog.json"),
            (real_paths.driBoundsPath(), ws / "food" / "data" / "catalog" / "dri_bounds.json"),
            (real_paths.sampleLogPath(), ws / "food" / "data" / "fixtures" / "sample_2026.log"),
        ):
            dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
        (ws / "food" / "web" / "index.html").write_text(
            "<!doctype html><html><body>MetaFood UI</body></html>\n",
            encoding="utf-8",
        )
        paths = food.Paths(projects_root=ws, environ={})
        return food.MetafoodServer(paths=paths, clock_fn=lambda: 1700000100.0)

    def test_resolveLogPath(self) -> None:
        """Fall back to tracked sample_2026.log and prefer data/logs/*.log."""
        with tempfile.TemporaryDirectory() as tmp:
            srv = self._buildServer(tmp)
            self.assertEqual(srv.DEFAULT_PORT, 7712)
            self.assertEqual(srv.resolveLogPath().name, "sample_2026.log")
            custom = srv.paths.logsDir() / "2026.log"
            custom.write_text("2026-12-22\nbreakfast\n  oats 80\n", encoding="utf-8")
            self.assertEqual(srv.resolveLogPath(), custom.resolve())

    def test_dispatchRequest(self) -> None:
        """Serve /api/summary, /api/dri, and /api/catalog with query filters."""
        with tempfile.TemporaryDirectory() as tmp:
            srv = self._buildServer(tmp)
            st_sum, _, b_sum = srv.dispatchRequest("GET", "/api/summary")
            self.assertEqual(st_sum, 200)
            doc_sum = json.loads(b"".join(b_sum))
            self.assertEqual(doc_sum["port"], 7712)
            self.assertEqual(doc_sum["day_count"], 9)

            st_dri, _, b_dri = srv.dispatchRequest(
                "GET", "/api/dri?age=35&sex=F&window=3"
            )
            self.assertEqual(st_dri, 200)
            doc_dri = json.loads(b"".join(b_dri))
            self.assertEqual(doc_dri["profile"], {"age": 35, "sex": "F", "age_band": "31-50"})
            self.assertEqual(doc_dri["window"], 3)

            st_bad, _, _ = srv.dispatchRequest("GET", "/api/dri?sex=invalid")
            self.assertEqual(st_bad, 400)

            st_cat, _, b_cat = srv.dispatchRequest("GET", "/api/catalog?q=salmon")
            self.assertEqual(st_cat, 200)
            cat_doc = json.loads(b"".join(b_cat))
            slugs = {it["slug"] for it in cat_doc["items"]}
            self.assertIn("salmon_atlantic", slugs)

    def test_dispatchRequest_days(self) -> None:
        """Serve /api/days index and /api/days/<ymd> detail with 404 guard."""
        with tempfile.TemporaryDirectory() as tmp:
            srv = self._buildServer(tmp)
            st, _, chunks = srv.dispatchRequest("GET", "/api/days")
            self.assertEqual(st, 200)
            days_doc = json.loads(b"".join(chunks))
            self.assertEqual(days_doc["count"], 9)

            st_one, _, b_one = srv.dispatchRequest("GET", "/api/days/2026-10-05")
            self.assertEqual(st_one, 200)
            one_doc = json.loads(b"".join(b_one))
            self.assertEqual(one_doc["day"]["date_ymd"], "2026-10-05")
            self.assertEqual(one_doc["dri"]["date_ymd"], "2026-10-05")

            st_miss, _, _ = srv.dispatchRequest("GET", "/api/days/1999-01-01")
            self.assertEqual(st_miss, 404)

    def test_dispatchRequest_chart(self) -> None:
        """Serve inline SVG corridor chart with image/svg+xml and 404 guard."""
        with tempfile.TemporaryDirectory() as tmp:
            srv = self._buildServer(tmp)
            st, hdrs, chunks = srv.dispatchRequest("GET", "/api/charts/kcal.svg")
            self.assertEqual(st, 200)
            self.assertTrue("image/svg+xml" in hdrs["Content-Type"], hdrs)
            svg = b"".join(chunks).decode("utf-8")
            self.assertTrue('data-nutrient="kcal"' in svg, f"Missing attr in {len(svg)}B")
            self.assertTrue('data-role="dri-corridor"' in svg, f"Missing band in {len(svg)}B")

            st_head, _, b_head = srv.dispatchRequest("HEAD", "/api/charts/kcal.svg")
            self.assertEqual(st_head, 200)
            self.assertEqual(b"".join(b_head), b"")

            st_bad, _, _ = srv.dispatchRequest("GET", "/api/charts/unknown.svg")
            self.assertEqual(st_bad, 404)

    def test_stageBundle(self) -> None:
        """Stage dashboard artifacts and serve /healthz, /statusz, /artifactz, and /."""
        with tempfile.TemporaryDirectory() as tmp:
            srv = self._buildServer(tmp)
            staged = srv.stageBundle()
            self.assertEqual(staged["artifact_count"], 2)

            st_h, _, b_h = srv.dispatchRequest("GET", "/healthz")
            self.assertEqual(st_h, 200)
            self.assertEqual(json.loads(b"".join(b_h))["project"], "food")

            st_a, _, b_a = srv.dispatchRequest("GET", "/artifactz")
            self.assertEqual(st_a, 200)
            arts = json.loads(b"".join(b_a))["artifacts"]
            self.assertEqual({a["id"] for a in arts}, {"dri_dashboard", "dri_report"})

            st_idx, _, b_idx = srv.dispatchRequest("GET", "/")
            self.assertEqual(st_idx, 200)
            html_txt = b"".join(b_idx).decode("utf-8")
            self.assertTrue("MetaFood UI" in html_txt, html_txt[:120])

    def test_createHttpServer(self) -> None:
        """Build ThreadingHTTPServer on default port 7712 without socket bind."""
        with tempfile.TemporaryDirectory() as tmp:
            srv = self._buildServer(tmp)
            httpd = srv.createHttpServer(bind_and_activate=False)
            self.assertEqual(httpd.server_address, ("127.0.0.1", 7712))
            self.assertTrue(hasattr(httpd.RequestHandlerClass, "_handle"))

    def test_flow_export(self) -> None:
        """Verify PEP 549 package export unwraps MetafoodServer cleanly."""
        importlib.import_module("mxy.food.MetafoodServer")
        self.assertTrue(isinstance(food.MetafoodServer, type))


if __name__ == "__main__":
    unittest.main()
