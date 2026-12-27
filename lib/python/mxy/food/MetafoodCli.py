"""Zero-CWD command-line interface for MetaFood parsing, DRI, charts, and web."""

import argparse
import json
import os
from pathlib import Path
import sys
from typing import Any, Dict, List, Mapping, Optional, Sequence

from mxy.core import log  # TextTable
from .BandChartRenderer import BandChartRenderer
from .DriEvaluator import DriEvaluator
from .FoodAliasCatalog import FoodAliasCatalog
from .LogParser import LogParser
from .MetafoodServer import MetafoodServer
from .NutrientCalculator import NutrientCalculator
from .Paths import Paths


class MetafoodCli:
    """Implements parse, report, charts, export-qs, catalog, stage-web, serve."""

    @staticmethod
    def _emit(payload: Any, text: str, as_json: bool) -> None:
        """Print formatted JSON or rendered <=80-column plain text."""
        if as_json:
            print(json.dumps(payload, indent=2, ensure_ascii=False))
        else:
            print(text)

    @staticmethod
    def _addCommonLogArgs(parser: argparse.ArgumentParser) -> None:
        """Attach shared --log and --json flags to a subcommand parser."""
        parser.add_argument("--log", default=None, metavar="PATH")
        parser.add_argument("--json", action="store_true", dest="as_json")

    @staticmethod
    def _addProfileArgs(parser: argparse.ArgumentParser) -> None:
        """Attach shared age, sex, and rolling-window flags."""
        parser.add_argument("--age", type=int, default=DriEvaluator.DEFAULT_AGE)
        parser.add_argument("--sex", default=DriEvaluator.DEFAULT_SEX)
        parser.add_argument(
            "--window", type=int, default=DriEvaluator.DEFAULT_WINDOW
        )

    @classmethod
    def buildParser(cls) -> argparse.ArgumentParser:
        """Build the root metafood CLI argument parser and subcommands."""
        parser = argparse.ArgumentParser(
            prog="metafood",
            description="MetaFood 2026.log parser, USDA/DRI engine, and port-7712 server.",
        )
        sub = parser.add_subparsers(dest="command", required=True)

        p_parse = sub.add_parser("parse", help="Parse and validate a 2026.log file.")
        cls._addCommonLogArgs(p_parse)

        p_rep = sub.add_parser("report", help="Print DRI corridor summary table.")
        cls._addCommonLogArgs(p_rep)
        cls._addProfileArgs(p_rep)

        p_ch = sub.add_parser("charts", help="Render zero-CDN SVG and HTML charts.")
        cls._addCommonLogArgs(p_ch)
        cls._addProfileArgs(p_ch)
        p_ch.add_argument("--out-dir", default=None, metavar="DIR")
        p_ch.add_argument("--nutrients", default="", metavar="CSV")

        p_exp = sub.add_parser(
            "export-qs", help="Export evaluated meals and days as QS JSONL."
        )
        cls._addCommonLogArgs(p_exp)
        p_exp.add_argument("--out", default=None, metavar="PATH")
        p_exp.add_argument("--scope", default="default", metavar="SCOPE")

        p_cat = sub.add_parser("catalog", help="Search USDA, branded, and recipes.")
        p_cat.add_argument("query", nargs="?", default="")
        p_cat.add_argument("-n", "--limit", type=int, default=25)
        p_cat.add_argument("--json", action="store_true", dest="as_json")

        p_st = sub.add_parser(
            "stage-web", help="Stage BorgWebServer public dashboard artifacts."
        )
        cls._addCommonLogArgs(p_st)
        cls._addProfileArgs(p_st)

        p_srv = sub.add_parser("serve", help="Run local MetaFood BorgWebServer.")
        cls._addCommonLogArgs(p_srv)
        cls._addProfileArgs(p_srv)
        p_srv.add_argument("--host", default="127.0.0.1")
        p_srv.add_argument("--port", type=int, default=None)
        p_srv.add_argument("--local-root", action="store_true")
        p_srv.add_argument("--dry-run", action="store_true")
        return parser

    @staticmethod
    def _resolveLog(paths: Paths, raw_log: Optional[str]) -> Path:
        """Resolve explicit --log path or delegate to MetafoodServer lookup."""
        if raw_log:
            return Path(raw_log).expanduser().resolve()
        srv = MetafoodServer(paths=paths)
        found = srv.resolveLogPath()
        if found is None:
            raise FileNotFoundError("No 2026.log or sample_2026.log file found.")
        return found

    @staticmethod
    def _relPath(paths: Paths, target: str | Path) -> str:
        """Format target relative to projects_root for Output receipts."""
        fp = Path(target).expanduser().resolve()
        try:
            return fp.relative_to(paths.projects_root).as_posix()
        except ValueError:
            return str(fp)

    @classmethod
    def _renderKv(
        cls,
        title: str,
        rows: Sequence[Mapping[str, Any]],
        receipts: Sequence[str] = (),
    ) -> str:
        """Render <=80-column METRIC/VALUE TextTable with Output receipts."""
        tbl = log.TextTable(
            [
                {"key": "metric", "label": "METRIC", "width": 16, "align": "left"},
                {"key": "value", "label": "VALUE", "width": 60, "align": "left"},
            ],
            title=title,
            max_width=80,
        )
        lines = [tbl.render(list(rows))]
        for rel in receipts:
            lines.append(f"  Output: {rel}")
        return "\n".join(lines)

    @classmethod
    def runParse(cls, paths: Paths, args: argparse.Namespace) -> int:
        """Parse a 2026.log file and emit summary metrics or JSON."""
        log_fp = cls._resolveLog(paths, getattr(args, "log", None))
        doc = LogParser.parseFile(log_fp)
        meals = sum(len(d["meals"]) for d in doc["days"])
        entries = sum(
            len(m["entries"]) for d in doc["days"] for m in d["meals"]
        )
        payload = {
            "source": str(log_fp),
            "day_count": len(doc["days"]),
            "meal_count": meals,
            "entry_count": entries,
            "warning_count": len(doc["warnings"]),
            "warnings": doc["warnings"],
            "days": doc["days"],
        }
        txt = cls._renderKv(
            "[METAFOOD PARSE]",
            [
                {"metric": "Source", "value": cls._relPath(paths, log_fp)},
                {"metric": "Days", "value": str(len(doc["days"]))},
                {"metric": "Meals / Entries", "value": f"{meals} / {entries}"},
                {"metric": "Warnings", "value": str(len(doc["warnings"]))},
            ],
        )
        cls._emit(payload, txt, bool(getattr(args, "as_json", False)))
        return 0

    @classmethod
    def runReport(cls, paths: Paths, args: argparse.Namespace) -> int:
        """Evaluate log nutrients against age/sex DRI bounds and print table."""
        log_fp = cls._resolveLog(paths, getattr(args, "log", None))
        cat = FoodAliasCatalog(paths=paths)
        ev = NutrientCalculator(catalog=cat).evalFile(log_fp)
        rep = DriEvaluator(paths=paths).evalSeries(
            ev,
            age=int(args.age),
            sex=str(args.sex),
            window=int(args.window),
        )
        prof = rep["profile"]
        tbl = log.TextTable(
            [
                {"key": "nutrient", "label": "NUTRIENT", "width": 14, "align": "left"},
                {"key": "mean", "label": "MEAN", "width": 9, "align": "right"},
                {"key": "corridor", "label": "DRI BAND", "width": 17, "align": "left"},
                {"key": "ok", "label": "OK%", "width": 6, "align": "right"},
                {"key": "oob", "label": "LO/HI", "width": 8, "align": "right"},
            ],
            title=(
                f"[METAFOOD DRI] {prof['age']}{prof['sex']} "
                f"({prof['age_band']}) {rep['day_count']}d "
                f"DRI={rep['overall_compliance_pct']:.1f}%"
            ),
            max_width=80,
        )
        rows = []
        for nut, ser in rep["series"].items():
            lo = "-" if ser["min"] is None else f"{ser['min']:g}"
            hi = "inf" if ser["max"] is None else f"{ser['max']:g}"
            rows.append(
                {
                    "nutrient": nut,
                    "mean": f"{ser['mean']:.1f}",
                    "corridor": f"{lo}..{hi} {ser['unit']}".strip(),
                    "ok": f"{ser['compliance_pct']:.0f}%",
                    "oob": f"{ser['below_days']}/{ser['above_days']}",
                }
            )
        cls._emit(rep, tbl.render(rows), bool(getattr(args, "as_json", False)))
        return 0

    @classmethod
    def runCharts(cls, paths: Paths, args: argparse.Namespace) -> int:
        """Render zero-CDN SVG and HTML DRI corridor charts to disk."""
        log_fp = cls._resolveLog(paths, getattr(args, "log", None))
        cat = FoodAliasCatalog(paths=paths)
        ev = NutrientCalculator(catalog=cat).evalFile(log_fp)
        rep = DriEvaluator(paths=paths).evalSeries(
            ev,
            age=int(args.age),
            sex=str(args.sex),
            window=int(args.window),
        )
        out_dir = (
            Path(args.out_dir).expanduser().resolve()
            if getattr(args, "out_dir", None)
            else paths.chartsDir()
        )
        raw_nuts = str(getattr(args, "nutrients", "") or "").strip()
        nuts = [n.strip() for n in raw_nuts.split(",") if n.strip()] or None
        res = BandChartRenderer.writeCharts(rep, out_dir, nutrients=nuts)
        txt = cls._renderKv(
            "[METAFOOD CHARTS]",
            [
                {"metric": "Source", "value": cls._relPath(paths, log_fp)},
                {"metric": "Days", "value": str(rep["day_count"])},
                {"metric": "SVG Charts", "value": str(res["chart_count"])},
            ],
            receipts=[cls._relPath(paths, res["index_path"])],
        )
        cls._emit(res, txt, bool(getattr(args, "as_json", False)))
        return 0

    @classmethod
    def runExport(cls, paths: Paths, args: argparse.Namespace) -> int:
        """Export evaluated meal and day records to QS-compatible JSONL."""
        log_fp = cls._resolveLog(paths, getattr(args, "log", None))
        scope = str(getattr(args, "scope", "default") or "default").strip() or "default"
        out_p = (
            Path(args.out).expanduser().resolve()
            if getattr(args, "out", None)
            else (paths.exportsDir() / f"food_{scope}.jsonl")
        )
        calc = NutrientCalculator(catalog=FoodAliasCatalog(paths=paths))
        ev = calc.evalFile(log_fp)
        res = calc.writeExportJsonl(ev, out_p, scope=scope)
        txt = cls._renderKv(
            "[METAFOOD EXPORT-QS]",
            [
                {"metric": "Source", "value": cls._relPath(paths, log_fp)},
                {"metric": "Scope", "value": res["scope"]},
                {"metric": "Days / Recs", "value": f"{res['day_count']} / {res['record_count']}"},
            ],
            receipts=[cls._relPath(paths, res["path"])],
        )
        cls._emit(res, txt, bool(getattr(args, "as_json", False)))
        return 0

    @classmethod
    def runCatalog(cls, paths: Paths, args: argparse.Namespace) -> int:
        """Search two-tier USDA, branded alias, and recipe catalog entries."""
        cat = FoodAliasCatalog(paths=paths)
        query = str(getattr(args, "query", "") or "")
        limit = max(1, int(getattr(args, "limit", 25)))
        items = cat.search(query=query, limit=limit)
        summary = cat.summary()
        tbl = log.TextTable(
            [
                {"key": "slug", "label": "SLUG", "width": 22, "align": "left"},
                {"key": "tier", "label": "TIER", "width": 8, "align": "left"},
                {"key": "serving", "label": "SERV", "width": 7, "align": "right"},
                {"key": "kcal", "label": "KCAL", "width": 6, "align": "right"},
                {"key": "name", "label": "NAME", "width": 29, "align": "left"},
            ],
            title=(
                f"[METAFOOD CATALOG] usda={summary['usda_count']} "
                f"branded={summary['branded_count']} recipes={summary['recipe_count']}"
            ),
            max_width=80,
        )
        rows = [
            {
                "slug": it["slug"],
                "tier": it["tier"],
                "serving": f"{it['serving_g']:.0f}g",
                "kcal": f"{it['kcal_100g']:.0f}",
                "name": it["name"],
            }
            for it in items
        ]
        cls._emit(
            {"summary": summary, "items": items},
            tbl.render(rows),
            bool(getattr(args, "as_json", False)),
        )
        return 0

    @classmethod
    def runStage(cls, paths: Paths, args: argparse.Namespace) -> int:
        """Stage zero-CDN DRI dashboard artifacts into portal_bundle."""
        srv = MetafoodServer(
            paths=paths,
            log_path=getattr(args, "log", None),
            age=int(args.age),
            sex=str(args.sex),
            window=int(args.window),
        )
        res = srv.stageBundle()
        txt = cls._renderKv(
            "[METAFOOD STAGE-WEB]",
            [
                {"metric": "Days", "value": str(res["day_count"])},
                {"metric": "Artifacts", "value": str(res["artifact_count"])},
            ],
            receipts=[cls._relPath(paths, res["bundle_dir"])],
        )
        cls._emit(res, txt, bool(getattr(args, "as_json", False)))
        return 0

    @classmethod
    def runServe(cls, paths: Paths, args: argparse.Namespace) -> int:
        """Start or dry-run the port-7712 MetafoodServer HTTP portal."""
        env_port = str(os.environ.get("PORT") or "").strip()
        port = (
            int(args.port)
            if args.port is not None
            else (int(env_port) if env_port.isdigit() else MetafoodServer.DEFAULT_PORT)
        )
        host = str(args.host or "127.0.0.1")
        srv = MetafoodServer(
            paths=paths,
            log_path=getattr(args, "log", None),
            age=int(args.age),
            sex=str(args.sex),
            window=int(args.window),
        )
        srv.stageBundle()
        dry = bool(getattr(args, "dry_run", False))
        httpd = srv.createHttpServer(
            host=host, port=port, bind_and_activate=(not dry)
        )
        payload = {
            "ok": True,
            "host": host,
            "port": port,
            "url": f"http://{host}:{port}/",
            "local_root": bool(getattr(args, "local_root", False)),
            "dry_run": dry,
        }
        txt = cls._renderKv(
            "[METAFOOD SERVE]",
            [
                {"metric": "URL", "value": payload["url"]},
                {"metric": "Mode", "value": "dry-run" if dry else "live"},
            ],
        )
        cls._emit(payload, txt, bool(getattr(args, "as_json", False)))
        if dry:
            return 0
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            httpd.server_close()
        return 0

    @classmethod
    def main(
        cls,
        argv: Optional[Sequence[str]] = None,
        paths: Optional[Paths] = None,
    ) -> int:
        """Parse CLI arguments and dispatch to the matching metafood handler."""
        parser = cls.buildParser()
        args = parser.parse_args(list(argv) if argv is not None else None)
        eff_paths = paths if paths is not None else Paths()
        handlers = {
            "parse": cls.runParse,
            "report": cls.runReport,
            "charts": cls.runCharts,
            "export-qs": cls.runExport,
            "catalog": cls.runCatalog,
            "stage-web": cls.runStage,
            "serve": cls.runServe,
        }
        return handlers[args.command](eff_paths, args)
