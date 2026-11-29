"""Locked fresh and exposed-retrospective summaries."""

from __future__ import annotations

from collections import Counter

from dart_ev.stage7.common import read, require, save
from dart_ev.stage8.development import primary
from dart_ev.stage8.inputs import OLD, OUT
from dart_ev.stage8.seal import require_lock
from dart_ev.stage8.statistics import compare, groups, limits, summary


def compare_panel(rows, draws, lock, scope):
    config = lock["settings"]
    archetypes = {d["draw"]: d["archetype"] for d in draws}
    candidate = lock["chosen"]
    reference = lock["reference"]
    arms = sorted({r["arm"] for r in rows})
    full = primary(rows, config)
    breakdown = [
        {"scope": scope, "arm": arm, "method": method, **summary(block)}
        for (arm, method), block in sorted(
            groups(full, lambda r: (r["arm"], r["policy"])).items()
        )
    ]
    primary_panel = [r for r in full if r["arm"] == "U2"]
    hypotheses = {}
    for comparator in sorted(set(lock["methods"]) - {candidate}):
        paired = [r for r in primary_panel if r["policy"] in (comparator, candidate)]
        hypotheses[comparator] = compare(
            paired, comparator, candidate, config, archetypes, bootstrap=True
        )
    robust = []
    for arm in arms:
        all_soc = [
            r for r in rows if r["arm"] == arm and r["policy"] in (candidate, reference)
        ]
        band = primary(all_soc, config)
        definitions = {
            "primary band": band,
            "known oracle reachable": [r for r in band if r["reachable"]],
            "complete reachable menus": [
                r for r in band if r["reachable"] and r["complete"]
            ],
        }
        for origin, subset in groups(band, lambda r: r["origin"]).items():
            definitions[f"origin {origin}"] = subset
        for soc, subset in groups(all_soc, lambda r: r["soc"]).items():
            definitions[f"SOC {100 * soc:g}%"] = subset
        for kind, subset in groups(band, lambda r: archetypes[r["draw"]]).items():
            definitions[f"demand {kind}"] = subset
        for name, subset in definitions.items():
            if not subset:
                continue
            answer = compare(subset, reference, candidate, config, archetypes)
            robust.append(
                {
                    "scope": scope,
                    "arm": arm,
                    "group": name,
                    "draws": answer["n"],
                    "menus": len(subset) // 2,
                    "dS": answer["dS_lo"],
                    "dS_hi": answer["dS_hi"]["mean"],
                    "dV": answer["dV_lo"],
                    "dV_hi": answer["dV_hi"]["mean"],
                }
            )
    return {"rates": breakdown, "comparisons": hypotheses, "robustness": robust}


def summarize():
    lock = require_lock()
    settings = lock["settings"]
    old_draws = read(OLD / "lock.json")["test"]
    retro = compare_panel(
        read(OUT / "retro_decisions.json"), old_draws, lock, "exposed Stage 7"
    )
    data = read(OUT / "critical_soc.json")
    integrated = []
    for order in (1, 2):
        by_draw = [r for r in data["draw_areas"] if r["sites"] == order]
        stat = {
            key: limits([r[key] for r in by_draw])
            for key in ("R_lo", "R_hi", "U2_lo", "U2_hi", "diff_lo", "diff_hi")
        }
        integrated.append({"sites": order, "draws": len(by_draw), "estimates": stat})
    report = {
        "lock_id": lock["lock_id"],
        "retro": retro,
        "area": integrated,
        "fresh": None,
    }
    if lock["go"]:
        outcomes = read(OUT / "fresh_outcomes.json")
        rows = read(OUT / "fresh_decisions.json")
        tally = Counter(r["status"] for r in outcomes)
        fresh = compare_panel(rows, lock["draws"], lock, "fresh U2")
        effect = fresh["comparisons"][lock["reference"]]
        rates = next(r for r in fresh["rates"] if r["method"] == lock["chosen"])
        coverage = {
            "runs": (tally["valid"] + tally["censored"]) / len(lock["plan"]),
            "menus": rates["complete"] / rates["n"],
            "draws": len(
                {r["draw"] for r in outcomes if r["status"] in ("valid", "censored")}
            ),
        }
        enough = (
            coverage["runs"] >= 0.95
            and coverage["menus"] >= 0.9
            and coverage["draws"] == len(lock["draws"])
        )
        chosen_bounds = effect["chosen_breach_bootstrap_bounds"]
        chosen_ok = (
            chosen_bounds is not None
            and chosen_bounds[0] >= -settings["noninferiority_pp"]
        )
        risk_point = effect["dV_lo"]["mean"] >= settings["minimum_breach_reduction_pp"]
        risk_lower = effect["dV_lo"]["one_sided_lo"] > 0
        limits_by_margin = {
            str(m): effect["dS_lo"]["one_sided_lo"] > -m for m in (0, 2.5, 5)
        }
        success = (
            enough and chosen_ok and risk_point and risk_lower and limits_by_margin["5"]
        )
        fresh.update(
            {
                "coverage": coverage,
                "counts": dict(tally),
                "criteria": {
                    "enough": enough,
                    "conditional_breach": chosen_ok,
                    "point_breach": risk_point,
                    "breach_lower": risk_lower,
                    "safe_noninferiority": limits_by_margin,
                },
                "strong_breach_support": bool(
                    success
                    and effect["dV_lo"]["one_sided_lo"]
                    >= settings["minimum_breach_reduction_pp"]
                ),
            }
        )
        report["fresh"] = fresh
        report["verdict"] = (
            "SUPPORTED_SELECTIVE_POLICY"
            if success
            else "COMPLETE_MECHANISM_ONLY"
            if enough
            else "LIMITED_EVIDENCE"
        )
        elapsed = [r["ended_utc"] for r in outcomes if r["ended_utc"]]
        require(elapsed, "no recorded fresh simulator completion time")
        from datetime import datetime

        report["fresh"]["probe_wall_seconds"] = (
            datetime.fromisoformat(max(elapsed))
            - datetime.fromisoformat(read(OUT / "fresh_issue.json")["utc"])
        ).total_seconds()
    else:
        report["verdict"] = "COMPLETE_MECHANISM_ONLY"
    save(OUT / "analysis.json", report)
    print("Analyzed", report["verdict"], flush=True)
