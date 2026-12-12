"""Request, status, and certificate types for the certified solver (STEP 06)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class SolveMode(str, Enum):
    EXACT = "exact"
    TOLERANCE = "tolerance"
    KNOWN_CHARGE = "known_charge"


# Extended resource: finite int, or None for mathematical infinity / unknown upper.
FIN = int
INF = None


@dataclass(frozen=True, slots=True)
class CertifiedRequest:
    source: int
    k: int
    mode: SolveMode = SolveMode.EXACT
    epsilon_ticks: int = 0
    starting_charge: int | None = None  # known-charge battery b
    j: int | None = None  # known-charge alternatives; defaults to k
    max_expansions: int | None = None
    max_seconds: float | None = None
    units: str = "integer_wh_ticks"
    # STEP 07: "baseline" (Step 06 ablation) or "site_time" (tighter frontier)
    bound_policy: str = "baseline"


@dataclass
class RankInterval:
    rank: int
    lower: int | None  # None => +∞
    upper: int | None  # None => +∞ / unknown
    exact: bool = False
    tolerance_met: bool = False


@dataclass
class WitnessRoute:
    site: int
    threshold_wh: int
    arc_ids: list[int]
    terminal_state: int


@dataclass
class CertifiedResult:
    status: str
    mode: str
    k: int
    ranks: list[RankInterval]
    witnesses: list[WitnessRoute]
    known_charge: dict[str, Any] | None
    units: str
    model_revision: int
    request_digest: str
    model_digest: str
    expanded_states: int
    frontier_states: int
    generated_movements: int
    iterations: int
    stop_reason: str
    timings_ms: dict[str, float] = field(default_factory=dict)
    diagnostics: dict[str, Any] = field(default_factory=dict)

    def to_dict(self):
        return {
            "status": self.status,
            "mode": self.mode,
            "k": self.k,
            "ranks": [
                {
                    "rank": r.rank,
                    "lower": r.lower,
                    "upper": r.upper,
                    "exact": r.exact,
                    "tolerance_met": r.tolerance_met,
                }
                for r in self.ranks
            ],
            "witnesses": [
                {
                    "site": w.site,
                    "threshold_wh": w.threshold_wh,
                    "arc_ids": list(w.arc_ids),
                    "terminal_state": w.terminal_state,
                }
                for w in self.witnesses
            ],
            "known_charge": self.known_charge,
            "units": self.units,
            "model_revision": self.model_revision,
            "request_digest": self.request_digest,
            "model_digest": self.model_digest,
            "expanded_states": self.expanded_states,
            "frontier_states": self.frontier_states,
            "generated_movements": self.generated_movements,
            "iterations": self.iterations,
            "stop_reason": self.stop_reason,
            "timings_ms": dict(self.timings_ms),
            "diagnostics": dict(self.diagnostics),
        }
