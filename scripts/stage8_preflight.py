"""Verify inherited evidence and generate the measured gate and resource record."""

from __future__ import annotations

import csv
import subprocess
import sys

from dart_ev.stage7.common import ROOT, read, save
from dart_ev.stage8.inputs import OLD, OUT, REPORTS, config, preservation


def main():
    frozen = preservation()
    for key, args in (
        ("p5", ["scripts/stage5_1_p5_manifest.py", "--verify"]),
        ("p6", ["paper/stage5_1/build_tables.py", "--verify"]),
    ):
        frozen[key] = subprocess.check_output(
            [sys.executable, *args], cwd=ROOT, text=True
        ).strip()
    save(OUT / "preservation_before.json", frozen)
    gate = read(OUT / "development_gate.json")
    projection = read(OLD / "fitted.json")["allocation"]
    settings = config()
    precision = []
    for row in gate["precision"]:
        for arm in ("U1", "pooled"):
            precision.append(
                {
                    "draws": row["n"],
                    "source": arm,
                    "probes": row["probes"],
                    "controls": row["controls"],
                    "dS_sd_pp": row[arm]["dS_lo"]["validation_sd_pp"],
                    "dV_sd_pp": row[arm]["dV_lo"]["validation_sd_pp"],
                    "dS_half_width_pp": row[arm]["dS_lo"]["projected_half_width_pp"],
                    "dV_half_width_pp": row[arm]["dV_lo"]["projected_half_width_pp"],
                    "dS_lower_pp": row[arm]["dS_lo"]["projected_one_sided_lo_pp"],
                    "dV_lower_pp": row[arm]["dV_lo"]["projected_one_sided_lo_pp"],
                    "probe_p90_hours": row["probes"]
                    * projection["probe_p90_s"]
                    / settings["workers"]
                    / 3600,
                    "probe_p90_bytes": row["probes"] * projection["probe_p90_bytes"],
                    "adequate": row["adequate"],
                }
            )
    save(OUT / "development_precision.json", precision)
    with (OUT / "development_precision.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer = csv.DictWriter(
            stream, fieldnames=list(precision[0]), lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(precision)
    candidate, base = gate["chosen"], gate["reference"]
    rows = gate["operating_points"]
    ref = rows[candidate]
    details = [
        "# Stage 8 development gate",
        "",
        "This record was generated before fresh controls or probes.",
        "",
        (
            f"**{'GO' if gate['go'] else 'NO-GO'}**. The frozen selective policy is `{candidate}` and the "
            f"strongest fixed distance reference is `{base}`. The primary development cohort has {ref['n']} menus. "
            f"The conservative paired safe-access difference is {ref['dS_conservative_pp']:.3f} pp and the "
            f"breach reduction is {ref['dV_conservative_pp']:.3f} pp over eight draws."
        ),
        "",
        "| Method | Safe | Breaches | Abstentions | Conservative ΔS (pp) | Conservative ΔV (pp) | Admissible |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    show = list(
        dict.fromkeys(
            [
                base,
                candidate,
                *[row["selection"] for row in gate["families"].values()],
                "historical-point",
            ]
        )
    )
    for name in show:
        r = rows[name]
        details.append(
            f"| {name} | {r['safe']} | {r['violations']} | {r['abstentions']} | "
            f"{r['dS_conservative_pp']:.3f} | {r['dV_conservative_pp']:.3f} | {r['qualified']} |"
        )
    details += [
        "",
        (
            "None of the calibrated historical or calibrated distance margin variants qualified. "
            "The original entry-point fallback keeps its Stage 7 time and energy predictions with zero added margin. "
            "A GO for this fallback permits an empirical point-energy comparison. The calibrated-margin variants remain ablations."
        ),
        "",
        (
            "| Draws | Proxy | ΔS SD (pp) | ΔV SD (pp) | 95% half-width S (pp) | 95% half-width V (pp) | "
            "One-sided S lower (pp) | One-sided V lower (pp) | Probe p90 hours |"
        ),
        "|---:|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in precision:
        details.append(
            f"| {r['draws']} | {r['source']} | "
            + " | ".join(
                f"{r[k]:.3f}"
                for k in (
                    "dS_sd_pp",
                    "dV_sd_pp",
                    "dS_half_width_pp",
                    "dV_half_width_pp",
                    "dS_lower_pp",
                    "dV_lower_pp",
                    "probe_p90_hours",
                )
            )
            + " |"
        )
    details += [
        "",
        (
            f"The registered smallest adequate cohort is {gate['fresh_draws']} draws. "
            f"Planning used the Stage 7 measured p90 of {projection['probe_p90_s']:.2f} s per probe and "
            f"{projection['probe_p90_bytes']:,} bytes per probe at {settings['workers']} workers. The U1 and pooled "
            "precision estimates are planning proxies under a different disturbance and are sensitive to eight-draw variation."
        ),
        "",
        (
            "The pre-exposure implementation first omitted the existing entry-point fallback from the simple candidate "
            "selector. The correction applies the specified fallback and keeps the margins, thresholds, validation cases "
            "and forecasts unchanged. No fresh or exposed outcome rows entered the selector."
        ),
        "",
        (
            "[Full gate and operating points](../../results/stage8/development_gate.json) · "
            "[Precision data](../../results/stage8/development_precision.csv)"
        ),
        "",
    ]
    (REPORTS / "DEVELOPMENT_GATE.md").write_text(
        "\n".join(details), encoding="utf-8", newline="\n"
    )
    print(f"Verified {frozen['records']} Stage 7 files and P5/P6 release", flush=True)


if __name__ == "__main__":
    main()
