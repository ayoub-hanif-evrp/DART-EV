"""The single registered Stage 8 development pass and its stopping decision."""

from __future__ import annotations

from math import sqrt

from scipy.stats import t

from dart_ev.stage7.common import ROOT, read, require, save
from dart_ev.stage8.calibration import fit_corrections, out_of_fold
from dart_ev.stage8.inputs import (
    DEV_ARMS,
    OLD,
    OUT,
    canonical_sha,
    config,
    plan_keys,
    validate_cohorts,
    validate_forecasts,
)
from dart_ev.stage8.policy import (
    DISTANCE_FIXED,
    adjudicate,
    issue,
    registry,
    with_oracle,
)
from dart_ev.stage8.statistics import compare, groups, summary

DEV_INPUTS = (
    "training.json",
    "validation.json",
    "validation_forecasts.json",
    "geometry-panel-v1.json",
    "history_bank.json",
    "fitted.json",
)


def primary(rows, settings):
    return [row for row in rows if row["soc"] in settings["soc_band"]]


def choose_gate(rows, rules, draws, settings):
    cohort = primary(rows, settings)
    lookup = groups(cohort, lambda r: r["policy"])
    summaries = {name: summary(block) for name, block in lookup.items()}
    archetypes = {row["draw"]: row["archetype"] for row in draws}

    def rank(name):
        values = summaries[name]
        return (
            -values["S_lo"],
            values["V_hi"],
            values["loss_hi_s"],
            rules[name]["complexity"],
            name,
        )

    baseline = min(DISTANCE_FIXED, key=rank)

    def performance(old, new, subset=None, *, bootstrap=False):
        if old == new:
            return None
        members = lookup[old] + lookup[new] if subset is None else subset
        return compare(members, old, new, settings, archetypes, bootstrap=bootstrap)

    metrics = {}
    for name in rules:
        effect = performance(baseline, name)
        safe, violation = (
            (effect["dS_lo"]["mean"], effect["dV_lo"]["mean"]) if effect else (0, 0)
        )
        metrics[name] = summaries[name] | {
            "dS_conservative_pp": safe,
            "dV_conservative_pp": violation,
            "qualified": safe >= -settings["noninferiority_pp"]
            and violation >= settings["minimum_breach_reduction_pp"],
        }
    families = {}
    for family in (
        "distance-margin",
        "distance-global",
        "crm-global",
        *[f"crm-k{k}" for k in settings["shrinkage_draws"]],
    ):
        members = [name for name, r in rules.items() if r["family"] == family]
        admissible = [name for name in members if metrics[name]["qualified"]]
        reducing = [
            name
            for name in members
            if metrics[name]["dV_conservative_pp"]
            >= settings["minimum_breach_reduction_pp"]
        ]
        winner = min(admissible or reducing or members, key=rank)
        families[family] = {"selection": winner, "qualified": bool(admissible)}
    distance_options = [
        families[name]["selection"] for name in ("distance-margin", "distance-global")
    ]
    best_distance = min(
        [name for name in distance_options if metrics[name]["qualified"]]
        or distance_options,
        key=rank,
    )
    simple = ["historical-point", "entry-point", families["crm-global"]["selection"]]
    adaptive = [families[f"crm-k{k}"]["selection"] for k in settings["shrinkage_draws"]]

    def useful(effect):
        if not effect or not effect["change_share"]:
            return False
        s, v = (effect[field]["mean"] for field in ("dS_lo", "dV_lo"))
        increment = settings["increment_pp"]
        return (s >= increment and v >= 0) or (s >= 0 and v >= increment)

    eligible_simple = [name for name in simple if metrics[name]["qualified"]]
    eligible_adapt = [
        name
        for name in adaptive
        if metrics[name]["qualified"]
        and all(useful(performance(old, name)) for old in simple)
    ]
    if eligible_adapt:
        chosen = min(eligible_adapt, key=rank)
    elif eligible_simple:
        chosen = min(
            eligible_simple, key=lambda name: (rules[name]["complexity"], rank(name))
        )
    else:
        options = simple + adaptive
        chosen = min(
            [
                n
                for n in options
                if metrics[n]["dV_conservative_pp"]
                >= settings["minimum_breach_reduction_pp"]
            ]
            or options,
            key=rank,
        )
    references = list(
        dict.fromkeys([baseline, best_distance, *distance_options, *simple])
    )
    effects = {name: performance(name, chosen, bootstrap=True) for name in references}
    matched = lookup[baseline] + lookup[chosen]
    strata = {}
    for arm in DEV_ARMS:
        arm_rows = [r for r in matched if r["arm"] == arm]
        strata[arm] = performance(baseline, chosen, arm_rows)
        for archetype in sorted(set(archetypes.values())):
            strata[f"{arm}/{archetype}"] = performance(
                baseline,
                chosen,
                [r for r in arm_rows if archetypes[r["draw"]] == archetype],
            )
    direction = sum(row["dV_lo"] >= 0 for row in effects[baseline]["draws"])
    no_collapse = all(
        value["dS_lo"]["mean"] >= -settings["max_stratum_safe_loss_pp"]
        and value["dV_lo"]["mean"] >= -settings["max_stratum_breach_increase_pp"]
        for value in strata.values()
    )
    precision = []
    for size in settings["fresh_draw_options"]:
        row = {"n": size, "probes": size * 24, "controls": size * 2}
        for scope, source in (("U1", strata["U1"]), ("pooled", effects[baseline])):
            row[scope] = {}
            for field in ("dS_lo", "dV_lo"):
                sample = source[field]
                factor = sample["sd"] / sqrt(size)
                row[scope][field] = {
                    "validation_mean_pp": sample["mean"],
                    "validation_sd_pp": sample["sd"],
                    "projected_half_width_pp": float(t.ppf(0.975, size - 1)) * factor,
                    "projected_one_sided_lo_pp": sample["mean"]
                    - float(t.ppf(0.95, size - 1)) * factor,
                }
        row["adequate"] = all(
            p["dS_lo"]["projected_one_sided_lo_pp"] > -settings["noninferiority_pp"]
            and p["dV_lo"]["projected_one_sided_lo_pp"] > 0
            and p["dV_lo"]["validation_mean_pp"]
            >= settings["minimum_breach_reduction_pp"]
            for p in (row["U1"], row["pooled"])
        )
        precision.append(row)
    useful_alternatives = {n: useful(effects[n]) for n in references if n != baseline}
    reason_flags = {
        "joint_development_targets": metrics[chosen]["qualified"],
        "changed_decisions": effects[baseline]["change_share"] > 0,
        "archetype_and_arm_guard": no_collapse,
        "directional_consistency": direction >= settings["minimum_direction_draws"],
        "useful_vs_validation_tuned_distance": any(
            effects[n]
            and effects[n]["change_share"]
            and (
                useful_alternatives[n]
                or (
                    effects[n]["dS_lo"]["mean"] >= -settings["noninferiority_pp"]
                    and effects[n]["dV_lo"]["mean"]
                    >= settings["minimum_breach_reduction_pp"]
                )
            )
            for n in distance_options
        ),
        "adequate_u1_precision_at_cap": any(item["adequate"] for item in precision),
    }
    go = all(reason_flags.values())
    frozen_rules = dict(rules)
    opposite = "H-TD" if rules[chosen]["time"] == "H+C-entry" else "H+C-entry"
    frozen_rules["selected-ranking-ablation"] = rules[chosen] | {
        "time": opposite,
        "family": "fixed-ablation",
    }
    frozen_rules["crm-entry-ranking-ablation"] = rules[
        families["crm-global"]["selection"]
    ] | {"time": "H+C-entry", "family": "fixed-ablation"}
    return {
        "go": go,
        "chosen": chosen,
        "reference": baseline,
        "best_tuned_distance": best_distance,
        "methods": frozen_rules,
        "operating_points": metrics,
        "families": families,
        "compared": effects,
        "strata": strata,
        "gates": reason_flags,
        "useful_alternatives": useful_alternatives,
        "adaptive_qualified_with_increment": eligible_adapt,
        "direction_draws": direction,
        "precision": precision,
        "fresh_draws": next((r["n"] for r in precision if r["adequate"]), 0)
        if go
        else 0,
    }


