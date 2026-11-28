"""Independent selected-choice check, with shared losses treated jointly."""

from __future__ import annotations

from statistics import mean

from .evidence import number


def checked_choice(rows: list[dict]) -> set[str]:
    sites = {row["site_id"] for row in rows}
    ids = {row["execution_id"] for row in rows}
    if len(rows) != 2 or len(sites) != 2 or len(ids) != 2 or "" in sites or "" in ids:
        raise ValueError("selected loss needs two distinct physical executions at two distinct sites")
    return ids


def loss_interval(rows: list[dict], losses: dict[str, tuple[float, float]], horizon_s: float) -> tuple[float, float]:
    ends = [checked_interval(losses[key], horizon_s) for key in checked_choice(rows)]
    return max(low for low, _ in ends), max(high for _, high in ends)


def checked_interval(interval: tuple[float, float], horizon_s: float) -> tuple[float, float]:
    low, high = (number(value) for value in interval)
    if not 0 <= low <= high <= number(horizon_s):
        raise ValueError("restricted loss interval outside its horizon")
    return low, high


def freshness_bounds(
    historical: list[dict], current: list[dict], losses: dict[str, tuple[float, float]], horizon_s: float,
) -> tuple[float, float]:
    h, c = checked_choice(historical), checked_choice(current)
    intervals = {key: checked_interval(losses[key], horizon_s) for key in h | c}
    shared = h & c

    def peak(keys, side):
        return max((intervals[key][side] for key in keys), default=0.0)

    common = (peak(shared, 0), peak(shared, 1))
    left = (peak(h - c, 0), peak(h - c, 1))
    right = (peak(c - h, 0), peak(c - h, 1))
    # At fixed exclusive maxima the difference is monotone in the common maximum.
    return min(max(left[0], s) - max(right[1], s) for s in common), max(
        max(left[1], s) - max(right[0], s) for s in common
    )


def selected_interaction(environments: dict[str, dict], horizon_s: float) -> tuple[float, float]:
    def bound(env, primitive):
        row = environments[env]
        return freshness_bounds(row[f"H-{primitive}"], row[f"C-{primitive}"], row["losses"], horizon_s)

    contrasts = [(bound("U", p), bound("R", p)) for p in ("A", "T")]
    return mean(u[0] - r[1] for u, r in contrasts), mean(u[1] - r[0] for u, r in contrasts)


def verify_complete_interaction(environments: dict[str, dict], regret_contrast_s: float, horizon_s: float) -> float:
    low, high = selected_interaction(environments, horizon_s)
    if low != high or abs(low - number(regret_contrast_s)) > 1e-9:
        raise ValueError("selected-loss and complete-oracle regret contrasts disagree")
    return low
