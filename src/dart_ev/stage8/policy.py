"""Finite route menus and physical evaluation for Stage 8."""

from __future__ import annotations

from collections import defaultdict

from dart_ev.stage7.common import require
from dart_ev.stage7.decision import metrics_from_choice, scores
from dart_ev.stage8.calibration import correction, guard
from dart_ev.stage8.inputs import indexed

DISTANCE_FIXED = ("HT-distance", "CT-distance", "HA-distance", "H-TD-distance")
LEGACY = (
    "fixed-risk",
    "historical-risk",
    "history-empirical",
    "proposed",
    "shuffled-pairs",
)


def registry(settings):
    rules = {}

    def add(
        name,
        time,
        energy="E-HT",
        adjustment="raw",
        k=None,
        margin=0,
        complexity=0,
        family="fixed",
    ):
        rules[name] = {
            "time": time,
            "energy": energy,
            "adjustment": adjustment,
            "k": k,
            "margin_wh": margin,
            "complexity": complexity,
            "family": family,
        }

    for name in (*DISTANCE_FIXED, "entry-distance"):
        add(
            name,
            "H+C-entry" if name == "entry-distance" else name.removesuffix("-distance"),
            "E-D",
        )
    add("historical-point", "H-TD", family="point")
    add("entry-point", "H+C-entry", "E-entry")
    for name in LEGACY:
        rules[name] = {"family": "legacy", "complexity": 3}
    for margin in settings["margins_wh"]:
        for label, energy, mode, level in (
            ("distance-margin", "E-D", "raw", 1),
            ("distance-global", "E-D", "global", 2),
            ("crm-global", "E-HT", "global", 1),
        ):
            add(
                f"{label}-{margin}",
                "H-TD",
                energy,
                mode,
                margin=margin,
                complexity=level,
                family=label,
            )
        for k in settings["shrinkage_draws"]:
            add(
                f"crm-k{k}-{margin}",
                "H-TD",
                adjustment="adaptive",
                k=k,
                margin=margin,
                complexity=2,
                family=f"crm-k{k}",
            )
    return rules


def issue(
    forecasts, routes, rules, corrections, fitted, grid, settings, vehicle, horizon
):
    mapping = {r["route"]: r for r in routes}
    grouped = defaultdict(list)
    for pair, forecast in forecasts.items():
        grouped[pair[0], pair[1], mapping[pair[2]]["origin"]].append(forecast)
    result = []
    for (draw, arm, origin), menu in sorted(grouped.items()):
        for name, rule in sorted(rules.items()):
            historic = rule["family"] == "legacy"
            if not historic:
                ranked = sorted(
                    (
                        r["times"][rule["time"]],
                        r["route"],
                        guard(
                            r["energy_wh"][rule["energy"]],
                            correction(
                                corrections.get(rule["energy"], {}),
                                r["route"],
                                rule["adjustment"],
                                rule["k"],
                                settings["minimum_donors"],
                            ),
                            rule["margin_wh"],
                        ),
                    )
                    for r in menu
                )
            for soc in grid:
                budget = vehicle["capacity_wh"] * (soc - vehicle["reserve_soc"])
                if historic:
                    legacy_costs = [
                        (scores(name, r, fitted, budget, horizon, 0.10), r["route"])
                        for r in menu
                    ]
                    chosen = [
                        r
                        for _, r in sorted(
                            (round(result[0], 10), route)
                            for result, route in legacy_costs
                            if result[2]
                        )
                    ]
                else:
                    chosen = [r for _, r, need in ranked if need <= budget]
                first = chosen[0] if chosen else None
                second = next(
                    (
                        r
                        for r in chosen[1:]
                        if mapping[r]["site"] != mapping[first]["site"]
                    ),
                    None,
                )
                result.append(
                    {
                        "draw": draw,
                        "arm": arm,
                        "origin": origin,
                        "soc": soc,
                        "policy": name,
                        "route": first,
                        "second": second,
                        "eligible_routes": len(chosen),
                    }
                )
    return result


def adjudicate(choices, labels, planned, geometry, vehicle, horizon):
    truth = indexed(labels, planned)
    require(
        all(r["status"] in {"valid", "invalid", "missing", "censored"} for r in labels),
        "unregistered outcome status",
    )
    by_route = {r["route"]: r for r in geometry["routes"]}
    menus = defaultdict(list)
    for row_key in truth:
        menus[row_key[:2] + (by_route[row_key[2]]["origin"],)].append(row_key)
    oracle = {}
    result = []
    for decision in choices:
        draw, arm, origin, soc = (decision[k] for k in ("draw", "arm", "origin", "soc"))
        ident = draw, arm, origin, soc
        budget = vehicle["capacity_wh"] * (soc - vehicle["reserve_soc"])
        if ident not in oracle:
            options = [
                (entry, metrics_from_choice(entry, truth[entry], budget, horizon))
                for entry in menus[ident[:3]]
            ]
            safe = [
                (o["safe_time_s"], entry[2])
                for entry, o in options
                if o["safe_arrival"] is True
            ]
            complete = all(o["safe_arrival"] is not None for _, o in options)
            oracle[ident] = {
                "oracle_route": min(safe)[1] if safe else None,
                "reachable": bool(safe),
                "complete": complete,
                "known_sites": len({by_route[r]["site"] for _, r in safe}),
            }
        if decision["policy"] == "oracle-known":
            decision = decision | {"route": oracle[ident]["oracle_route"]}
        first, second = (decision[k] for k in ("route", "second"))
        chosen = truth[draw, arm, first] if first else None
        observed = metrics_from_choice(first, chosen, budget, horizon)
        backup = metrics_from_choice(
            second, truth[draw, arm, second] if second else None, budget, horizon
        )
        shortfall = (
            max(0.0, chosen["physical"]["peak_wh"] - budget)
            if chosen and chosen["status"] == "valid"
            else None
        )
        result.append(
            decision
            | observed
            | oracle[ident]
            | {"second_safe": backup["safe_arrival"], "shortfall_wh": shortfall}
        )
    require(
        len({(r["draw"], r["arm"], r["origin"], r["soc"], r["policy"]) for r in result})
        == len(result),
        "duplicate outcome decision identity",
    )
    return result


def with_oracle(choices):
    menus = sorted({(r["draw"], r["arm"], r["origin"], r["soc"]) for r in choices})
    return choices + [
        {
            "draw": d,
            "arm": a,
            "origin": o,
            "soc": s,
            "policy": "oracle-known",
            "route": None,
            "second": None,
            "eligible_routes": None,
        }
        for d, a, o, s in menus
    ]
