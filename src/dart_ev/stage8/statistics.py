"""Conservative paired inference across independent demand draws."""

from __future__ import annotations

from collections import defaultdict
from math import sqrt
from statistics import mean, stdev

import numpy as np
from scipy.stats import t

from dart_ev.stage7.common import require


def groups(rows, how):
    out = defaultdict(list)
    for row in rows:
        out[how(row)].append(row)
    return out


def summary(rows):
    planned = len(rows)
    picked = [r for r in rows if r["route"] is not None]
    safe = sum(r["safe_arrival"] is True for r in rows)
    breaches = sum(r["reserve_violation"] is True for r in rows)
    unknown_s = sum(r["safe_arrival"] is None for r in rows)
    unknown_v = sum(r["reserve_violation"] is None for r in picked)
    known = len(picked) - unknown_v
    times = [r["safe_time_s"] for r in placed_safe(rows)]
    adverse = [r["shortfall_wh"] for r in rows if r["reserve_violation"] is True]
    return {
        "n": planned,
        "safe": safe,
        "violations": breaches,
        "abstentions": planned - len(picked),
        "censored": sum(r["status"] == "censored" for r in rows),
        "safe_unknown": unknown_s,
        "reserve_unknown": unknown_v,
        "chosen": len(picked),
        "chosen_known": known,
        "S_lo": 100 * safe / planned,
        "S_hi": 100 * (safe + unknown_s) / planned,
        "V_lo": 100 * breaches / planned,
        "V_hi": 100 * (breaches + unknown_v) / planned,
        "A": 100 * (planned - len(picked)) / planned,
        "V_chosen_known": 100 * breaches / known if known else None,
        "V_chosen_lo": 100 * breaches / len(picked) if picked else None,
        "V_chosen_hi": 100 * (breaches + unknown_v) / len(picked) if picked else None,
        "loss_lo_s": mean(r["bounds"][0] for r in rows),
        "loss_hi_s": mean(r["bounds"][1] for r in rows),
        "safe_time_s": mean(times) if times else None,
        "shortfall_wh": mean(adverse) if adverse else None,
        "two_safe": sum(
            r["safe_arrival"] is True and r["second_safe"] is True for r in rows
        ),
        "complete": sum(r["complete"] for r in rows),
        "reachable": sum(r["reachable"] for r in rows),
    }


def placed_safe(rows):
    return (row for row in rows if row["safe_time_s"] is not None)


def limits(rows, *, alpha=0.95):
    location = mean(rows)
    spread = stdev(rows) if len(rows) > 1 else None
    if spread is None:
        return {
            "mean": location,
            "sd": None,
            "lo": None,
            "hi": None,
            "one_sided_lo": None,
        }
    se = spread / sqrt(len(rows))
    w = float(t.ppf((1 + alpha) / 2, len(rows) - 1)) * se
    return {
        "mean": location,
        "sd": spread,
        "lo": location - w,
        "hi": location + w,
        "one_sided_lo": location - float(t.ppf(alpha, len(rows) - 1)) * se,
    }


def rate_bounds(value):
    return int(value is True), int(value is not False)


def differences(rows, reference, candidate):
    menus = groups(
        (r for r in rows if r["policy"] in (reference, candidate)),
        lambda r: (r["draw"], r["arm"], r["origin"], r["soc"]),
    )
    output = defaultdict(list)
    for (draw, _, _, _), pair in menus.items():
        by_id = {r["policy"]: r for r in pair}
        require(
            set(by_id) == {reference, candidate} and len(pair) == len(by_id),
            "unpaired policy outcomes",
        )
        base, test = by_id[reference], by_id[candidate]
        row = {}
        for field, tag, a, b in (
            ("safe_arrival", "dS", test, base),
            ("reserve_violation", "dV", base, test),
            ("bounds", "dLoss", base, test),
        ):
            al, ah = a[field] if field == "bounds" else rate_bounds(a[field])
            bl, bh = b[field] if field == "bounds" else rate_bounds(b[field])
            factor = 1 if field == "bounds" else 100
            row[tag + "_lo"], row[tag + "_hi"] = (
                ((al - bh) * factor, (ah - bl) * factor)
                if base["route"] != test["route"]
                else (0, 0)
            )
        row["changed"] = base["route"] != test["route"]
        row["recovered"] = base["route"] is None and test["route"] is not None
        output[draw].append(row)
    return [
        {
            "draw": draw,
            "n": len(values),
            **{k: mean(r[k] for r in values) for k in values[0]},
        }
        for draw, values in sorted(output.items())
    ]


def sampled_draws(n, settings, strata=None):
    rng = np.random.default_rng(settings["bootstrap_seed"])
    size = settings["bootstrap_repetitions"]
    if strata is None:
        return rng.integers(0, n, size=(size, n))
    return np.concatenate(
        [rng.choice(indices, size=(size, len(indices))) for indices in strata], axis=1
    )


def compare(rows, reference, candidate, settings, archetypes, *, bootstrap=False):
    draws = differences(rows, reference, candidate)
    require(draws, "no matched draws")
    result = {
        "reference": reference,
        "candidate": candidate,
        "draws": draws,
        "n": len(draws),
    }
    strata = [
        [i for i, row in enumerate(draws) if archetypes[row["draw"]] == name]
        for name in sorted({archetypes[r["draw"]] for r in draws})
    ]
    for stat in ("dS", "dV", "dLoss"):
        for endpoint in ("lo", "hi"):
            name = f"{stat}_{endpoint}"
            values = [row[name] for row in draws]
            result[name] = limits(values)
            if bootstrap:
                numeric = np.asarray(values)
                for variant, block in (("bootstrap", None), ("stratified", strata)):
                    samples = numeric[sampled_draws(len(draws), settings, block)].mean(
                        axis=1
                    )
                    result[name][variant] = np.quantile(
                        samples, [0.025, 0.975]
                    ).tolist()
    result["change_share"] = mean(row["changed"] for row in draws)
    result["recovered_share"] = mean(row["recovered"] for row in draws)
    if bootstrap:
        paired = groups(rows, lambda r: (r["draw"], r["policy"]))
        endpoints = []
        for name in (reference, candidate):
            counts = [summary(paired[row["draw"], name]) for row in draws]
            endpoints.append(
                np.array(
                    [
                        [p["violations"], p["chosen"], p["reserve_unknown"]]
                        for p in counts
                    ]
                )
            )
        samples = sampled_draws(len(draws), settings)
        base, test = (series[samples].sum(axis=1) for series in endpoints)
        valid = (base[:, 1] > 0) & (test[:, 1] > 0)
        a, b = base[valid], test[valid]
        low = 100 * (a[:, 0] / a[:, 1] - (b[:, 0] + b[:, 2]) / b[:, 1])
        high = 100 * ((a[:, 0] + a[:, 2]) / a[:, 1] - b[:, 0] / b[:, 1])
        result["chosen_breach_bootstrap_bounds"] = (
            [float(np.quantile(low, 0.025)), float(np.quantile(high, 0.975))]
            if len(low)
            else None
        )
        result["chosen_breach_defined_replicates"] = len(low)
    return result
