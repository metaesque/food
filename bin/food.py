#!/usr/bin/env python3
"""Zero-CWD CLI entrypoint for MetaFood nutrition DSL, DRI charts, and server."""

from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROJECTS_ROOT = PROJECT_ROOT.parent
for _cand in (
    PROJECT_ROOT / "lib" / "python",
    PROJECTS_ROOT / "core" / "lib" / "python",
):
    if _cand.is_dir() and str(_cand) not in sys.path:
        sys.path.insert(0, str(_cand))

from mxy import food  # noqa: E402  # MetafoodCli


def main() -> int:
    """Delegate process arguments to mxy.food.MetafoodCli.main."""
    return food.MetafoodCli.main()


if __name__ == "__main__":
    sys.exit(main())
