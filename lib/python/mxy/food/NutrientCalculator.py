"""Gram-weighted macro/micronutrient calculator and QS JSONL exporter."""

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from mxy.core import workspace  # AtomicFileWriter
from .FoodAliasCatalog import FoodAliasCatalog
from .LogParser import LogParser


class NutrientCalculator:
    """Evaluates parsed 2026.log entries into gram-weighted nutrient totals."""

    SCHEMA_VERSION: int = 1

    def __init__(self, catalog: Optional[FoodAliasCatalog] = None) -> None:
        """Bind a FoodAliasCatalog for two-tier nutrient resolution."""
        self.catalog = catalog if catalog is not None else FoodAliasCatalog()

    def emptyTotals(self) -> Dict[str, float]:
        """Return a zeroed nutrient totals dict across all catalog keys."""
        return {k: 0.0 for k in self.catalog.nutrientKeys()}

    @staticmethod
    def _addTotals(
        acc: Dict[str, float], delta: Mapping[str, float]
    ) -> None:
        """Accumulate numeric nutrient deltas into acc in place."""
        for key in acc.keys():
            acc[key] = round(acc[key] + float(delta.get(key) or 0.0), 4)

    @staticmethod
    def _roundTotals(raw: Mapping[str, float]) -> Dict[str, float]:
        """Return stably rounded nutrient dict suitable for JSON serialization."""
        return {k: round(float(v), 2) for k, v in raw.items()}

    def _computeGrams(
        self,
        token: Mapping[str, Any],
        food: Mapping[str, Any],
        existing_grams: float = 0.0,
    ) -> float:
        """Resolve an ingredient token's mass in grams for add or sub ops."""
        scale_pct = token.get("scale_pct")
        if scale_pct is not None:
            base = (
                existing_grams
                if token.get("op") == "sub" and existing_grams > 0.0
                else float(food["default_serving_g"])
            )
            return round(base * (float(scale_pct) / 100.0), 4)

        amount = token.get("amount")
        if amount is None:
            return float(food["default_serving_g"])

        unit = str(token.get("unit") or "g")
        unit_map = food.get("unit_grams") or {}
        grams = LogParser.toGrams(float(amount), unit, unit_map)
        if grams is not None:
            return grams
        if unit in ("unit", "serving", "scoop", "slice"):
            return round(float(amount) * float(food["default_serving_g"]), 4)
        return round(float(amount), 4)

    def _applyToken(
        self,
        token: Mapping[str, Any],
        mass_by_slug: Dict[str, float],
        unresolved: List[str],
    ) -> None:
        """Apply one parsed ingredient or recipe token onto mass_by_slug."""
        slug = str(token.get("slug") or "")
        op = str(token.get("op") or "add")
        resolved = self.catalog.resolveAny(slug)
        if resolved is None:
            if slug and slug not in unresolved:
                unresolved.append(slug)
            return

        if resolved["kind"] == "recipe":
            scale = (
                float(token["scale_pct"]) / 100.0
                if token.get("scale_pct") is not None
                else (
                    float(token["amount"])
                    if token.get("amount") is not None
                    else 1.0
                )
            )
            sign = -1.0 if op == "sub" else 1.0
            for item in resolved["ingredients"]:
                sub_slug = item["slug"]
                if self.catalog.resolveFood(sub_slug) is None:
                    if sub_slug not in unresolved:
                        unresolved.append(sub_slug)
                    continue
                delta = sign * float(item["grams"]) * scale
                mass_by_slug[sub_slug] = max(
                    0.0, round(mass_by_slug.get(sub_slug, 0.0) + delta, 4)
                )
            return

        existing = mass_by_slug.get(slug, 0.0)
        grams = self._computeGrams(token, resolved, existing_grams=existing)
        if op == "sub":
            mass_by_slug[slug] = max(0.0, round(existing - grams, 4))
        else:
            mass_by_slug[slug] = round(existing + grams, 4)

    def evalEntry(self, entry: Mapping[str, Any]) -> Dict[str, Any]:
        """Compute gram-weighted nutrient totals for one parsed food entry."""
        mass_by_slug: Dict[str, float] = {}
        unresolved: List[str] = []
        for token in entry.get("ingredients") or ():
            self._applyToken(token, mass_by_slug, unresolved)

        totals = self.emptyTotals()
        resolved_items: List[Dict[str, Any]] = []
        total_grams = 0.0
        for slug, grams in mass_by_slug.items():
            if grams <= 0.0:
                continue
            food = self.catalog.resolveFood(slug)
            if food is None:
                continue
            factor = grams / 100.0
            item_tot = {
                k: round(float(v) * factor, 4)
                for k, v in food["per_100g"].items()
            }
            self._addTotals(totals, item_tot)
            total_grams = round(total_grams + grams, 2)
            resolved_items.append(
                {
                    "slug": slug,
                    "name": food["name"],
                    "tier": food["tier"],
                    "grams": round(grams, 2),
                    "kcal": round(item_tot.get("kcal", 0.0), 2),
                    "protein_g": round(item_tot.get("protein_g", 0.0), 2),
                    "carbs_g": round(item_tot.get("carbs_g", 0.0), 2),
                    "fat_g": round(item_tot.get("fat_g", 0.0), 2),
                }
            )

        return {
            "line_no": int(entry.get("line_no") or 0),
            "label": str(entry.get("label") or ""),
            "time_hm": entry.get("time_hm"),
            "location": entry.get("location"),
            "note": str(entry.get("note") or ""),
            "total_grams": total_grams,
            "totals": self._roundTotals(totals),
            "items": resolved_items,
            "unresolved": unresolved,
        }

    def evalMeal(self, meal: Mapping[str, Any]) -> Dict[str, Any]:
        """Aggregate evaluated food entries for one meal block."""
        totals = self.emptyTotals()
        entries: List[Dict[str, Any]] = []
        unresolved: List[str] = []
        total_grams = 0.0
        for raw_entry in meal.get("entries") or ():
            ev = self.evalEntry(raw_entry)
            entries.append(ev)
            self._addTotals(totals, ev["totals"])
            total_grams = round(total_grams + float(ev["total_grams"]), 2)
            for slug in ev["unresolved"]:
                if slug not in unresolved:
                    unresolved.append(slug)
        return {
            "name": str(meal.get("name") or "meal"),
            "time_hm": meal.get("time_hm"),
            "location": meal.get("location"),
            "notes": list(meal.get("notes") or ()),
            "total_grams": total_grams,
            "totals": self._roundTotals(totals),
            "entries": entries,
            "unresolved": unresolved,
        }

    def evalDay(self, day: Mapping[str, Any]) -> Dict[str, Any]:
        """Aggregate evaluated meals for one YYYY-MM-DD log day."""
        totals = self.emptyTotals()
        meals: List[Dict[str, Any]] = []
        unresolved: List[str] = []
        total_grams = 0.0
        for raw_meal in day.get("meals") or ():
            mv = self.evalMeal(raw_meal)
            meals.append(mv)
            self._addTotals(totals, mv["totals"])
            total_grams = round(total_grams + float(mv["total_grams"]), 2)
            for slug in mv["unresolved"]:
                if slug not in unresolved:
                    unresolved.append(slug)
        return {
            "date_ymd": str(day.get("date_ymd") or ""),
            "location": day.get("location"),
            "notes": list(day.get("notes") or ()),
            "total_grams": total_grams,
            "meal_count": len(meals),
            "totals": self._roundTotals(totals),
            "meals": meals,
            "unresolved": unresolved,
        }

    def evalDoc(self, parsed_doc: Mapping[str, Any]) -> Dict[str, Any]:
        """Evaluate an entire LogParser document across all days."""
        days = [self.evalDay(d) for d in (parsed_doc.get("days") or ())]
        unresolved: List[str] = []
        for day in days:
            for slug in day["unresolved"]:
                if slug not in unresolved:
                    unresolved.append(slug)
        return {
            "source": str(parsed_doc.get("source") or ""),
            "day_count": len(days),
            "days": days,
            "unresolved": unresolved,
            "warnings": list(parsed_doc.get("warnings") or ()),
        }

    def evalFile(self, path: str | Path) -> Dict[str, Any]:
        """Parse and evaluate a 2026.log file from disk."""
        return self.evalDoc(LogParser.parseFile(path))

    @staticmethod
    def _stampSha(record: Dict[str, Any]) -> Dict[str, Any]:
        """Compute deterministic content_sha256 for one export record."""
        canonical = json.dumps(
            record, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        )
        out = dict(record)
        out["content_sha256"] = hashlib.sha256(
            canonical.encode("utf-8")
        ).hexdigest()
        return out

    def toExportRecords(
        self, eval_doc: Mapping[str, Any], scope: str = "default"
    ) -> List[Dict[str, Any]]:
        """Build canonical meal and day JSONL export dicts for QS ingestion."""
        clean_scope = str(scope or "default").strip() or "default"
        records: List[Dict[str, Any]] = []
        for day in eval_doc.get("days") or ():
            ymd = str(day["date_ymd"])
            for idx, meal in enumerate(day.get("meals") or (), start=1):
                items = [
                    {
                        "label": e["label"],
                        "grams": e["total_grams"],
                        "kcal": e["totals"].get("kcal", 0.0),
                        "protein_g": e["totals"].get("protein_g", 0.0),
                        "carbs_g": e["totals"].get("carbs_g", 0.0),
                        "fat_g": e["totals"].get("fat_g", 0.0),
                    }
                    for e in (meal.get("entries") or ())
                ]
                m_rec = {
                    "schema_version": self.SCHEMA_VERSION,
                    "record_kind": "food_meal",
                    "scope": clean_scope,
                    "date_ymd": ymd,
                    "time_hm": str(meal.get("time_hm") or "12:00"),
                    "meal_name": str(meal.get("name") or "meal"),
                    "location": str(meal.get("location") or day.get("location") or ""),
                    "notes": list(meal.get("notes") or ()),
                    "total_grams": float(meal.get("total_grams") or 0.0),
                    "totals": dict(meal.get("totals") or {}),
                    "items": items,
                    "unresolved": list(meal.get("unresolved") or ()),
                    "logical_id": f"food:{clean_scope}:{ymd}:{meal['name']}:{idx}",
                }
                records.append(self._stampSha(m_rec))

            d_rec = {
                "schema_version": self.SCHEMA_VERSION,
                "record_kind": "food_day",
                "scope": clean_scope,
                "date_ymd": ymd,
                "time_hm": "23:59",
                "meal_name": "daily_total",
                "location": str(day.get("location") or ""),
                "notes": list(day.get("notes") or ()),
                "total_grams": float(day.get("total_grams") or 0.0),
                "meal_count": int(day.get("meal_count") or 0),
                "totals": dict(day.get("totals") or {}),
                "unresolved": list(day.get("unresolved") or ()),
                "logical_id": f"food:{clean_scope}:{ymd}:day",
            }
            records.append(self._stampSha(d_rec))
        return records

    def writeExportJsonl(
        self,
        eval_doc: Mapping[str, Any],
        out_path: str | Path,
        scope: str = "default",
    ) -> Dict[str, Any]:
        """Atomically write canonical QS food export records as JSONL."""
        target = Path(out_path).expanduser().resolve()
        records = self.toExportRecords(eval_doc, scope=scope)
        lines = [
            json.dumps(rec, sort_keys=True, ensure_ascii=False)
            for rec in records
        ]
        body = ("\n".join(lines) + "\n") if lines else ""
        workspace.AtomicFileWriter.write_text_atomic(target, body)
        return {
            "path": str(target),
            "record_count": len(records),
            "day_count": int(eval_doc.get("day_count") or 0),
            "scope": str(scope or "default").strip() or "default",
        }