def develop():
    require(not (OUT / "lock.json").exists(), "development is already locked")
    settings = config()
    import yaml

    config7 = yaml.safe_load((ROOT / "configs/stage7.yaml").read_text(encoding="utf-8"))
    training, val, val_forecasts, geom, bank, fitted = (
        read(OLD / name) for name in DEV_INPUTS
    )
    validate_cohorts(training["draws"], val["draws"], bank)
    require(
        fitted["fit_draws"] == [d["draw"] for d in training["draws"]],
        "legacy fit lineage differs",
    )
    routes = [r for r in geom["routes"] if not r["heldout_origin"]]
    require(
        len(routes) == 16 and len(geom["routes"]) == 24 and len(geom["origins"]) == 6,
        "frozen menu differs",
    )
    planned = plan_keys(val["draws"], DEV_ARMS, routes)
    forecasts = validate_forecasts(val_forecasts, planned)
    residuals = out_of_fold(geom, routes, training, bank, fitted, config7)
    fit = fit_corrections(residuals)
    rules = registry(settings)
    vehicle, horizon = config7["vehicle"], config7["experiment"]["loss_horizon_s"]
    decisions = issue(
        forecasts,
        routes,
        rules,
        fit,
        fitted,
        config7["experiment"]["soc_grid"],
        settings,
        vehicle,
        horizon,
    )
    actual = adjudicate(
        with_oracle(decisions), val["labels"], planned, geom, vehicle, horizon
    )
    gate = choose_gate(actual, rules, val["draws"], settings)
    save(OUT / "oof_residuals.json", residuals)
    save(OUT / "corrections.json", fit)
    save(OUT / "validation_decisions.json", actual)
    save(OUT / "development_gate.json", gate)
    save(
        OUT / "development_inputs.json",
        {
            "files": {name: canonical_sha(OLD / name) for name in DEV_INPUTS},
            "training_draws": training["draws"],
            "validation_draws": val["draws"],
        },
    )
    d = gate["compared"][gate["reference"]]
    print(
        "GO" if gate["go"] else "NO-GO",
        gate["chosen"],
        "vs",
        gate["reference"],
        "dS/dV",
        d["dS_lo"]["mean"],
        d["dV_lo"]["mean"],
        gate["gates"],
        flush=True,
    )
