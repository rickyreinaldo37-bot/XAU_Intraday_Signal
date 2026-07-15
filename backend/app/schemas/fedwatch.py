from __future__ import annotations

from pydantic import BaseModel


class FedWatchOutlook(BaseModel):
    meeting_date: str  # ISO date of the next FOMC decision
    days_to_meeting: int
    current_target_range: str
    # Probability per rate move in basis points, e.g. {"-25": 0.62, "0": 0.38}
    probabilities: dict[str, float]
    expected_move_bps: float
    implied_post_meeting_rate: float | None = None
    source: str
    as_of_ts: int
    note: str = ""
