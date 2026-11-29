"""Generate the final technical decision and evidence navigation."""

from __future__ import annotations

from dart_ev.stage7.common import read, require
from dart_ev.stage8.inputs import OUT, REPORTS


def interval(result):
    return f"[{result['lo']:+.2f}, {result['hi']:+.2f}]"


def generate():
    lock, gate, analysis, verified, repro = (
        read(OUT / name)
        for name in (
            "lock.json",
            "development_gate.json",
            "analysis.json",
            "audit.json",
            "reproduction.json",
        )
    )
    require(
        verified["status"] == repro["status"] == "PASS",
        "the release needs independent audit and reproduction",
    )
    chosen, baseline = lock["chosen"], lock["reference"]
    method = lock["methods"][chosen]
    development = gate["compared"][baseline]
    fresh = analysis["fresh"]
    corrections = read(OUT / "corrections.json")
    lines = [
        "# Stage 8 final scientific decision",
        "",
        f"**{analysis['verdict']}**",
        "",
        (
            f"The development gate was **{'GO' if gate['go'] else 'NO-GO'}** for `{chosen}` against `{baseline}`. "
            f"The operating point uses {method['time']} time, {method['energy']} energy, "
            f"{'no learned' if method['adjustment'] == 'raw' else method['adjustment']} correction "
            f"and {method['margin_wh']} Wh added margin. "
            f"Development paired effects were {development['dS_lo']['mean']:+.2f} pp safe access and "
            f"{development['dV_lo']['mean']:+.2f} pp reserve breaches avoided. "
            "The original point policy qualified as a fallback. All registered positive-margin or residual-corrected "
            "historical CRM operating points missed the joint development gate."
        ),
        "",
        (
            f"The signed equal-draw corrections estimated from {corrections['E-HT']['donor_draws']} "
            f"training draws were {corrections['E-HT']['global_wh']:+.2f} Wh for historical peak energy "
            f"and {corrections['E-D']['global_wh']:+.2f} Wh for distance. "
            "The two previously held-out origins use the global value for adaptive policies."
        ),
        "",
    ]
    if fresh:
        contrast = fresh["comparisons"][baseline]
        a, b = (
            next(x for x in fresh["rates"] if x["method"] == name)
            for name in (chosen, baseline)
        )
        s, v = (contrast[key] for key in ("dS_lo", "dV_lo"))
        lines += [
            "## Fresh U2 comparison",
            "",
            (
                f"On the fixed 8%, 10%, 12% SOC band, the conservative paired safe-access difference was "
                f"**{s['mean']:+.2f} pp** with two-sided 95% t interval {interval(s)} and "
                f"one-sided lower limit {s['one_sided_lo']:+.2f} pp. The paired reserve breach reduction was "
                f"**{v['mean']:+.2f} pp** with t interval {interval(v)} and one-sided lower limit {v['one_sided_lo']:+.2f} pp. "
                f"The identification intervals were [{s['mean']:+.2f}, {contrast['dS_hi']['mean']:+.2f}] pp and "
                f"[{v['mean']:+.2f}, {contrast['dV_hi']['mean']:+.2f}] pp, respectively."
            ),
            "",
            (
                f"Across {a['n']} requests per policy and {contrast['n']} independent draws, {baseline} produced "
                f"{b['safe']} verified safe arrivals, {b['violations']} breaches and {b['abstentions']} abstentions. "
                f"{chosen} produced {a['safe']} verified safe arrivals, {a['violations']} breaches and {a['abstentions']} "
                f"abstentions. Unknown safe status affected {b['safe_unknown']} and {a['safe_unknown']} requests, respectively. "
                f"The upper mean capped losses were {b['loss_hi_s']:.2f} and {a['loss_hi_s']:.2f} s."
            ),
            "",
        ]
        chosen_breach = contrast["chosen_breach_bootstrap_bounds"]
        if chosen_breach:
            lines += [
                (
                    f"The bootstrap envelope for avoided reserve breaches per chosen route was "
                    f"[{chosen_breach[0]:+.2f}, {chosen_breach[1]:+.2f}] pp. "
                    f"The known selected denominators were {b['chosen_known']} for {baseline} and "
                    f"{a['chosen_known']} for {chosen}."
                ),
                "",
            ]
        lines += [
            "### Strong comparator checks",
            "",
            "Effects refer to the same fresh primary menus.",
            "",
        ]
        for name in dict.fromkeys(
            (
                "HT-distance",
                "historical-point",
                "distance-global-0",
                lock["best_tuned_distance"],
            )
        ):
            result = fresh["comparisons"].get(name)
            if result is None:
                continue
            x, y = result["dS_lo"], result["dV_lo"]
            lines += [
                (
                    f"- **{name}**. Safe access {x['mean']:+.2f} pp {interval(x)} and "
                    f"breaches avoided {y['mean']:+.2f} pp {interval(y)}. "
                    f"First-route choice or abstention differed in {100 * result['change_share']:.2f}% of menus."
                )
            ]
        lines += [""]
        criteria = fresh["criteria"]
        checks = {
            **{k: value for k, value in criteria.items() if k != "safe_noninferiority"},
            "safe noninferiority at 5 pp": criteria["safe_noninferiority"]["5"],
        }
        failed = [key.replace("_", " ") for key, passed in checks.items() if not passed]
        lines += [
            (
                "Every fresh primary criterion passed."
                if not failed
                else "The joint primary criterion did not pass. Failed checks were "
                + ", ".join(failed)
                + "."
            ),
            "",
            (
                f"Run coverage was {100 * fresh['coverage']['runs']:.2f}% and complete-menu coverage was "
                f"{100 * fresh['coverage']['menus']:.2f}%. "
                f"{len(lock['plan'])} probe assignments and {2 * len(lock['draws'])} no-probe controls "
                f"used six workers. The archived run ledger preserves all statuses and bounded technical attempts. "
                f"Forecast issue to final probe completion took about {fresh['probe_wall_seconds'] / 60:.1f} minutes."
            ),
            "",
            (
                "Comparisons with HT-distance, historical point, the separately calibrated distance family and "
                "the historical CRM families use those same requests and locked operating points. "
                "Paired intervals and subgroup sensitivities are available for each. The inference covers new "
                "synthetic demand draws within the same U2 geometry and fixed route menu."
            ),
            (
                "[Primary table](../../results/stage8/tables/T04_locked_policy_outcomes.md) · "
                "[Robustness and ablations](../../results/stage8/tables/T05_robustness_and_ablations.md)"
            ),
            "",
        ]
        if (
            criteria["safe_noninferiority"]["5"]
            and not criteria["safe_noninferiority"]["2.5"]
        ):
            lines += [
                (
                    "Safe-access support was specific to the registered 5 pp tolerance. The 2.5 pp and "
                    "zero-loss sensitivity margins did not pass."
                ),
                "",
            ]
        ranking = fresh["comparisons"].get("selected-ranking-ablation")
        if ranking and ranking["change_share"] == 0:
            lines += [
                (
                    "Using H-TD to rank routes with the selected policy's same energy predictions and feasibility rule "
                    "gave identical first choices and abstentions. The result supplies no evidence of an entry-time "
                    "ranking advantage on these menus."
                ),
                "",
            ]
        if (
            analysis["verdict"] == "SUPPORTED_SELECTIVE_POLICY"
            and method["adjustment"] == "raw"
        ):
            lines += [
                (
                    "The supported operating point is the original zero-margin point policy. The paired historical "
                    "energy and corrected distance benchmarks above delimit the claim. The result establishes the "
                    "registered safety/access trade-off against distance-only routing at D's operating point."
                ),
                "",
            ]
    facts = read(OUT / "stage7_recomputed.json")
    a, b = analysis["area"]
    lines += [
        "## Exposed Stage 7 physical diagnostic",
        "",
        (
            f"Across {facts['matched_valid']} valid matched R/U2 route–draw pairs, {facts['deduplicated_flips']} "
            f"distinct pairs changed reserve feasibility at a primary SOC value. {facts['direct_flips']} were on "
            f"corridor paths spanning {facts['direct_draws']} draws and {facts['direct_origins']} origins. "
            "Indirect changes are descriptive. The analytical U2-minus-R area bounds over the 6–15% SOC interval "
            f"were [{a['estimates']['diff_lo']['mean']:+.3f}, {a['estimates']['diff_hi']['mean']:+.3f}] pp for "
            f"one site and [{b['estimates']['diff_lo']['mean']:+.3f}, {b['estimates']['diff_hi']['mean']:+.3f}] pp "
            "for two sites. These intervals describe outcome identification. Sampling intervals are reported separately."
        ),
        "",
        (
            "Stage 7 outcomes had already motivated method development. They support retrospective diagnostics only. "
            "The fixed synthetic network, two demand templates, one request time, 5% reserve and three site proxies "
            "define the estimand. Calibration and physical verification are conditional on the simulator."
        ),
        "",
        (
            "[Continuous SOC results](../../results/stage8/tables/T02_critical_soc.md) · "
            "[Figure index](FIGURE_INDEX.md) · [Independent audit](AUDIT.md)"
        ),
        "",
    ]
    (REPORTS / "FINAL_DECISION.md").write_text(
        "\n".join(lines), encoding="utf-8", newline="\n"
    )
    names = sorted((OUT / "tables").glob("T*.md"))
    links = [
        "# Stage 8 results index",
        "",
        (
            "[Final scientific decision](FINAL_DECISION.md) · "
            "[Development gate](DEVELOPMENT_GATE.md) · [Figures and plotted data](FIGURE_INDEX.md) · "
            "[Reproduction](REPRODUCIBILITY.md)"
        ),
        "",
        "## Generated tables",
        "",
    ]
    links.extend(
        f"- [{path.stem}](../../results/stage8/tables/{path.name}) · "
        f"[CSV](../../results/stage8/tables/{path.stem}.csv) · [JSON](../../results/stage8/tables/{path.stem}.json)"
        for path in names
    )
    links += [
        "",
        "## Numerical evidence",
        "",
        "- [Study lock](../../results/stage8/lock.json) and [pre-probe issue stamp](../../results/stage8/fresh_issue.json)",
        "- [Draw-level results](../../results/stage8/analysis.json) and [fresh route ledger](../../results/stage8/fresh_outcomes.json)",
        "- [Continuous thresholds and exact areas](../../results/stage8/critical_soc.json)",
        "- [Raw archive inventory](../../results/stage8/archive.json) and [compact checksums](../../results/stage8/evidence_index.json)",
        "- [Independent audit](../../results/stage8/audit.json) and [clean reproduction](../../results/stage8/reproduction.json)",
        "",
    ]
    (REPORTS / "RESULTS_INDEX.md").write_text(
        "\n".join(links), encoding="utf-8", newline="\n"
    )
    print(analysis["verdict"], flush=True)


if __name__ == "__main__":
    generate()
