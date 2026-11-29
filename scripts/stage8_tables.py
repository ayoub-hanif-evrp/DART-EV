"""Render six numerical tables and common CSV sources from Stage 8 records."""

from __future__ import annotations

import csv
from datetime import datetime
from statistics import mean, median

from dart_ev.stage7.common import read, save
from dart_ev.stage8.inputs import OLD, OUT
from dart_ev.stage8.statistics import groups

TABLES = OUT / "tables"
DATA = OUT / "figure_data"


def write_csv(path, rows):
    fields = list(dict.fromkeys(key for row in rows for key in row))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def cell(value):
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value).replace("|", "\\|")


def table(number, title, note, rows, panels=None):
    stem = f"T{number:02d}_{title}"
    write_csv(TABLES / f"{stem}.csv", rows)
    save(TABLES / f"{stem}.json", rows)
    result = [f"# {title.replace('_', ' ').title()}", "", "", note]
    shown = panels or [
        (None, rows, list(dict.fromkeys(key for row in rows for key in row)))
    ]
    for heading, records, fields in shown:
        if heading:
            result += ["", f"## {heading}"]
        result += [
            "",
            "| " + " | ".join(fields) + " |",
            "| " + " | ".join("---" for _ in fields) + " |",
        ]
        result.extend(
            "| " + " | ".join(cell(row.get(key)) for key in fields) + " |"
            for row in records
        )
    (TABLES / f"{stem}.md").write_text(
        "\n".join(result) + "\n", encoding="utf-8", newline="\n"
    )


def design(lock, gate, analysis):
    development = read(OUT / "development_inputs.json")
    fresh = analysis["fresh"]
    plans = [
        {
            "Stage": "Training",
            "Draws": len(development["training_draws"]),
            "Arms": "R/U1",
            "Predicted routes/arm": 16,
            "Probe records": sum(read(OLD / "training.json")["counts"].values()),
        },
        {
            "Stage": "Validation",
            "Draws": len(development["validation_draws"]),
            "Arms": "R/U1",
            "Predicted routes/arm": 16,
            "Probe records": sum(read(OLD / "validation.json")["counts"].values()),
            "Gate": "GO" if gate["go"] else "NO-GO",
        },
        {
            "Stage": "Stage 7 exposed retrospective",
            "Draws": read(OUT / "stage7_recomputed.json")["draws"],
            "Arms": "R/U2",
            "Predicted routes/arm": 24,
            "Probe records": read(OUT / "stage7_recomputed.json")["rows"],
        },
    ]
    if fresh is not None:
        routes = read(OUT / "fresh_outcomes.json")
        clocks = [
            (
                datetime.fromisoformat(r["started_utc"]),
                datetime.fromisoformat(r["ended_utc"]),
            )
            for r in routes
            if r["started_utc"] and r["ended_utc"]
        ]
        plans.append(
            {
                "Stage": "Stage 8 fresh",
                "Draws": len(lock["draws"]),
                "Arms": "U2",
                "Predicted routes/arm": 24,
                "Probe records": len(lock["plan"]),
                "No-probe controls": len(lock["draws"]) * 2,
                "Valid": fresh["counts"].get("valid", 0),
                "Censored": fresh["counts"].get("censored", 0),
                "Invalid": fresh["counts"].get("invalid", 0),
                "Missing": fresh["counts"].get("missing", 0),
                "Run coverage (%)": fresh["coverage"]["runs"] * 100,
                "Complete menu coverage (%)": fresh["coverage"]["menus"] * 100,
                "First to last probe (s)": (
                    max(b for _, b in clocks) - min(a for a, _ in clocks)
                ).total_seconds(),
                "Median probe runtime (s)": median(
                    (b - a).total_seconds() for a, b in clocks
                ),
                "Verdict": analysis["verdict"],
            }
        )
    plans.extend(
        {"Stage": name, "Gate": passed} for name, passed in gate["gates"].items()
    )
    table(
        1,
        "design_and_gate",
        "The unit is the independent demand/behavior draw. All earlier cohorts reuse frozen "
        "Stage 7 records. See development_precision.csv for both permitted allocations and measured runtime projections.",
        plans,
    )


