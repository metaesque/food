"""Zero-CDN inline SVG horizontal DRI corridor and HTML dashboard renderer."""

import html
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from mxy.core import workspace  # AtomicFileWriter


class BandChartRenderer:
    """Renders standalone multi-month DRI min/max corridor SVG and HTML."""

    DEFAULT_NUTRIENTS: Tuple[str, ...] = (
        "kcal",
        "protein_g",
        "carbs_g",
        "fat_g",
        "fiber_g",
        "sodium_mg",
        "potassium_mg",
        "calcium_mg",
        "magnesium_mg",
        "vit_d_mcg",
        "omega3_g",
    )
    STATUS_COLORS: Dict[str, str] = {
        "within": "#22c55e",
        "below": "#38bdf8",
        "above": "#f87171",
        "unbounded": "#94a3b8",
    }

    @staticmethod
    def _el(
        name: str,
        body: Optional[str] = None,
        attrs: Optional[Mapping[str, Any]] = None,
    ) -> str:
        """Build an XML/HTML element string with escaped attribute values."""
        parts = [f"<{name}"]
        if attrs:
            for key, val in attrs.items():
                if val is None:
                    continue
                esc = html.escape(str(val), quote=True)
                parts.append(f' {key}="{esc}"')
        if body is None:
            parts.append(" />")
        else:
            parts.append(f">{body}</{name}>")
        return "".join(parts)

    @staticmethod
    def _yDomain(
        values: Sequence[float],
        rolling: Sequence[float],
        low: Optional[float],
        high: Optional[float],
    ) -> Tuple[float, float]:
        """Compute padded vertical domain covering values and DRI bounds."""
        pts: List[float] = [float(v) for v in values] + [float(v) for v in rolling]
        if low is not None:
            pts.append(float(low))
        if high is not None:
            pts.append(float(high))
        y_max = max(pts) if pts else 100.0
        y_min = min(pts) if pts else 0.0
        if y_min > 0.0:
            y_min = 0.0
        span = max(1.0, y_max - y_min)
        return y_min, y_max + span * 0.14

    @staticmethod
    def _monthTicks(
        dates: Sequence[str], x_left: float, plot_w: float
    ) -> List[Tuple[float, str]]:
        """Compute monthly gridline X coordinates and YYYY-MM labels."""
        n = len(dates)
        if n == 0:
            return []
        ticks: List[Tuple[float, str]] = []
        seen_month = ""
        for idx, ymd in enumerate(dates):
            month = str(ymd)[:7]
            if month != seen_month:
                x = x_left + (plot_w * idx / max(1, n - 1)) if n > 1 else x_left + plot_w / 2.0
                ticks.append((round(x, 1), month))
                seen_month = month
        return ticks

    @classmethod
    def _renderBandElements(
        cls,
        low: Optional[float],
        high: Optional[float],
        y_fn: Any,
        x_left: float,
        plot_w: float,
        y_top: float,
    ) -> List[str]:
        """Build shaded DRI target corridor rect and dashed min/max rules."""
        elems: List[str] = []
        if low is not None or high is not None:
            band_top = y_fn(high) if high is not None else y_top
            band_bot = y_fn(low) if low is not None else y_fn(0.0)
            band_h = max(1.0, band_bot - band_top)
            elems.append(
                cls._el(
                    "rect",
                    None,
                    {
                        "x": f"{x_left:.1f}",
                        "y": f"{band_top:.1f}",
                        "width": f"{plot_w:.1f}",
                        "height": f"{band_h:.1f}",
                        "fill": "#14532d",
                        "fill-opacity": "0.35",
                        "data-role": "dri-corridor",
                    },
                )
            )
        for label, bound, stroke in (
            ("MIN", low, "#22c55e"),
            ("MAX", high, "#f59e0b"),
        ):
            if bound is None:
                continue
            yb = y_fn(bound)
            elems.append(
                cls._el(
                    "line",
                    None,
                    {
                        "x1": f"{x_left:.1f}",
                        "y1": f"{yb:.1f}",
                        "x2": f"{x_left + plot_w:.1f}",
                        "y2": f"{yb:.1f}",
                        "stroke": stroke,
                        "stroke-width": "1.2",
                        "stroke-dasharray": "4,3",
                    },
                )
            )
            elems.append(
                cls._el(
                    "text",
                    html.escape(f"{label} {bound:g}"),
                    {
                        "x": f"{x_left - 6:.1f}",
                        "y": f"{yb + 3:.1f}",
                        "text-anchor": "end",
                        "fill": stroke,
                        "font-size": "10",
                    },
                )
            )
        return elems

    @classmethod
    def _svgHeader(
        cls,
        nutrient: str,
        unit: str,
        comp: float,
        oob: int,
        w: int,
        h: int,
    ) -> List[str]:
        """Build dark background panel, nutrient label, and DRI summary text."""
        title_txt = f"{nutrient} ({unit})" if unit else str(nutrient)
        return [
            cls._el(
                "rect",
                None,
                {"x": 0, "y": 0, "width": w, "height": h, "rx": 8, "fill": "#0f172a"},
            ),
            cls._el(
                "text",
                html.escape(title_txt),
                {"x": 14, "y": 20, "fill": "#f8fafc", "font-size": "13", "font-weight": "700"},
            ),
            cls._el(
                "text",
                html.escape(f"DRI {comp:.0f}% | OOB {oob}d"),
                {
                    "x": w - 14,
                    "y": 20,
                    "text-anchor": "end",
                    "fill": "#cbd5e1",
                    "font-size": "11",
                },
            ),
        ]

    @classmethod
    def _renderMonthGrid(
        cls,
        dates: Sequence[str],
        x_left: float,
        plot_w: float,
        y_top: float,
        plot_h: float,
        h: int,
    ) -> List[str]:
        """Build vertical monthly gridlines and YYYY-MM axis labels."""
        elems: List[str] = []
        for tx, m_label in cls._monthTicks(dates, x_left, plot_w):
            elems.append(
                cls._el(
                    "line",
                    None,
                    {
                        "x1": tx,
                        "y1": f"{y_top:.1f}",
                        "x2": tx,
                        "y2": f"{y_top + plot_h:.1f}",
                        "stroke": "#334155",
                        "stroke-width": "1",
                    },
                )
            )
            elems.append(
                cls._el(
                    "text",
                    html.escape(m_label),
                    {
                        "x": tx,
                        "y": f"{h - 10:.1f}",
                        "text-anchor": "middle",
                        "fill": "#94a3b8",
                        "font-size": "10",
                    },
                )
            )
        return elems

    @classmethod
    def _renderPlotSeries(
        cls,
        dates: Sequence[str],
        values: Sequence[float],
        rolling: Sequence[float],
        statuses: Sequence[str],
        unit: str,
        x_fn: Any,
        y_fn: Any,
    ) -> List[str]:
        """Build daily polyline, rolling average curve, and status markers."""
        elems: List[str] = []
        day_pts = " ".join(f"{x_fn(i):.1f},{y_fn(v):.1f}" for i, v in enumerate(values))
        elems.append(
            cls._el(
                "polyline",
                None,
                {
                    "fill": "none",
                    "stroke": "#60a5fa",
                    "stroke-width": "1.8",
                    "points": day_pts,
                    "data-role": "daily-line",
                },
            )
        )
        if rolling:
            roll_pts = " ".join(
                f"{x_fn(i):.1f},{y_fn(v):.1f}" for i, v in enumerate(rolling)
            )
            elems.append(
                cls._el(
                    "polyline",
                    None,
                    {
                        "fill": "none",
                        "stroke": "#facc15",
                        "stroke-width": "2.2",
                        "points": roll_pts,
                        "data-role": "rolling-line",
                    },
                )
            )
        for i, val in enumerate(values):
            st = statuses[i] if i < len(statuses) else "unbounded"
            fill = cls.STATUS_COLORS.get(st, "#94a3b8")
            tip = f"{dates[i]}: {val:g} {unit} ({st})"
            elems.append(
                cls._el(
                    "circle",
                    cls._el("title", html.escape(tip)),
                    {
                        "cx": f"{x_fn(i):.1f}",
                        "cy": f"{y_fn(val):.1f}",
                        "r": "3.6",
                        "fill": fill,
                        "data-status": st,
                    },
                )
            )
        return elems

    @classmethod
    def renderSvg(
        cls,
        nutrient: str,
        series: Mapping[str, Any],
        *,
        width: int = 720,
        height: int = 210,
    ) -> str:
        """Render one standalone zero-CDN inline SVG DRI corridor chart."""
        w = max(360, int(width))
        h = max(150, int(height))
        x_left, x_right, y_top, y_bot = 68.0, 20.0, 32.0, 34.0
        plot_w = w - x_left - x_right
        plot_h = h - y_top - y_bot
        dates = list(series.get("dates") or ())
        values = [float(v) for v in (series.get("values") or ())]
        rolling = [float(v) for v in (series.get("rolling_avg") or ())]
        statuses = list(series.get("statuses") or ())
        low = series.get("min")
        high = series.get("max")
        unit = str(series.get("unit") or "")
        comp = float(series.get("compliance_pct") or 0.0)
        oob = int(series.get("below_days") or 0) + int(series.get("above_days") or 0)
        svg_attrs = {
            "xmlns": "http://www.w3.org/2000/svg",
            "viewBox": f"0 0 {w} {h}",
            "width": w,
            "height": h,
            "data-nutrient": nutrient,
        }

        elems = cls._svgHeader(nutrient, unit, comp, oob, w, h)
        if not dates or not values:
            elems.append(
                cls._el(
                    "text",
                    "No logged days",
                    {
                        "x": f"{w / 2:.1f}",
                        "y": f"{h / 2:.1f}",
                        "text-anchor": "middle",
                        "fill": "#94a3b8",
                        "font-size": "12",
                    },
                )
            )
            return cls._el("svg", "".join(elems), svg_attrs)

        y_min, y_max = cls._yDomain(values, rolling, low, high)
        y_span = max(1e-6, y_max - y_min)
        y_fn = lambda val: y_top + plot_h * (1.0 - (float(val) - y_min) / y_span)
        x_fn = lambda idx: (
            x_left + plot_w / 2.0
            if len(values) == 1
            else x_left + plot_w * (idx / (len(values) - 1))
        )

        elems.extend(cls._renderBandElements(low, high, y_fn, x_left, plot_w, y_top))
        elems.extend(cls._renderMonthGrid(dates, x_left, plot_w, y_top, plot_h, h))
        elems.extend(
            cls._renderPlotSeries(dates, values, rolling, statuses, unit, x_fn, y_fn)
        )
        return cls._el("svg", "".join(elems), svg_attrs)

    @staticmethod
    def _css() -> str:
        """Return compact zero-CDN stylesheet for the DRI band dashboard."""
        return (
            "body{margin:0;background:#020617;color:#e2e8f0;"
            "font-family:system-ui,-apple-system,sans-serif;line-height:1.45}"
            ".wrap{max-width:1200px;margin:0 auto;padding:20px}"
            ".top{display:flex;flex-wrap:wrap;justify-content:space-between;"
            "align-items:baseline;gap:12px;border-bottom:1px solid #1e293b;"
            "padding-bottom:12px;margin-bottom:18px}"
            ".meta{color:#94a3b8;font-size:.9rem}"
            ".grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(460px,1fr));"
            "gap:16px}"
            ".card{background:#0f172a;border:1px solid #1e293b;border-radius:10px;padding:12px}"
            ".card svg{width:100%;height:auto;display:block}"
            ".badges{display:flex;gap:8px;margin-top:8px;font-size:.8rem}"
            ".b{padding:2px 8px;border-radius:999px;background:#1e293b;color:#cbd5e1}"
            ".b.ok{background:#14532d;color:#bbf7d0}"
            ".b.lo{background:#0c4a6e;color:#bae6fd}"
            ".b.hi{background:#7f1d1d;color:#fecaca}"
        )

    @classmethod
    def renderDashboard(
        cls,
        dri_report: Mapping[str, Any],
        *,
        nutrients: Optional[Sequence[str]] = None,
        title: str = "MetaFood DRI Corridor Dashboard",
    ) -> str:
        """Render a standalone zero-CDN multi-month HTML corridor dashboard."""
        series_map = dri_report.get("series") or {}
        chosen = list(nutrients) if nutrients else [
            n for n in cls.DEFAULT_NUTRIENTS if n in series_map
        ]
        if not chosen:
            chosen = sorted(series_map.keys())
        prof = dri_report.get("profile") or {}
        dates = list(dri_report.get("dates") or ())
        span = f"{dates[0]} .. {dates[-1]}" if dates else "no dates"
        meta_txt = (
            f"Profile {prof.get('age', 57)}{prof.get('sex', 'M')} "
            f"({prof.get('age_band', '51-70')}) | {span} | "
            f"{dri_report.get('day_count', 0)} days | "
            f"DRI {dri_report.get('overall_compliance_pct', 0.0)}%"
        )

        cards: List[str] = []
        for nut in chosen:
            ser = series_map.get(nut)
            if not isinstance(ser, Mapping):
                continue
            svg = cls.renderSvg(nut, ser)
            badges = cls._el(
                "div",
                "".join(
                    [
                        cls._el("span", f"Mean {ser.get('mean', 0):g}", {"class": "b"}),
                        cls._el(
                            "span",
                            f"Within {ser.get('within_days', 0)}d",
                            {"class": "b ok"},
                        ),
                        cls._el(
                            "span",
                            f"Below {ser.get('below_days', 0)}d",
                            {"class": "b lo"},
                        ),
                        cls._el(
                            "span",
                            f"Above {ser.get('above_days', 0)}d",
                            {"class": "b hi"},
                        ),
                    ]
                ),
                {"class": "badges"},
            )
            cards.append(cls._el("section", svg + badges, {"class": "card"}))

        top = cls._el(
            "div",
            cls._el("h1", html.escape(title))
            + cls._el("div", html.escape(meta_txt), {"class": "meta"}),
            {"class": "top"},
        )
        grid = cls._el("div", "".join(cards), {"class": "grid"})
        head_el = cls._el(
            "head",
            cls._el("meta", None, {"charset": "utf-8"})
            + cls._el("title", html.escape(title))
            + cls._el("style", cls._css()),
        )
        body_el = cls._el("body", cls._el("div", top + grid, {"class": "wrap"}))
        return "<!doctype html>" + cls._el("html", head_el + body_el, {"lang": "en"})

    @classmethod
    def writeCharts(
        cls,
        dri_report: Mapping[str, Any],
        out_dir: str | Path,
        *,
        nutrients: Optional[Sequence[str]] = None,
        title: str = "MetaFood DRI Corridor Dashboard",
    ) -> Dict[str, Any]:
        """Atomically write per-nutrient SVG files and index.html dashboard."""
        dest = Path(out_dir).expanduser().resolve()
        series_map = dri_report.get("series") or {}
        chosen = list(nutrients) if nutrients else [
            n for n in cls.DEFAULT_NUTRIENTS if n in series_map
        ]
        if not chosen:
            chosen = sorted(series_map.keys())

        svg_paths: Dict[str, str] = {}
        for nut in chosen:
            ser = series_map.get(nut)
            if not isinstance(ser, Mapping):
                continue
            svg_p = dest / f"{nut}.svg"
            workspace.AtomicFileWriter.write_text_atomic(
                svg_p, cls.renderSvg(nut, ser) + "\n"
            )
            svg_paths[nut] = str(svg_p)

        idx_p = dest / "index.html"
        html_doc = cls.renderDashboard(dri_report, nutrients=chosen, title=title)
        workspace.AtomicFileWriter.write_text_atomic(idx_p, html_doc + "\n")
        return {
            "out_dir": str(dest),
            "index_path": str(idx_p),
            "svg_paths": svg_paths,
            "chart_count": len(svg_paths),
        }
