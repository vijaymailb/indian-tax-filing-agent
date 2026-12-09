import json
import re
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data" / "key_figures.json"


def normalise_fy(fy):
    """Accept '2025-26', '2025-2026', 'FY2025-26' or 2025 and return '2025-26'."""
    s = str(fy).upper().replace("FY", "").strip()
    m = re.fullmatch(r"(\d{4})(?:-(\d{2}|\d{4}))?", s)
    if not m:
        raise ValueError(f"Financial year '{fy}' not understood. Use e.g. 2025-26.")
    start = int(m.group(1))
    return f"{start}-{str(start + 1)[2:]}"


class Figures:
    """Year-tagged figures. Tracks which were used and whether they are verified."""

    def __init__(self, fy, path=DATA):
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        years = raw["years"]
        key = normalise_fy(fy)
        if key not in years:
            raise KeyError(
                f"No figures for FY {key}. Known: {', '.join(sorted(years))}. "
                "Add them to data/key_figures.json with a source (see UPDATING.md)."
            )
        self.fy = key
        self._d = years[key]
        self.used = {}

    def get(self, name):
        item = self._d[name]
        self.used[name] = item["status"]
        return item["value"]

    def warnings(self):
        return [f"'{k}' is {v}; verify against official sources." for k, v in sorted(self.used.items()) if v != "verified"]
