"""Age and sex Dietary Reference Intake (DRI) corridor evaluator."""

import json
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Union

from .Paths import Paths


class DriEvaluator:
    """Evaluates daily nutrient totals against National Academies DRI bounds."""

    STATUS_BELOW: str = "below"
    STATUS_WITHIN: str = "within"
    STATUS_ABOVE: str = "above"
    STATUS_UNBOUNDED: str = "unbounded"
    DEFAULT_SEX: str = "M"
    DEFAULT_AGE: int = 57
    DEFAULT_WINDOW: int = 7

    def __init__(
        self,
        bounds_path: Optional[str | Path] = None,
        paths: Optional[Paths] = None,
        *,
        raw_data: Optional[Mapping[str, Any]] = None,
    ) -> None:
        """Load tracked dri_bounds.json or an explicit in-memory bounds map."""
        self.paths = paths if paths is not None else Paths()
        self.bounds_path: Path = (
            Path(bounds_path).expanduser().resolve()
            if bounds_path is not None
            else self.paths.driBoundsPath()
        )
        data = (
            dict(raw_data)
            if raw_data is not None
            else json.loads(self.bounds_path.read_text(encoding="utf-8"))
        )
        if not isinstance(data, Mapping) or "profiles" not in data:
            raise ValueError("Invalid DRI bounds document: missing profiles.")
        self._units: Dict[str, str] = {
            str(k): str(v) for k, v in (data.get("units") or {}).items()
        }
        self._profiles: Dict[str, Dict[str, Dict[str, Dict[str, Any]]]] = {
            str(sex).upper(): {
                str(band): dict(nutrients)
                for band, nutrients in bands.items()
            }
            for sex, bands in (data.get("profiles") or {}).items()
        }
        def_prof = data.get("default_profile") or {}
        self.default_sex: str = self.normSex(
            str(def_prof.get("sex") or self.DEFAULT_SEX)
        )
        self.default_age: int = int(def_prof.get("age") or self.DEFAULT_AGE)

    @classmethod
    def normSex(cls, sex: str) -> str:
        """Normalize sex selector to canonical M or F code."""
        cleaned = str(sex or cls.DEFAULT_SEX).strip().upper()
        if cleaned in ("M", "MALE"):
            return "M"
        if cleaned in ("F", "FEMALE"):
            return "F"
        raise ValueError(f"Unsupported sex {sex!r}; expected M or F.")

    @classmethod
    def ageBand(cls, age: int) -> str:
        """Map adult numeric age into National Academies DRI age bracket."""
        val = int(age)
        if val < 31:
            return "19-30"
        if val < 51:
            return "31-50"
        if val < 71:
            return "51-70"
        return "71+"

    def nutrientUnit(self, nutrient: str) -> str:
        """Return display unit string for one nutrient key."""
        return self._units.get(str(nutrient), "")

    def profileBounds(
        self,
        age: Optional[int] = None,
        sex: Optional[str] = None,
    ) -> Dict[str, Dict[str, Optional[float]]]:
        """Return min/max DRI bounds dict for the requested age and sex."""
        eff_sex = self.normSex(sex if sex is not None else self.default_sex)
        eff_age = int(age if age is not None else self.default_age)
        band = self.ageBand(eff_age)
        raw_band = self._profiles.get(eff_sex, {}).get(band)
        if raw_band is None:
            raise ValueError(f"No DRI profile for sex={eff_sex}, band={band}.")
        out: Dict[str, Dict[str, Optional[float]]] = {}
        for key, spec in raw_band.items():
            low = None if spec.get("min") is None else float(spec["min"])
            high = None if spec.get("max") is None else float(spec["max"])
            out[str(key)] = {"min": low, "max": high}
        return out

    @classmethod
    def classify(
        cls,
        value: float,
        low: Optional[float],
        high: Optional[float],
    ) -> str:
        """Classify value against optional min/max DRI corridor bounds."""
        if low is None and high is None:
            return cls.STATUS_UNBOUNDED
        val = float(value)
        if low is not None and val < float(low):
            return cls.STATUS_BELOW
        if high is not None and val > float(high):
            return cls.STATUS_ABOVE
        return cls.STATUS_WITHIN

    def evalDay(
        self,
        day: Mapping[str, Any],
        *,
        age: Optional[int] = None,
        sex: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Evaluate one evaluated day's totals against age/sex DRI bounds."""
        eff_sex = self.normSex(sex if sex is not None else self.default_sex)
        eff_age = int(age if age is not None else self.default_age)
        bounds = self.profileBounds(age=eff_age, sex=eff_sex)
        totals = day.get("totals") or {}
        counts = {
            self.STATUS_BELOW: 0,
            self.STATUS_WITHIN: 0,
            self.STATUS_ABOVE: 0,
            self.STATUS_UNBOUNDED: 0,
        }
        nutrients: Dict[str, Dict[str, Any]] = {}
        for key, spec in bounds.items():
            val = round(float(totals.get(key) or 0.0), 2)
            low = spec["min"]
            high = spec["max"]
            st = self.classify(val, low, high)
            counts[st] += 1
            pct_min = (
                round((val / low) * 100.0, 1)
                if (low is not None and low > 0.0)
                else None
            )
            nutrients[key] = {
                "value": val,
                "min": low,
                "max": high,
                "unit": self.nutrientUnit(key),
                "status": st,
                "pct_min": pct_min,
            }
        bounded = counts[self.STATUS_BELOW] + counts[self.STATUS_WITHIN] + counts[self.STATUS_ABOVE]
        comp = round((counts[self.STATUS_WITHIN] / bounded) * 100.0, 1) if bounded else 0.0
        return {
            "date_ymd": str(day.get("date_ymd") or ""),
            "age": eff_age,
            "sex": eff_sex,
            "age_band": self.ageBand(eff_age),
            "counts": counts,
            "compliance_pct": comp,
            "nutrients": nutrients,
        }

    @staticmethod
    def _rollingAvg(values: Sequence[float], window: int) -> List[float]:
        """Compute trailing rolling arithmetic mean across values."""
        win = max(1, int(window))
        out: List[float] = []
        for idx in range(len(values)):
            start = max(0, idx - win + 1)
            chunk = values[start : idx + 1]
            out.append(round(sum(chunk) / len(chunk), 2))
        return out

    def evalSeries(
        self,
        source: Union[Mapping[str, Any], Sequence[Mapping[str, Any]]],
        *,
        age: Optional[int] = None,
        sex: Optional[str] = None,
        window: int = DEFAULT_WINDOW,
    ) -> Dict[str, Any]:
        """Evaluate multi-day series with rolling averages and compliance."""
        raw_days = (
            list(source.get("days") or ())
            if isinstance(source, Mapping)
            else list(source)
        )
        ordered = sorted(raw_days, key=lambda d: str(d.get("date_ymd") or ""))
        eff_sex = self.normSex(sex if sex is not None else self.default_sex)
        eff_age = int(age if age is not None else self.default_age)
        bounds = self.profileBounds(age=eff_age, sex=eff_sex)
        day_evals = [
            self.evalDay(d, age=eff_age, sex=eff_sex) for d in ordered
        ]
        dates = [d["date_ymd"] for d in day_evals]

        series: Dict[str, Dict[str, Any]] = {}
        tot_within = 0
        tot_bounded = 0
        for key, spec in bounds.items():
            vals = [d["nutrients"][key]["value"] for d in day_evals]
            statuses = [d["nutrients"][key]["status"] for d in day_evals]
            rolling = self._rollingAvg(vals, window)
            c_below = statuses.count(self.STATUS_BELOW)
            c_within = statuses.count(self.STATUS_WITHIN)
            c_above = statuses.count(self.STATUS_ABOVE)
            bounded = c_below + c_within + c_above
            tot_within += c_within
            tot_bounded += bounded
            series[key] = {
                "nutrient": key,
                "unit": self.nutrientUnit(key),
                "min": spec["min"],
                "max": spec["max"],
                "dates": list(dates),
                "values": vals,
                "rolling_avg": rolling,
                "statuses": statuses,
                "mean": round(sum(vals) / len(vals), 2) if vals else 0.0,
                "min_val": min(vals) if vals else 0.0,
                "max_val": max(vals) if vals else 0.0,
                "below_days": c_below,
                "within_days": c_within,
                "above_days": c_above,
                "compliance_pct": (
                    round((c_within / bounded) * 100.0, 1) if bounded else 0.0
                ),
            }

        overall = (
            round((tot_within / tot_bounded) * 100.0, 1) if tot_bounded else 0.0
        )
        return {
            "profile": {
                "age": eff_age,
                "sex": eff_sex,
                "age_band": self.ageBand(eff_age),
            },
            "window": max(1, int(window)),
            "day_count": len(day_evals),
            "dates": dates,
            "overall_compliance_pct": overall,
            "days": day_evals,
            "series": series,
        }
