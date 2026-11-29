"""Render paper tables from the accepted P5 evidence and verify vector inputs."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
ROOT = PACKAGE.parents[1]
P5 = Path("results/stage5_1/p5")
RESULTS_ID = "0aa0318a6a6a6ff60c1215e92cbe015a8ef313946c6ced2b43bbde3f4278a9d2"
FIGURES = (
    "01_design_map.pdf",
    "02_freshness_effects.pdf",
    "03_prediction_and_regret.pdf",
    "04_corridor_variability.pdf",
)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def frozen_input(relative: Path, hashes: dict[str, str]) -> bytes:
    data = (ROOT / relative).read_bytes()
    if relative.suffix in {".json", ".csv", ".md", ".py"}:
        data = data.replace(b"\r\n", b"\n")
    check(digest(data) == hashes[relative.as_posix()], f"Frozen P5 input differs: {relative}")
    return data


def signed(value: float) -> str:
    return f"{0.0 if abs(value) < 0.005 else value:+.2f}"


def interval(estimate: dict, name: str = "t95_s") -> str:
    lo, hi = estimate[name]
    return f"[{lo:.2f}, {hi:.2f}]"


def row(*cells: str) -> str:
    return " & ".join(cells) + r" \\"


def table_contents(numbers: dict) -> dict[str, str]:
    primary = numbers["settings"]["primary"]["inference"]
    single = numbers["settings"]["single_site"]["inference"]
    recurring = numbers["freshness_by_arm"]["R"]
    disrupted = numbers["freshness_by_arm"]["U"]
    contrasts = [
        ("Two-site interaction (primary)", primary),
        ("Recurring benefit", recurring),
        ("Disrupted benefit", disrupted),
        ("One-site interaction", single),
    ]
    exploratory = numbers["post_confirmatory_exploratory"]
    short, long = (numbers["approaches"][k] for k in ("short", "long"))
    advantage = numbers["paired_baselines"]
    methods = numbers["baselines"]
    settings = numbers["settings"]
    cells = {
        "PrimaryEffect": signed(primary["mean_s"]),
        "PrimaryCI": interval(primary),
        "PrimaryBootCI": interval(primary, "bootstrap95_s"),
        "PositiveDraws": str(primary["positive"]),
        "EvaluationDraws": str(numbers["independent_draws"]),
        "PrimaryCases": str(settings["primary"]["feasible_paired_cases"]),
        "TwoVsOne": signed(exploratory["two_site_minus_one_site"]["mean_s"]),
        "TwoVsOneCI": interval(exploratory["two_site_minus_one_site"]),
        "TwoVsOnePositive": str(exploratory["two_site_minus_one_site"]["positive"]),
        "ExposureContrast": signed(exploratory["exposed_minus_comparison"]["mean_s"]),
        "ExposureCI": interval(exploratory["exposed_minus_comparison"]),
        "AggregateInteraction": signed(settings["primary"]["primitive_interactions"]["A"]["mean_s"]),
        "TraversalInteraction": signed(settings["primary"]["primitive_interactions"]["T"]["mean_s"]),
        "RecurringCAToHT": signed(advantage["R:C-A_vs_H-T"]["inference"]["mean_s"]),
        "RecurringCAToHTCI": interval(advantage["R:C-A_vs_H-T"]["inference"]),
        "DisruptedCAToHT": signed(advantage["U:C-A_vs_H-T"]["inference"]["mean_s"]),
        "DisruptedCAToHTCI": interval(advantage["U:C-A_vs_H-T"]["inference"]),
        "DisruptedCTRegret": f'{methods["U:C-T"]["mean_regret_s"]:.2f}',
        "CorridorMean": f'{short["inference"]["mean_s"]:.2f}',
        "CorridorShortSD": f'{short["inference"]["sd_s"]:.2f}',
        "CorridorLongSD": f'{long["inference"]["sd_s"]:.2f}',
        "CorridorSDRatio": f'{numbers["long_to_short_draw_sd_ratio"]:.2f}',
        "CorridorShortPositive": str(short["inference"]["positive"]),
        "CorridorLongPositive": str(long["inference"]["positive"]),
        "CorridorShortAge": "--".join(str(int(v)) for v in short["age_range_s"]),
        "CorridorLongAge": "--".join(str(int(v)) for v in long["age_range_s"]),
        "CorridorLongReversals": str(long["negative_draws_despite_positive_C_A_forecast"]),
        "SOCLowConnectorOrigins": str(len(settings["soc8"]["feasible_origins"])),
        "SOCLowExternalOrigins": str(len(settings["external_soc8"]["feasible_origins"])),
        "SOCLowConnectorCases": str(settings["soc8"]["feasible_paired_cases"]),
        "SOCLowExternalCases": str(settings["external_soc8"]["feasible_paired_cases"]),
        "OriginContribution": f'{numbers["origin_contribution_fraction"]["730160329"]:.1%}'.replace("%", r"\%"),
    }
    effect_rows = [row(label, "$" + signed(value["mean_s"]) + "$", "$" + interval(value) + "$")
                   for label, value in contrasts]
    method_rows = []
    for method in ("H-A", "H-T", "C-A", "C-T", "F0"):
        values = [f"{methods[f'{arm}:{method}'][metric]:.1f}" for arm in ("R", "U")
                  for metric in ("route_mae_s", "mean_regret_s")]
        method_rows.append(row(method, *values))
    return {
        "values.tex": "\n".join(r"\newcommand{" + "\\" + key + "}{" + value + "}" for key, value in cells.items()),
        "effects.tex": "\n".join([
            r"\begin{tabular}{lrr}", r"\toprule", row("Contrast", "Mean (s)", "95\\% CI (s)"),
            r"\midrule", *effect_rows, r"\bottomrule", r"\end{tabular}",
        ]),
        "estimators.tex": "\n".join([
            r"\begin{tabular}{lrrrr}", r"\toprule",
            row("Method", "Recurring MAE", "Recurring regret", "Disrupted MAE", "Disrupted regret"),
            r"\midrule", *method_rows, r"\bottomrule", r"\end{tabular}",
        ]),
    }


def build(*, verify: bool) -> None:
    manifest = json.loads((ROOT / P5 / "results_manifest.json").read_bytes())
    identity = manifest.pop("results_id")
    canonical = json.dumps(manifest, ensure_ascii=True, separators=(",", ":"), sort_keys=True).encode()
    check(identity == RESULTS_ID == digest(canonical), "Unexpected P5 results identity")
    hashes = manifest["sha256_by_file"]
    source = json.loads(frozen_input(P5 / "verified_tables.json", hashes))
    folder = PACKAGE / "tables"
    if not verify:
        folder.mkdir(exist_ok=True)
        (PACKAGE / "figures").mkdir(exist_ok=True)
    for name, contents in table_contents(source).items():
        actual = "% Generated by build_tables.py from the accepted P5 manifest.\n" + contents + "\n"
        target = folder / name
        if verify:
            check(target.read_text(encoding="utf-8") == actual, f"Paper table differs: {name}")
        else:
            target.write_text(actual, encoding="utf-8", newline="\n")
    for name in FIGURES:
        path = P5 / "figures" / name
        frozen = frozen_input(path, hashes)
        target = PACKAGE / "figures" / name
        if not verify:
            shutil.copyfile(ROOT / path, target)
        check(target.read_bytes() == frozen, f"Paper figure differs: {name}")
    print(f"Three generated table files and {len(FIGURES)} byte-identical figures verified for {RESULTS_ID}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Verify the committed files without rewriting them")
    build(verify=parser.parse_args().verify)
