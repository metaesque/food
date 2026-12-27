"""Line-oriented Meta-DSL parser for 2026.log nutrition files."""

from pathlib import Path
import re
from typing import Any, Dict, List, Mapping, Optional, Tuple


class LogParser:
    """Parses 2026.log day, meal, food, metadata, and ingredient syntax."""

    MEAL_NAMES = frozenset({
        "breakfast",
        "brunch",
        "lunch",
        "dinner",
        "supper",
        "snack",
        "snacks",
        "preworkout",
        "postworkout",
        "supplements",
    })
    UNIT_GRAMS: Dict[str, float] = {
        "g": 1.0,
        "gm": 1.0,
        "gram": 1.0,
        "grams": 1.0,
        "kg": 1000.0,
        "mg": 0.001,
        "ml": 1.0,
        "oz": 28.3495,
        "lb": 453.592,
        "cup": 240.0,
        "cups": 240.0,
        "tbsp": 15.0,
        "tsp": 5.0,
    }
    UNIT_ALIASES: Dict[str, str] = {
        "gm": "g",
        "gram": "g",
        "grams": "g",
        "cups": "cup",
        "scoops": "scoop",
        "slices": "slice",
        "units": "unit",
    }
    KNOWN_UNITS = frozenset(
        tuple(UNIT_GRAMS.keys())
        + ("scoop", "scoops", "slice", "slices", "unit", "units")
    )

    _DAY_RE = re.compile(
        r"^(?:day\s*:\s*)?(\d{4}-\d{2}-\d{2})(?:\s+(.*))?$", re.IGNORECASE
    )
    _EXPLICIT_MEAL_RE = re.compile(
        r"^meal\s*:\s*([A-Za-z][A-Za-z0-9_-]*)\s*:?(?:\s+(.*))?$",
        re.IGNORECASE,
    )
    _BARE_MEAL_RE = re.compile(
        r"^([A-Za-z][A-Za-z0-9_-]*)\s*:?(?:\s+(.*))?$"
    )
    _FOOD_PREFIX_RE = re.compile(r"^(?:[-*]\s+|food\s*:\s*)", re.IGNORECASE)
    _TIME_RE = re.compile(r"(?:^|\s)%\s*(\d{1,2}:\d{2})\b")
    _LOC_RE = re.compile(r'(?:^|\s)@\s*(?:"([^"]+)"|\'([^\']+)\'|([^\s,#:]+))')
    _PCT_TAIL_RE = re.compile(r"^(.+?)\s+(\d+(?:\.\d+)?)\s*%$")
    _QTY_TAIL_RE = re.compile(
        r"^(.+?)\s+(\d+(?:\.\d+)?)\s*([A-Za-z]+)?$"
    )
    _QTY_HEAD_RE = re.compile(
        r"^(\d+(?:\.\d+)?)\s*([A-Za-z]+)?\s+([A-Za-z][A-Za-z0-9_ -]*)$"
    )

    @classmethod
    def normSlug(cls, raw: str) -> str:
        """Normalize a raw food or meal label to lowercase snake_case."""
        cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", str(raw or "").strip().lower())
        return cleaned.strip("_")

    @classmethod
    def normUnit(cls, raw_unit: Optional[str]) -> str:
        """Normalize unit abbreviations to canonical lowercase unit keys."""
        key = str(raw_unit or "").strip().lower()
        return cls.UNIT_ALIASES.get(key, key)

    @classmethod
    def toGrams(
        cls,
        amount: float,
        unit: str,
        unit_map: Optional[Mapping[str, float]] = None,
    ) -> Optional[float]:
        """Convert amount and unit to grams using catalog overrides or SI."""
        canon = cls.normUnit(unit or "g")
        if unit_map and canon in unit_map:
            return round(float(amount) * float(unit_map[canon]), 4)
        if canon in cls.UNIT_GRAMS:
            return round(float(amount) * cls.UNIT_GRAMS[canon], 4)
        return None

    @classmethod
    def extractMeta(cls, raw_line: str) -> Dict[str, Any]:
        """Extract inline #: note, % HH:MM time, and @ location from text."""
        text = str(raw_line or "")
        note = ""
        in_quote: Optional[str] = None
        for idx in range(len(text) - 1):
            ch = text[idx]
            if ch in ('"', "'"):
                if in_quote is None:
                    in_quote = ch
                elif in_quote == ch:
                    in_quote = None
            elif in_quote is None and text[idx : idx + 2] == "#:":
                note = text[idx + 2 :].strip()
                text = text[:idx].rstrip()
                break

        time_hm: Optional[str] = None
        m_time = cls._TIME_RE.search(text)
        if m_time:
            hh, mm = m_time.group(1).split(":")
            time_hm = f"{int(hh):02d}:{int(mm):02d}"
            text = (text[: m_time.start()] + " " + text[m_time.end() :]).strip()

        location: Optional[str] = None
        m_loc = cls._LOC_RE.search(text)
        if m_loc:
            location = (m_loc.group(1) or m_loc.group(2) or m_loc.group(3) or "").strip()
            text = (text[: m_loc.start()] + " " + text[m_loc.end() :]).strip()

        return {
            "body": text.strip(),
            "time_hm": time_hm,
            "location": location,
            "note": note,
        }

    @classmethod
    def parseIngredient(cls, raw_token: str) -> Dict[str, Any]:
        """Parse one ingredient token with +, -, % modifiers and unit fallback."""
        tok = str(raw_token or "").strip()
        if not tok:
            raise ValueError("Empty ingredient token.")

        op = "add"
        modifier = ""
        if tok[0] in ("+", "-"):
            modifier = tok[0]
            op = "sub" if modifier == "-" else "add"
            tok = tok[1:].strip()

        m_pct = cls._PCT_TAIL_RE.match(tok)
        if m_pct:
            return {
                "slug": cls.normSlug(m_pct.group(1)),
                "raw": raw_token.strip(),
                "op": op,
                "modifier": "%",
                "scale_pct": float(m_pct.group(2)),
                "amount": None,
                "unit": None,
                "unitless": False,
            }

        m_tail = cls._QTY_TAIL_RE.match(tok)
        if m_tail:
            raw_unit = m_tail.group(3)
            unit_norm = cls.normUnit(raw_unit) if raw_unit else "g"
            if raw_unit is None or unit_norm in cls.KNOWN_UNITS:
                return {
                    "slug": cls.normSlug(m_tail.group(1)),
                    "raw": raw_token.strip(),
                    "op": op,
                    "modifier": modifier,
                    "scale_pct": None,
                    "amount": float(m_tail.group(2)),
                    "unit": unit_norm,
                    "unitless": raw_unit is None,
                }

        m_head = cls._QTY_HEAD_RE.match(tok)
        if m_head:
            raw_unit = m_head.group(2)
            unit_norm = cls.normUnit(raw_unit) if raw_unit else "g"
            if raw_unit is None or unit_norm in cls.KNOWN_UNITS:
                return {
                    "slug": cls.normSlug(m_head.group(3)),
                    "raw": raw_token.strip(),
                    "op": op,
                    "modifier": modifier,
                    "scale_pct": None,
                    "amount": float(m_head.group(1)),
                    "unit": unit_norm,
                    "unitless": raw_unit is None,
                }

        return {
            "slug": cls.normSlug(tok),
            "raw": raw_token.strip(),
            "op": op,
            "modifier": modifier,
            "scale_pct": None,
            "amount": None,
            "unit": None,
            "unitless": False,
        }

    @classmethod
    def _splitIngredients(cls, body: str) -> Tuple[str, List[Dict[str, Any]]]:
        """Split optional dish label and comma-separated ingredient tokens."""
        cleaned = cls._FOOD_PREFIX_RE.sub("", body).strip()
        label = ""
        if ":" in cleaned:
            head, tail = cleaned.split(":", 1)
            if head.strip() and tail.strip() and "," not in head:
                label = cls.normSlug(head)
                cleaned = tail.strip()
        items = [
            cls.parseIngredient(part)
            for part in cleaned.split(",")
            if part.strip()
        ]
        if not label and items:
            label = items[0]["slug"]
        return label, items

    @classmethod
    def _matchMealHeader(cls, stripped: str) -> Optional[Tuple[str, str]]:
        """Match explicit meal: or known meal keyword header line."""
        m_exp = cls._EXPLICIT_MEAL_RE.match(stripped)
        if m_exp:
            return cls.normSlug(m_exp.group(1)), (m_exp.group(2) or "").strip()
        m_bare = cls._BARE_MEAL_RE.match(stripped)
        if m_bare and m_bare.group(1).lower() in cls.MEAL_NAMES:
            return cls.normSlug(m_bare.group(1)), (m_bare.group(2) or "").strip()
        return None

    @classmethod
    def _appendEntry(
        cls,
        day: Dict[str, Any],
        meal: Dict[str, Any],
        body: str,
        meta: Mapping[str, Any],
        line_no: int,
    ) -> None:
        """Parse and append one food entry onto the active meal."""
        label, ingredients = cls._splitIngredients(body)
        if not ingredients:
            return
        meal["entries"].append(
            {
                "line_no": line_no,
                "label": label,
                "time_hm": meta["time_hm"] or meal["time_hm"],
                "location": meta["location"] or meal["location"] or day["location"],
                "note": meta["note"],
                "ingredients": ingredients,
            }
        )

    @classmethod
    def parseText(cls, text: str, source: str = "") -> Dict[str, Any]:
        """Parse 2026.log Meta-DSL text into structured days, meals, and foods."""
        days: List[Dict[str, Any]] = []
        top_notes: List[str] = []
        warnings: List[Dict[str, Any]] = []
        cur_day: Optional[Dict[str, Any]] = None
        cur_meal: Optional[Dict[str, Any]] = None

        for line_no, raw_line in enumerate(text.splitlines(), start=1):
            stripped = raw_line.strip()
            if not stripped:
                continue
            if stripped.startswith("#") and not stripped.startswith("#:"):
                continue
            if stripped.startswith("#:"):
                note_txt = stripped[2:].strip()
                if cur_meal is not None:
                    cur_meal["notes"].append(note_txt)
                elif cur_day is not None:
                    cur_day["notes"].append(note_txt)
                else:
                    top_notes.append(note_txt)
                continue

            m_day = cls._DAY_RE.match(stripped)
            if m_day:
                meta = cls.extractMeta(m_day.group(2) or "")
                cur_day = {
                    "date_ymd": m_day.group(1),
                    "location": meta["location"],
                    "notes": [meta["note"]] if meta["note"] else [],
                    "meals": [],
                    "line_no": line_no,
                }
                days.append(cur_day)
                cur_meal = None
                continue

            if cur_day is None:
                warnings.append(
                    {"line_no": line_no, "reason": "line_before_day", "raw": stripped}
                )
                continue

            meal_match = cls._matchMealHeader(stripped)
            if meal_match is not None:
                meal_name, rest = meal_match
                meta = cls.extractMeta(rest)
                cur_meal = {
                    "name": meal_name,
                    "time_hm": meta["time_hm"],
                    "location": meta["location"] or cur_day["location"],
                    "notes": [meta["note"]] if meta["note"] else [],
                    "entries": [],
                    "line_no": line_no,
                }
                cur_day["meals"].append(cur_meal)
                if meta["body"]:
                    cls._appendEntry(cur_day, cur_meal, meta["body"], meta, line_no)
                continue

            if cur_meal is None:
                cur_meal = {
                    "name": "meal",
                    "time_hm": None,
                    "location": cur_day["location"],
                    "notes": [],
                    "entries": [],
                    "line_no": line_no,
                }
                cur_day["meals"].append(cur_meal)

            meta = cls.extractMeta(stripped)
            if meta["body"]:
                cls._appendEntry(cur_day, cur_meal, meta["body"], meta, line_no)
            elif meta["note"]:
                cur_meal["notes"].append(meta["note"])

        return {
            "source": str(source or ""),
            "days": days,
            "notes": top_notes,
            "warnings": warnings,
        }

    @classmethod
    def parseFile(cls, path: str | Path) -> Dict[str, Any]:
        """Read UTF-8 2026.log file from disk and parse into structured days."""
        fp = Path(path).expanduser().resolve()
        return cls.parseText(fp.read_text(encoding="utf-8"), source=str(fp))
