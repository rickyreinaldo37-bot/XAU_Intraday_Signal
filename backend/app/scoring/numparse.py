"""Parse economic-calendar value strings like "3.2%", "-0.5%", "250K", "1.2M"."""
from __future__ import annotations

import re

_MULTIPLIERS = {"K": 1e3, "M": 1e6, "B": 1e9, "T": 1e12}
_NUM_RE = re.compile(r"^\s*(-?\d+(?:[.,]\d+)?)\s*([KMBT])?\s*%?\s*$", re.IGNORECASE)


def parse_numeric(raw: str | None) -> float | None:
    """Best-effort numeric parse. Returns None for empty/non-numeric input."""
    if raw is None:
        return None
    cleaned = str(raw).strip().replace(" ", " ")
    if not cleaned:
        return None
    # Strip currency symbols and thousands separators like "1,234.5"
    cleaned = re.sub(r"[$€£¥]", "", cleaned)
    if re.match(r"^-?\d{1,3}(,\d{3})+(\.\d+)?$", cleaned):
        cleaned = cleaned.replace(",", "")
    m = _NUM_RE.match(cleaned)
    if not m:
        return None
    number = float(m.group(1).replace(",", "."))
    suffix = m.group(2)
    if suffix:
        number *= _MULTIPLIERS[suffix.upper()]
    return number