def critical(analysis):
    data = read(OUT / "critical_soc.json")
    for filename, field in (
        ("critical_soc_curves", "curves"),
        ("critical_soc_site_thresholds", "thresholds"),
        ("critical_soc_draw_areas", "draw_areas"),
        ("critical_soc_errors", "prediction_errors"),
        ("critical_soc_route_flips", "route_flips"),
    ):
        write_csv(DATA / f"{filename}.csv", data[field])
    integrated = []
    for row in analysis["area"]:
        for label, value in row["estimates"].items():
            integrated.append(
                {
                    "Panel": "Stage 7 exposed",
                    "Comparison": label,
                    "Distinct sites": row["sites"],
                    "Draws": row["draws"],
                    "Area or contrast (%)": value["mean"],
                    "Paired or marginal 95 low": value["lo"],
                    "Paired or marginal 95 high": value["hi"],
                }
            )
    predictors = []
    for (arm, name), rows in sorted(
        groups(data["prediction_errors"], lambda r: (r["arm"], r["model"])).items()
    ):
        draws = groups(rows, lambda r: r["draw"])
        predictors.append(
            {
                "Panel": "Stage 7 exposed",
                "Arm": arm,
                "Energy predictor": name,
                "Valid routes": len(rows),
                "Draws": len(draws),
                **{
                    key: mean(mean(r[key] for r in block) for block in draws.values())
                    for key in (
                        "mae_pp",
                        "bias_pp",
                        "false_feasible",
                        "false_infeasible",
                    )
                },
            }
        )
    write_csv(DATA / "critical_soc_predictors.csv", predictors)
    table(
        2,
        "critical_soc",
        "Areas use the declared 6–15% SOC interval. lo/hi encode identification bounds from unknown outcomes. "
        "diff is U2 minus R. Energy errors are equal-draw means, with prediction MAE/bias in SOC percentage points and "
        "false feasibility/infeasibility as percentages of that interval. These results are descriptive.",
        [*integrated, *predictors],
        panels=[
            ("Exact integrated accessibility", integrated, list(integrated[0])),
            ("Prediction threshold errors", predictors, list(predictors[0])),
        ],
    )


def validation(lock, gate):
    chosen = lock["chosen"]
    selected = {r["selection"] for r in gate["families"].values()}
    rows = []
    for name, metrics in sorted(gate["operating_points"].items()):
        spec = gate["methods"][name]
        rows.append(
            {
                "Method": name,
                "Family": spec["family"],
                "Margin (Wh)": spec.get("margin_wh"),
                "Role": "locked policy"
                if name == chosen
                else "locked D"
                if name == lock["reference"]
                else "family operating point"
                if name in selected
                else "registered",
                "Requests": metrics["n"],
                "Safe": metrics["safe"],
                "Breaches": metrics["violations"],
                "Abstentions": metrics["abstentions"],
                "Safe lower (%)": metrics["S_lo"],
                "Breach upper (%)": metrics["V_hi"],
                "Acceptance (%)": 100 - metrics["A"],
                "ΔS lower (pp)": metrics["dS_conservative_pp"],
                "ΔV lower (pp)": metrics["dV_conservative_pp"],
                "Admissible": metrics["qualified"],
            }
        )
    write_csv(DATA / "validation_frontier.csv", rows)
    details = read(OUT / "validation_decisions.json")
    write_csv(DATA / "validation_menu_detail.csv", details)
    table(
        3,
        "validation_operating_points",
        "R/U1 development only, with 192 primary requests per operating point. "
        "Reference D is selected from all four fixed distance estimators. The detailed CSV includes all draws, arms, "
        "origins, charge levels and operating points.",
        rows,
    )


