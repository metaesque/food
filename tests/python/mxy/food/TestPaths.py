#!/usr/bin/env python3
"""Unit tests for mxy.food.Paths zero-CWD resolution."""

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

from mxy import food  # noqa: E402  # Paths


class TestPaths(unittest.TestCase):
    """Verify metafood Paths defaults, env overrides, and package exports."""

    @staticmethod
    def _makeRoot(tmp: str) -> Path:
        """Create isolated formal metafood sibling tree in resolved temp dir."""
        root = (Path(tmp).resolve() / "projects").resolve()
        for sub in ("bin", "data", "docs", "lib", "tests", "web"):
            (root / "food" / sub).mkdir(parents=True, exist_ok=True)
        return root

    def test_dataDir(self) -> None:
        """Resolve default and explicit dataDir without touching Path.cwd()."""
        with tempfile.TemporaryDirectory() as tmp:
            root = self._makeRoot(tmp)
            p_def = food.Paths(projects_root=root, environ={})
            self.assertEqual(p_def.DEFAULT_PORT, 7712)
            self.assertEqual(p_def.dataDir(), root / "food" / "data")
            alt = (Path(tmp).resolve() / "custom_data").resolve()
            p_alt = food.Paths(
                projects_root=root, explicit_data_dir=alt, environ={}
            )
            self.assertEqual(p_alt.dataDir(), alt)

    def test_catalogPath(self) -> None:
        """Resolve tracked USDA catalog, DRI bounds, and fixtures paths."""
        with tempfile.TemporaryDirectory() as tmp:
            root = self._makeRoot(tmp)
            paths = food.Paths(projects_root=root, environ={})
            cat_dir = root / "food" / "data" / "catalog"
            self.assertEqual(paths.catalogDir(), cat_dir)
            self.assertEqual(
                paths.catalogPath(), cat_dir / "usda_branded_catalog.json"
            )
            self.assertEqual(paths.driBoundsPath(), cat_dir / "dri_bounds.json")
            self.assertEqual(
                paths.sampleLogPath(),
                root / "food" / "data" / "fixtures" / "sample_2026.log",
            )

    def test_overridePath(self) -> None:
        """Honor WMC_METAFOOD_CATALOG_OVERRIDE env var with local fallback."""
        with tempfile.TemporaryDirectory() as tmp:
            root = self._makeRoot(tmp)
            p_def = food.Paths(projects_root=root, environ={})
            self.assertEqual(
                p_def.overridePath(),
                root / "food" / "data" / "catalog" / "local_override.json",
            )
            custom = (Path(tmp).resolve() / "my_override.json").resolve()
            p_env = food.Paths(
                projects_root=root,
                environ={food.Paths.ENV_CATALOG_OVERRIDE: str(custom)},
            )
            self.assertEqual(p_env.overridePath(), custom)

    def test_logsDir(self) -> None:
        """Honor WMC_METAFOOD_LOG_DIR and WMC_METAFOOD_EXPORT_DIR overrides."""
        with tempfile.TemporaryDirectory() as tmp:
            root = self._makeRoot(tmp)
            custom_logs = (Path(tmp).resolve() / "logs_ext").resolve()
            custom_exp = (Path(tmp).resolve() / "exp_ext").resolve()
            p_def = food.Paths(projects_root=root, environ={})
            self.assertEqual(p_def.logsDir(), root / "food" / "data" / "logs")
            self.assertEqual(
                p_def.exportsDir(), root / "food" / "data" / "exports"
            )
            p_env = food.Paths(
                projects_root=root,
                environ={
                    food.Paths.ENV_LOG_DIR: str(custom_logs),
                    food.Paths.ENV_EXPORT_DIR: str(custom_exp),
                },
            )
            self.assertEqual(p_env.logsDir(), custom_logs)
            self.assertEqual(p_env.exportsDir(), custom_exp)

    def test_chartsDir(self) -> None:
        """Resolve chartsDir, webDir, and portalBundleDir without mkdir."""
        with tempfile.TemporaryDirectory() as tmp:
            root = self._makeRoot(tmp)
            paths = food.Paths(projects_root=root, environ={})
            self.assertEqual(
                paths.chartsDir(), root / "food" / "data" / "charts"
            )
            self.assertEqual(paths.webDir(), root / "food" / "web")
            self.assertEqual(
                paths.portalBundleDir(),
                root / "food" / "data" / "portal_bundle",
            )
            self.assertFalse(paths.chartsDir().exists())

    def test_flow_export(self) -> None:
        """Verify PEP 549 package export unwraps Paths cleanly after import."""
        importlib.import_module("mxy.food.Paths")
        self.assertTrue(isinstance(food.Paths, type))


if __name__ == "__main__":
    unittest.main()
