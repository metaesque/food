"""Port-7712 BorgWebServer portal and JSON/SVG API for mxy.food."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import time
from typing import (
    Any,
    Callable,
    Dict,
    Iterator,
    List,
    Mapping,
    Optional,
    Tuple,
)
import urllib.parse

from mxy.core import web  # BlobStoreAdapter, BorgWebServer, RolePolicyEngine
from .BandChartRenderer import BandChartRenderer
from .DriEvaluator import DriEvaluator
from .FoodAliasCatalog import FoodAliasCatalog
from .NutrientCalculator import NutrientCalculator
from .Paths import Paths


class MetafoodServer:
    """Composes BorgWebServer on port 7712 with nutrition JSON and SVG APIs."""

    DEFAULT_PORT: int = Paths.DEFAULT_PORT
    VERSION: str = "1.0.0"

    def __init__(
        self,
        paths: Optional[Paths] = None,
        log_path: Optional[str | Path] = None,
        catalog: Optional[FoodAliasCatalog] = None,
        dri_eval: Optional[DriEvaluator] = None,
        *,
        age: int = DriEvaluator.DEFAULT_AGE,
        sex: str = DriEvaluator.DEFAULT_SEX,
        window: int = DriEvaluator.DEFAULT_WINDOW,
        auth: Optional[Any] = None,
        policy: Optional[Any] = None,
        blob_store: Optional[Any] = None,
        cli_runner: Optional[
            Callable[[List[str], float], Tuple[int, str, str]]
        ] = None,
        clock_fn: Callable[[], float] = time.time,
        cors_origin: str = "*",
    ) -> None:
        """Bind metafood engines, RBAC policy, BlobStoreAdapter, and Borg."""
        self.paths = paths if paths is not None else Paths()
        self.explicit_log: Optional[Path] = (
            Path(log_path).expanduser().resolve()
            if log_path is not None
            else None
        )
        self.catalog = (
            catalog if catalog is not None else FoodAliasCatalog(paths=self.paths)
        )
        self.calculator = NutrientCalculator(catalog=self.catalog)
        self.dri = (
            dri_eval if dri_eval is not None else DriEvaluator(paths=self.paths)
        )
        self.default_age: int = int(age)
        self.default_sex: str = DriEvaluator.normSex(sex)
        self.default_window: int = max(1, int(window))
        self.cors_origin: str = str(cors_origin or "*")
        self.blob_store = (
            blob_store
            if blob_store is not None
            else web.BlobStoreAdapter(self.paths.portalBundleDir())
        )
        eff_policy = policy if policy is not None else self._defaultPolicy()
        self.borg = web.BorgWebServer(
            project_name="food",
            projects_root=self.paths.projects_root,
            web_root=self.paths.webDir(),
            blob_store=self.blob_store,
            auth=auth,
            policy=eff_policy,
            version=self.VERSION,
            actions=self._defaultActions(),
            freshness_paths=self._freshnessTargets(),
            cli_runner=cli_runner,
            clock_fn=clock_fn,
            cors_origin=self.cors_origin,
        )

    @staticmethod
    def _defaultPolicy() -> Any:
        """Construct default public-read and root-write RolePolicyEngine."""
        return web.RolePolicyEngine(
            roles={
                "public": {"read_scopes": ("public:*",), "write_scopes": ()},
                "root": {
                    "read_scopes": ("*",),
                    "write_scopes": ("*",),
                    "inherits": ("public",),
                },
            }
        )

    @staticmethod
    def _defaultActions() -> List[Dict[str, Any]]:
        """Return declarative BorgWebServer /actionz descriptors for metafood."""
        return [
            {
                "id": "export_qs",
                "title": "Export QS Food JSONL",
                "description": "Export evaluated 2026.log meals for QS food stream.",
                "kind": "cli",
                "bin_script": "food.py",
                "write_scope": "metafood:write",
                "write_roles": ["root"],
                "params": [
                    {
                        "name": "scope",
                        "type": "str",
                        "default": "default",
                        "description": "Target QS scope slug.",
                    }
                ],
            },
            {
                "id": "render_charts",
                "title": "Render DRI Band Charts",
                "description": "Write standalone zero-CDN SVG and HTML DRI charts.",
                "kind": "cli",
                "bin_script": "food.py",
                "write_scope": "metafood:write",
                "write_roles": ["root"],
                "params": [
                    {"name": "age", "type": "int", "default": 57},
                    {"name": "sex", "type": "str", "default": "M", "choices": ["M", "F"]},
                ],
            },
        ]

    def _freshnessTargets(self) -> List[Path]:
        """Return candidate paths tracked for /statusz data_freshness."""
        targets: List[Path] = []
        active_log = self.resolveLogPath()
        if active_log is not None and active_log.is_file():
            targets.append(active_log)
        if self.paths.catalogPath().is_file():
            targets.append(self.paths.catalogPath())
        if self.paths.driBoundsPath().is_file():
            targets.append(self.paths.driBoundsPath())
        return targets

    def resolveLogPath(self) -> Optional[Path]:
        """Resolve explicit log, newest personal *.log, or tracked fixture."""
        if self.explicit_log is not None:
            return self.explicit_log if self.explicit_log.is_file() else None
        logs_dir = self.paths.logsDir()
        if logs_dir.is_dir():
            cands = sorted(
                (p for p in logs_dir.glob("*.log") if p.is_file()),
                reverse=True,
            )
            if cands:
                return cands[0].resolve()
        sample = self.paths.sampleLogPath()
        return sample.resolve() if sample.is_file() else None

    def loadState(
        self,
        *,
        age: Optional[int] = None,
        sex: Optional[str] = None,
        window: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Evaluate active 2026.log file and compute DRI series report."""
        eff_age = self.default_age if age is None else int(age)
        eff_sex = DriEvaluator.normSex(
            self.default_sex if sex is None else str(sex)
        )
        eff_win = max(1, self.default_window if window is None else int(window))
        log_fp = self.resolveLogPath()
        if log_fp is None:
            eval_doc: Dict[str, Any] = {
                "source": "",
                "day_count": 0,
                "days": [],
                "unresolved": [],
                "warnings": [],
            }
        else:
            eval_doc = self.calculator.evalFile(log_fp)
        dri_rep = self.dri.evalSeries(
            eval_doc, age=eff_age, sex=eff_sex, window=eff_win
        )
        return {
            "log_path": str(log_fp) if log_fp is not None else "",
            "eval_doc": eval_doc,
            "dri_report": dri_rep,
        }

    def stageBundle(
        self,
        *,
        age: Optional[int] = None,
        sex: Optional[str] = None,
        window: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Stage zero-CDN DRI dashboard and JSON artifacts into BlobStore."""
        state = self.loadState(age=age, sex=sex, window=window)
        dri_rep = state["dri_report"]
        dash_html = BandChartRenderer.renderDashboard(dri_rep)
        self.blob_store.putBytes(
            "public/dri_dashboard.html", dash_html.encode("utf-8")
        )
        self.blob_store.putJson("public/dri_report.json", dri_rep)
        catalog_doc = {
            "artifacts": [
                {
                    "id": "dri_dashboard",
                    "path": "public/dri_dashboard.html",
                    "content_type": "text/html; charset=utf-8",
                    "roles": ["public"],
                },
                {
                    "id": "dri_report",
                    "path": "public/dri_report.json",
                    "content_type": "application/json; charset=utf-8",
                    "roles": ["public"],
                },
            ]
        }
        self.blob_store.putJson("catalog/artifacts.json", catalog_doc)
        return {
            "bundle_dir": str(self.paths.portalBundleDir()),
            "artifact_count": len(catalog_doc["artifacts"]),
            "day_count": dri_rep["day_count"],
        }

    def _jsonReply(
        self, status: int, payload: Any, *, head_only: bool = False
    ) -> Tuple[int, Dict[str, str], Iterator[bytes]]:
        """Serialize UTF-8 JSON response matching BorgWebServer contract."""
        raw = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
        hdrs = {
            "Content-Type": "application/json; charset=utf-8",
            "Content-Length": str(len(raw)),
            "Access-Control-Allow-Origin": self.cors_origin,
        }
        return status, hdrs, iter((b"",)) if head_only else iter((raw,))

    def _parseProfileQuery(
        self, qmap: Mapping[str, List[str]]
    ) -> Tuple[int, str, int]:
        """Extract validated (age, sex, window) query parameters."""
        raw_age = (qmap.get("age") or [str(self.default_age)])[0]
        raw_sex = (qmap.get("sex") or [self.default_sex])[0]
        raw_win = (qmap.get("window") or [str(self.default_window)])[0]
        return (
            int(raw_age),
            DriEvaluator.normSex(raw_sex),
            max(1, int(raw_win)),
        )

    def _dispatchApi(
        self, path: str, qmap: Mapping[str, List[str]], head_only: bool
    ) -> Tuple[int, Dict[str, str], Iterator[bytes]]:
        """Route read-only /api/* nutrition, catalog, and SVG chart endpoints."""
        try:
            age, sex, win = self._parseProfileQuery(qmap)
        except ValueError as exc:
            return self._jsonReply(400, {"error": str(exc)}, head_only=head_only)

        if path == "/api/catalog":
            q = (qmap.get("q") or [""])[0]
            lim = int((qmap.get("limit") or ["50"])[0])
            return self._jsonReply(
                200,
                {
                    "summary": self.catalog.summary(),
                    "items": self.catalog.search(query=q, limit=lim),
                },
                head_only=head_only,
            )

        state = self.loadState(age=age, sex=sex, window=win)
        ev_doc = state["eval_doc"]
        dri_rep = state["dri_report"]

        if path == "/api/summary":
            latest = ev_doc["days"][-1] if ev_doc["days"] else None
            return self._jsonReply(
                200,
                {
                    "port": self.DEFAULT_PORT,
                    "log_path": state["log_path"],
                    "profile": dri_rep["profile"],
                    "day_count": dri_rep["day_count"],
                    "dates": dri_rep["dates"],
                    "overall_compliance_pct": dri_rep["overall_compliance_pct"],
                    "unresolved": ev_doc["unresolved"],
                    "catalog": self.catalog.summary(),
                    "latest_day": latest,
                    "default_nutrients": list(BandChartRenderer.DEFAULT_NUTRIENTS),
                },
                head_only=head_only,
            )

        if path == "/api/days":
            dri_by_day = {d["date_ymd"]: d for d in dri_rep["days"]}
            rows = [
                {
                    "date_ymd": d["date_ymd"],
                    "location": d["location"],
                    "meal_count": d["meal_count"],
                    "total_grams": d["total_grams"],
                    "totals": d["totals"],
                    "compliance_pct": dri_by_day.get(d["date_ymd"], {}).get(
                        "compliance_pct", 0.0
                    ),
                }
                for d in ev_doc["days"]
            ]
            return self._jsonReply(
                200, {"count": len(rows), "days": rows}, head_only=head_only
            )

        if path.startswith("/api/days/"):
            ymd = urllib.parse.unquote(path[len("/api/days/") :]).strip("/")
            day_hit = next(
                (d for d in ev_doc["days"] if d["date_ymd"] == ymd), None
            )
            if day_hit is None:
                return self._jsonReply(
                    404, {"error": f"Day {ymd!r} not found."}, head_only=head_only
                )
            dri_hit = next(
                (d for d in dri_rep["days"] if d["date_ymd"] == ymd), None
            )
            return self._jsonReply(
                200, {"day": day_hit, "dri": dri_hit}, head_only=head_only
            )

        if path == "/api/dri":
            return self._jsonReply(200, dri_rep, head_only=head_only)

        if path.startswith("/api/charts/") and path.endswith(".svg"):
            nut = urllib.parse.unquote(path[len("/api/charts/") : -4]).strip("/")
            ser = dri_rep["series"].get(nut)
            if ser is None:
                return self._jsonReply(
                    404,
                    {"error": f"Unknown nutrient chart {nut!r}."},
                    head_only=head_only,
                )
            svg_bytes = (BandChartRenderer.renderSvg(nut, ser) + "\n").encode(
                "utf-8"
            )
            hdrs = {
                "Content-Type": "image/svg+xml; charset=utf-8",
                "Content-Length": str(len(svg_bytes)),
                "Access-Control-Allow-Origin": self.cors_origin,
            }
            return (
                200,
                hdrs,
                iter((b"",)) if head_only else iter((svg_bytes,)),
            )

        return self._jsonReply(
            404, {"error": f"Unknown API endpoint {path!r}."}, head_only=head_only
        )

    def dispatchRequest(
        self,
        method: str,
        raw_target: str,
        headers: Optional[Mapping[str, str]] = None,
        body: bytes = b"",
    ) -> Tuple[int, Dict[str, str], Iterator[bytes]]:
        """Route /api/* nutrition endpoints and delegate Borg + web assets."""
        verb = str(method or "GET").upper()
        parsed = urllib.parse.urlsplit(str(raw_target or "/"))
        path = parsed.path or "/"
        if path.startswith("/api/") and verb in ("GET", "HEAD"):
            qmap = urllib.parse.parse_qs(parsed.query, keep_blank_values=False)
            return self._dispatchApi(path, qmap, head_only=(verb == "HEAD"))
        return self.borg.dispatchRequest(
            verb, raw_target, headers=headers, body=body
        )

    def createHttpServer(
        self,
        host: str = "127.0.0.1",
        port: Optional[int] = None,
        bind_and_activate: bool = True,
    ) -> ThreadingHTTPServer:
        """Create a ThreadingHTTPServer bound to MetafoodServer on port 7712."""
        srv = self
        eff_port = self.DEFAULT_PORT if port is None else int(port)

        class _MetafoodHandler(BaseHTTPRequestHandler):
            """HTTP adapter delegating all verbs into MetafoodServer."""

            def _handle(self) -> None:
                """Forward current HTTP request and stream response bytes."""
                length = int(self.headers.get("Content-Length") or 0)
                raw_body = self.rfile.read(length) if length > 0 else b""
                st, hdrs, chunks = srv.dispatchRequest(
                    self.command,
                    self.path,
                    dict(self.headers.items()),
                    raw_body,
                )
                self.send_response(st)
                for k, v in hdrs.items():
                    self.send_header(k, v)
                self.end_headers()
                for chunk in chunks:
                    if chunk:
                        self.wfile.write(chunk)

            def do_GET(self) -> None:
                """Handle HTTP GET requests."""
                self._handle()

            def do_HEAD(self) -> None:
                """Handle HTTP HEAD requests."""
                self._handle()

            def do_POST(self) -> None:
                """Handle HTTP POST requests."""
                self._handle()

            def do_OPTIONS(self) -> None:
                """Handle CORS HTTP OPTIONS requests."""
                self._handle()

            def log_message(self, _format: str, *_args: Any) -> None:
                """Suppress default stderr HTTP request logs."""
                return

        return ThreadingHTTPServer(
            (host, eff_port),
            _MetafoodHandler,
            bind_and_activate=bind_and_activate,
        )
