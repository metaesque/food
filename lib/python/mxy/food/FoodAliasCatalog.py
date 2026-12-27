"""Two-tier USDA FoodData Central, branded alias, and recipe catalog."""

import json
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

from .LogParser import LogParser
from .Paths import Paths


class FoodAliasCatalog:
    """Resolves Tier-1 USDA foods, Tier-2 branded aliases, and recipes."""

    def __init__(
        self,
        catalog_path: Optional[str | Path] = None,
        override_path: Optional[str | Path] = None,
        paths: Optional[Paths] = None,
        *,
        raw_data: Optional[Mapping[str, Any]] = None,
        override_data: Optional[Mapping[str, Any]] = None,
    ) -> None:
        """Load seed USDA/branded JSON and optional local overlay merge."""
        self.paths = paths if paths is not None else Paths()
        self.catalog_path: Path = (
            Path(catalog_path).expanduser().resolve()
            if catalog_path is not None
            else self.paths.catalogPath()
        )
        self.override_path: Optional[Path] = (
            Path(override_path).expanduser().resolve()
            if override_path is not None
            else self.paths.overridePath()
        )
        base = (
            dict(raw_data)
            if raw_data is not None
            else self._loadJson(self.catalog_path)
        )
        overlay: Optional[Mapping[str, Any]] = override_data
        self.override_loaded: bool = False
        if (
            overlay is None
            and raw_data is None
            and self.override_path is not None
            and self.override_path.is_file()
        ):
            overlay = self._loadJson(self.override_path)
        if overlay is not None:
            self.override_loaded = True

        self._units: Dict[str, str] = {}
        self._usda: Dict[str, Dict[str, Any]] = {}
        self._branded: Dict[str, Dict[str, Any]] = {}
        self._recipes: Dict[str, Dict[str, Any]] = {}
        self._ingestCatalog(base)
        if overlay:
            self._ingestCatalog(overlay)

    @staticmethod
    def _loadJson(path: Path) -> Dict[str, Any]:
        """Read and validate a UTF-8 JSON mapping from disk."""
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, Mapping):
            raise ValueError(f"Expected JSON object in {path}.")
        return dict(data)

    @classmethod
    def fromDict(
        cls,
        data: Mapping[str, Any],
        override: Optional[Mapping[str, Any]] = None,
    ) -> "FoodAliasCatalog":
        """Build an in-memory FoodAliasCatalog directly from dicts."""
        return cls(raw_data=data, override_data=override)

    def _ingestCatalog(self, data: Mapping[str, Any]) -> None:
        """Merge nutrients, USDA foods, branded aliases, and recipes."""
        for k, u in (data.get("nutrients") or {}).items():
            self._units[str(k)] = str(u)
        for raw_slug, item in (data.get("usda_foods") or {}).items():
            slug = LogParser.normSlug(raw_slug)
            if slug and isinstance(item, Mapping):
                self._usda[slug] = dict(item)
        for raw_slug, item in (data.get("branded_aliases") or {}).items():
            slug = LogParser.normSlug(raw_slug)
            if slug and isinstance(item, Mapping):
                self._branded[slug] = dict(item)
        for raw_slug, item in (data.get("recipes") or {}).items():
            slug = LogParser.normSlug(raw_slug)
            if slug and isinstance(item, Mapping):
                self._recipes[slug] = dict(item)

    def nutrientKeys(self) -> Tuple[str, ...]:
        """Return ordered nutrient field keys tracked by this catalog."""
        return tuple(self._units.keys())

    def nutrientUnits(self) -> Dict[str, str]:
        """Return shallow copy mapping nutrient key to display unit."""
        return dict(self._units)

    def _normNutrients(self, raw: Mapping[str, Any]) -> Dict[str, float]:
        """Normalize a per-100g nutrient dict across all catalog keys."""
        return {
            key: float(raw.get(key) or 0.0)
            for key in self._units.keys()
        }

    def resolveFood(self, raw_slug: str) -> Optional[Dict[str, Any]]:
        """Resolve a branded alias or Tier-1 USDA food into per-100g specs."""
        slug = LogParser.normSlug(raw_slug)
        if not slug:
            return None
        if slug in self._branded:
            br = self._branded[slug]
            ref_slug = LogParser.normSlug(str(br.get("usda_ref") or ""))
            ref = self._usda.get(ref_slug) if ref_slug else None
            base_100 = (
                br.get("per_100g")
                if isinstance(br.get("per_100g"), Mapping)
                else (ref.get("per_100g") if ref else None)
            )
            if not isinstance(base_100, Mapping):
                return None
            unit_map = dict((ref or {}).get("unit_grams") or {})
            unit_map.update(br.get("unit_grams") or {})
            serving = float(
                br.get("serving_g")
                or br.get("default_serving_g")
                or (ref or {}).get("default_serving_g")
                or 100.0
            )
            return {
                "slug": slug,
                "tier": "branded",
                "name": str(br.get("name") or (ref or {}).get("name") or slug),
                "brand": str(br.get("brand") or ""),
                "usda_ref": ref_slug or None,
                "fdc_id": (ref or {}).get("fdc_id"),
                "default_serving_g": serving,
                "unit_grams": {k: float(v) for k, v in unit_map.items()},
                "per_100g": self._normNutrients(base_100),
            }
        if slug in self._usda:
            us = self._usda[slug]
            return {
                "slug": slug,
                "tier": "usda",
                "name": str(us.get("name") or slug),
                "brand": "USDA",
                "usda_ref": slug,
                "fdc_id": us.get("fdc_id"),
                "default_serving_g": float(us.get("default_serving_g") or 100.0),
                "unit_grams": {
                    k: float(v) for k, v in (us.get("unit_grams") or {}).items()
                },
                "per_100g": self._normNutrients(us.get("per_100g") or {}),
            }
        return None

    def resolveRecipe(self, raw_slug: str) -> Optional[Dict[str, Any]]:
        """Resolve a composite recipe slug into normalized ingredient items."""
        slug = LogParser.normSlug(raw_slug)
        rec = self._recipes.get(slug)
        if not rec:
            return None
        items = [
            {
                "slug": LogParser.normSlug(str(it.get("slug") or "")),
                "grams": float(it.get("grams") or 0.0),
            }
            for it in (rec.get("ingredients") or ())
            if str(it.get("slug") or "").strip()
        ]
        return {
            "slug": slug,
            "tier": "recipe",
            "name": str(rec.get("name") or slug),
            "ingredients": items,
        }

    def resolveAny(self, raw_slug: str) -> Optional[Dict[str, Any]]:
        """Resolve slug as a composite recipe first, else branded/USDA food."""
        rec = self.resolveRecipe(raw_slug)
        if rec is not None:
            return {"kind": "recipe", **rec}
        food = self.resolveFood(raw_slug)
        if food is not None:
            return {"kind": "food", **food}
        return None

    def search(self, query: str = "", limit: int = 25) -> List[Dict[str, Any]]:
        """Search USDA foods, branded aliases, and recipes by substring."""
        q = str(query or "").strip().lower()
        hits: List[Dict[str, Any]] = []
        for slug in sorted(self._usda.keys()):
            food = self.resolveFood(slug)
            if food and (not q or q in slug or q in food["name"].lower()):
                hits.append(
                    {
                        "slug": slug,
                        "tier": "usda",
                        "name": food["name"],
                        "serving_g": food["default_serving_g"],
                        "kcal_100g": food["per_100g"].get("kcal", 0.0),
                    }
                )
        for slug in sorted(self._branded.keys()):
            food = self.resolveFood(slug)
            if food and (
                not q
                or q in slug
                or q in food["name"].lower()
                or q in food["brand"].lower()
            ):
                hits.append(
                    {
                        "slug": slug,
                        "tier": "branded",
                        "name": f"{food['brand']} {food['name']}".strip(),
                        "serving_g": food["default_serving_g"],
                        "kcal_100g": food["per_100g"].get("kcal", 0.0),
                    }
                )
        for slug in sorted(self._recipes.keys()):
            rec = self.resolveRecipe(slug)
            if rec and (not q or q in slug or q in rec["name"].lower()):
                hits.append(
                    {
                        "slug": slug,
                        "tier": "recipe",
                        "name": rec["name"],
                        "serving_g": round(
                            sum(i["grams"] for i in rec["ingredients"]), 1
                        ),
                        "kcal_100g": 0.0,
                    }
                )
        return hits[: max(1, int(limit))]

    def summary(self) -> Dict[str, Any]:
        """Return catalog inventory counts and active override status."""
        return {
            "usda_count": len(self._usda),
            "branded_count": len(self._branded),
            "recipe_count": len(self._recipes),
            "nutrient_count": len(self._units),
            "override_loaded": self.override_loaded,
            "catalog_path": str(self.catalog_path),
        }
