"""Nonnegative routing surrogate E = alpha*km + P_aux*hours."""
from __future__ import annotations

import math
from dataclasses import dataclass

from dart_ev.traffic.costs import PathTraversal


@dataclass(frozen=True)
class EnergyParams:
    alpha_kwh_per_km: float
    p_aux_kw: float

    def edge_energy_kwh(self, distance_m: float, travel_time_s: float) -> float:
        km = distance_m / 1000.0
        hours = travel_time_s / 3600.0
        e = self.alpha_kwh_per_km * km + self.p_aux_kw * hours
        return max(0.0, e)


def path_energy_kwh(traversal: PathTraversal, params: EnergyParams) -> float:
    total = 0.0
    for leg in traversal.legs:
        total += params.edge_energy_kwh(leg.distance_m, leg.travel_time_s)
    return total


def required_soc_fraction(
    total_kwh: float,
    reserve_kwh: float,
    usable_capacity_kwh: float,
) -> float:
    if usable_capacity_kwh <= 0:
        return float("inf")
    return max(0.0, (total_kwh + reserve_kwh) / usable_capacity_kwh)


@dataclass
class PrefixFeasibility:
    feasible: bool
    min_soc_fraction: float
    failure_at_leg: int | None = None


def prefix_feasibility_signed(
    leg_energies_kwh: list[float],
    usable_capacity_kwh: float,
    depart_soc_fraction: float,
    reserve_kwh: float,
) -> PrefixFeasibility:
    """Chronological SOC with clipping at 0 and capacity (signed increments allowed)."""
    soc = depart_soc_fraction * usable_capacity_kwh
    cap = usable_capacity_kwh
    min_soc = soc
    for i, de in enumerate(leg_energies_kwh):
        soc = min(cap, max(0.0, soc - de))
        min_soc = min(min_soc, soc)
        if soc < 0:
            return PrefixFeasibility(False, min_soc / cap, failure_at_leg=i)
    if soc < reserve_kwh:
        return PrefixFeasibility(False, min_soc / cap, failure_at_leg=len(leg_energies_kwh))
    return PrefixFeasibility(True, min_soc / cap)


def prefix_feasibility_nonnegative(
    traversal: PathTraversal,
    params: EnergyParams,
    usable_capacity_kwh: float,
    reserve_kwh: float,
) -> PrefixFeasibility:
    """Pilot nonnegative model: cumulative consumption only."""
    soc_kwh = usable_capacity_kwh
    min_soc = soc_kwh
    for i, leg in enumerate(traversal.legs):
        e = params.edge_energy_kwh(leg.distance_m, leg.travel_time_s)
        soc_kwh -= e
        min_soc = min(min_soc, soc_kwh)
        if soc_kwh < reserve_kwh:
            return PrefixFeasibility(False, min_soc / usable_capacity_kwh, failure_at_leg=i)
    return PrefixFeasibility(True, min_soc / usable_capacity_kwh)