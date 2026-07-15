"""Support/resistance levels by clustering swing points."""
from __future__ import annotations

from app.schemas.analysis import Level, SwingPoint


def find_levels(
    swings: list[SwingPoint],
    last_price: float,
    tolerance: float,
    max_per_side: int = 4,
) -> list[Level]:
    """Cluster swing prices within `tolerance` (absolute price units, e.g.
    0.25 * ATR). Clusters above the last price become resistance, below it
    support. Strength grows with touch count and recency rank."""
    if not swings or tolerance <= 0:
        return []

    ordered = sorted(swings, key=lambda s: s.price)
    clusters: list[list[SwingPoint]] = []
    for swing in ordered:
        if clusters and abs(swing.price - _center(clusters[-1])) <= tolerance:
            clusters[-1].append(swing)
        else:
            clusters.append([swing])

    levels: list[Level] = []
    max_touches = max(len(c) for c in clusters)
    for cluster in clusters:
        center = _center(cluster)
        if abs(center - last_price) <= tolerance * 0.5:
            continue  # price is sitting on it; not a tradable magnet right now
        kind = "resistance" if center > last_price else "support"
        touches = len(cluster)
        strength = min(1.0, 0.4 + 0.6 * (touches - 1) / max(1, max_touches - 1)) if max_touches > 1 else 0.4
        levels.append(
            Level(
                price=round(center, 2),
                kind=kind,
                touches=touches,
                strength=round(strength, 3),
                last_touch_ts=max(s.ts for s in cluster),
            )
        )

    supports = sorted(
        [l for l in levels if l.kind == "support"], key=lambda l: l.price, reverse=True
    )[:max_per_side]
    resistances = sorted([l for l in levels if l.kind == "resistance"], key=lambda l: l.price)[
        :max_per_side
    ]
    return sorted(supports + resistances, key=lambda l: l.price, reverse=True)


def _center(cluster: list[SwingPoint]) -> float:
    return sum(s.price for s in cluster) / len(cluster)