def outcomes(analysis, lock):
    panels = [analysis["retro"]]
    if analysis["fresh"]:
        panels.insert(0, analysis["fresh"])
    rows, paired, robust = [], [], []
    for panel in panels:
        scope = panel["rates"][0]["scope"]
        counterpart = panel["comparisons"]
        for r in panel["rates"]:
            rows.append(
                r
                | {
                    "verdict": analysis["verdict"]
                    if scope == "fresh U2"
                    else "exposed descriptive"
                }
            )
        for method, summary in counterpart.items():
            item = {
                "scope": scope,
                "comparator": method,
                "candidate": lock["chosen"],
                "draws": summary["n"],
                "changed_pct": 100 * summary["change_share"],
                "recovered_pct": 100 * summary["recovered_share"],
                "chosen_breach_bootstrap": summary["chosen_breach_bootstrap_bounds"],
                "chosen_breach_valid_resamples": summary[
                    "chosen_breach_defined_replicates"
                ],
            }
            for estimand in ("dS", "dV", "dLoss"):
                low, high = summary[f"{estimand}_lo"], summary[f"{estimand}_hi"]
                item |= {
                    f"{estimand}_lower": low["mean"],
                    f"{estimand}_upper": high["mean"],
                    f"{estimand}_t95_lo": low["lo"],
                    f"{estimand}_t95_hi": high["hi"],
                    f"{estimand}_one_sided_lo": low["one_sided_lo"],
                    f"{estimand}_bootstrap_lo": low["bootstrap"][0],
                    f"{estimand}_bootstrap_hi": high["bootstrap"][1],
                    f"{estimand}_stratified_lo": low["stratified"][0],
                    f"{estimand}_stratified_hi": high["stratified"][1],
                }
            paired.append(item)
        for r in panel["robustness"]:
            robust.append(
                {
                    key: value
                    for key, value in r.items()
                    if key not in ("dS", "dV", "dS_hi", "dV_hi")
                }
                | {
                    f"{metric}_identified_hi": r[f"{metric}_hi"]
                    for metric in ("dS", "dV")
                }
                | {
                    f"{metric}_{key}": v
                    for metric in ("dS", "dV")
                    for key, v in r[metric].items()
                }
            )
    for filename, value in (
        ("policy_absolute", rows),
        ("policy_paired", paired),
        ("policy_robustness", robust),
    ):
        write_csv(DATA / f"{filename}.csv", value)
    main = [r for r in rows if r["arm"] == "U2"]
    head_to_head = [
        r
        for r in paired
        if r["comparator"]
        in (
            lock["reference"],
            lock["best_tuned_distance"],
            "distance-global-0",
            "historical-point",
            "HT-distance",
        )
    ]
    paired_cols = (
        "scope",
        "comparator",
        "candidate",
        "draws",
        "dS_lower",
        "dS_upper",
        "dS_t95_lo",
        "dS_t95_hi",
        "dS_one_sided_lo",
        "dV_lower",
        "dV_upper",
        "dV_t95_lo",
        "dV_t95_hi",
        "dV_one_sided_lo",
        "chosen_breach_bootstrap",
    )
    table(
        4,
        "locked_policy_outcomes",
        "S is verified safe, V is reserve breach, A is abstention. Lower and upper values "
        "show outcome bounds. Conditional rates use the known selected denominator and also bound all selected routes. "
        "The paired CSV supplies all t and bootstrap quantiles. The mechanism-only verdict is distinct from an equivalence claim.",
        [*main, *head_to_head],
        panels=[
            (
                "Absolute outcomes",
                main,
                (
                    "scope",
                    "method",
                    "n",
                    "safe",
                    "violations",
                    "abstentions",
                    "censored",
                    "safe_unknown",
                    "reserve_unknown",
                    "chosen_known",
                    "V_chosen_known",
                    "V_chosen_lo",
                    "V_chosen_hi",
                    "safe_time_s",
                    "loss_lo_s",
                    "loss_hi_s",
                ),
            ),
            ("Primary and strongest comparator contrasts", head_to_head, paired_cols),
        ],
    )
    table(
        5,
        "robustness_and_ablations",
        "ΔS is policy minus comparator. ΔV and ΔLoss are comparator minus policy. "
        "Conditional comparisons use the matched known reachable menus. All subgroup intervals are exploratory and unadjusted.",
        [*paired, *robust],
        panels=[
            (
                "Policy comparisons and ablations",
                paired,
                (
                    *paired_cols,
                    "dLoss_lower",
                    "dLoss_upper",
                    "changed_pct",
                    "recovered_pct",
                ),
            ),
            (
                "Within-cohort sensitivity",
                robust,
                (
                    "scope",
                    "arm",
                    "group",
                    "draws",
                    "menus",
                    "dS_mean",
                    "dS_identified_hi",
                    "dS_hi",
                    "dS_lo",
                    "dV_mean",
                    "dV_identified_hi",
                    "dV_hi",
                    "dV_lo",
                ),
            ),
        ],
    )
    rows = read(
        OUT / ("fresh_decisions.json" if analysis["fresh"] else "retro_decisions.json")
    )
    write_csv(
        DATA / "policy_shortfalls.csv",
        [
            {
                "draw": r["draw"],
                "origin": r["origin"],
                "soc": r["soc"],
                "method": r["policy"],
                "shortfall_wh": r["shortfall_wh"],
            }
            for r in rows
            if r["arm"] == "U2"
            and r["soc"] in lock["settings"]["soc_band"]
            and r["reserve_violation"] is True
        ],
    )


