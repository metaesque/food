"""Zero-CWD workspace, catalog, fixture, log, and chart path resolver."""

import os
from pathlib import Path
from typing import Mapping, Optional

from mxy.core import workspace  # BaseWorkspacePaths

_BasePaths = getattr(
    workspace.BaseWorkspacePaths,
    "BaseWorkspacePaths",
    workspace.BaseWorkspacePaths,
)


class Paths(_BasePaths):
    """Resolves tracked catalogs/fixtures and gitignored runtime directories."""

    DEFAULT_PORT: int = 7712
    ENV_LOG_DIR: str = "WMC_METAFOOD_LOG_DIR"
    ENV_EXPORT_DIR: str = "WMC_METAFOOD_EXPORT_DIR"
    ENV_CATALOG_OVERRIDE: str = "WMC_METAFOOD_CATALOG_OVERRIDE"

    def __init__(
        self,
        projects_root: Optional[str | Path] = None,
        explicit_data_dir: Optional[str | Path] = None,
        environ: Optional[Mapping[str, str]] = None,
    ) -> None:
        """Anchor metafood project paths strictly without Path.cwd()."""
        super().__init__(
            anchor_file=__file__,
            projects_root=projects_root,
            project_name="food",
        )
        self._explicit_data_dir: Optional[Path] = (
            Path(explicit_data_dir).expanduser().resolve()
            if explicit_data_dir is not None
            else None
        )
        self._environ: Mapping[str, str] = (
            environ if environ is not None else os.environ
        )

    def dataDir(self) -> Path:
        """Return active food/data root directory."""
        if self._explicit_data_dir is not None:
            return self._explicit_data_dir
        return self.project_root / "data"

    def catalogDir(self) -> Path:
        """Return tracked food/data/catalog directory."""
        return self.dataDir() / "catalog"

    def catalogPath(self) -> Path:
        """Return tracked USDA and branded seed catalog JSON path."""
        return self.catalogDir() / "usda_branded_catalog.json"

    def driBoundsPath(self) -> Path:
        """Return tracked National Academies age/sex DRI bounds JSON path."""
        return self.catalogDir() / "dri_bounds.json"

    def overridePath(self) -> Path:
        """Return optional gitignored local catalog override JSON path."""
        raw = str(self._environ.get(self.ENV_CATALOG_OVERRIDE) or "").strip()
        if raw:
            return Path(raw).expanduser().resolve()
        return self.catalogDir() / "local_override.json"

    def fixturesDir(self) -> Path:
        """Return tracked food/data/fixtures directory."""
        return self.dataDir() / "fixtures"

    def sampleLogPath(self) -> Path:
        """Return tracked multi-month sample_2026.log fixture path."""
        return self.fixturesDir() / "sample_2026.log"

    def logsDir(self) -> Path:
        """Return gitignored personal food logs directory."""
        raw = str(self._environ.get(self.ENV_LOG_DIR) or "").strip()
        if raw:
            return Path(raw).expanduser().resolve()
        return self.dataDir() / "logs"

    def exportsDir(self) -> Path:
        """Return gitignored QS-bridge JSONL exports directory."""
        raw = str(self._environ.get(self.ENV_EXPORT_DIR) or "").strip()
        if raw:
            return Path(raw).expanduser().resolve()
        return self.dataDir() / "exports"

    def chartsDir(self) -> Path:
        """Return gitignored SVG and HTML band-chart output directory."""
        return self.dataDir() / "charts"

    def webDir(self) -> Path:
        """Return static zero-CDN web dashboard directory."""
        return self.project_root / "web"

    def portalBundleDir(self) -> Path:
        """Return gitignored staged BorgWebServer bundle directory."""
        return self.dataDir() / "portal_bundle"