def reproducibility(lock):
    raw = read(OUT / "archive.json") if (OUT / "archive.json").exists() else {}
    proof = read(OUT / "audit.json") if (OUT / "audit.json").exists() else {}
    clean = (
        read(OUT / "reproduction.json") if (OUT / "reproduction.json").exists() else {}
    )
    suite = read(OUT / "unit_suite.json")["counts"]
    seed_check = read(OUT / "prior_seed_audit.json")
    extra = (
        read(OUT / "audit_statistics.json")
        if (OUT / "audit_statistics.json").exists()
        else {}
    )
    rows = [
        {
            "Check": "Stage 7 inherited file verification",
            "Result": read(OUT / "preservation_before.json")["records"],
        },
        {"Check": "Stage 7 lock file SHA-256", "Result": lock["stage7"]["lock.json"]},
        {"Check": "Pinned SUMO binary SHA-256", "Result": lock["binary_sha256"]},
        {"Check": "Stage 8 policy lock", "Result": lock["lock_id"]},
        {"Check": "Raw archive members verified", "Result": raw.get("members")},
        {"Check": "Raw archive SHA-256", "Result": raw.get("sha256")},
        {"Check": "Independent audit status", "Result": proof.get("status")},
        {
            "Check": "Independent audit decision rows",
            "Result": sum(n for k, n in proof.items() if k.endswith("_decisions")),
        },
        {"Check": "Clean reproduction status", "Result": clean.get("status")},
        {"Check": "Clean byte-level comparisons", "Result": clean.get("files")},
        {
            "Check": "Independent loss and conditional-breach verdict",
            "Result": extra.get("status"),
        },
        {
            "Check": "Prior seed registries and engineering records",
            "Result": seed_check["files_scanned"],
        },
        {"Check": "Regression suite passed", "Result": suite["passed"]},
        {"Check": "Legacy opt-in suite skips", "Result": suite["skipped"]},
        {
            "Check": "Figure/table inventory",
            "Result": "Six 320 DPI PNG/PDF pairs, six Markdown/CSV/JSON triples",
        },
        {
            "Check": "Inference scope",
            "Result": "One existing U2 family, fixed menus, synthetic endpoint proxies and 12 fresh draws",
        },
    ]
    table(
        6,
        "reproducibility",
        "Inputs and technical fixes are indexed. Raw files are retained locally. The convention "
        "distinguishes planned and observed artifacts.",
        rows,
    )


def main():
    lock, gate, analysis = (
        read(OUT / name)
        for name in ("lock.json", "development_gate.json", "analysis.json")
    )
    design(lock, gate, analysis)
    critical(analysis)
    validation(lock, gate)
    outcomes(analysis, lock)
    reproducibility(lock)
    print("Wrote six Stage 8 Markdown/CSV/JSON tables", flush=True)


if __name__ == "__main__":
    main()
