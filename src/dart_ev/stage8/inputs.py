"""Read only Stage 8's frozen inputs and validate complete replay identities."""

from __future__ import annotations

import hashlib
import subprocess

import yaml

from dart_ev.stage7.common import ROOT, read, require

OLD = ROOT / "results/stage7"
OUT = ROOT / "results/stage8"
REPORTS = ROOT / "reports/stage8"
CONFIG = ROOT / "configs/stage8.yaml"
DEV_ARMS = ("R", "U1")


def config():
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8"))


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def binary_sha(content):
    return hashlib.sha256(content).hexdigest()


def canonical(path):
    """Normalize text across Windows checkouts and preserve binary assets."""
    raw = path.read_bytes()
    if path.suffix in {".json", ".csv", ".md", ".py", ".yaml"}:
        return raw.replace(b"\r\n", b"\n")
    return raw


def canonical_sha(path):
    return binary_sha(canonical(path))


def preservation():
    base = config()["input_commit"]
    git("merge-base", "--is-ancestor", base, "HEAD")
    frozen = read(OLD / "evidence_index.json")["files"]
    translated = []
    for name, record in frozen.items():
        original = git("show", f"{base}:{name}")
        actual = (ROOT / name).read_bytes()
        require(
            binary_sha(original) == record["sha256"]
            and len(original) == record["bytes"],
            f"Stage 7 committed evidence differs: {name}",
        )
        require(
            canonical(ROOT / name) == original,
            f"Stage 7 workspace content differs: {name}",
        )
        if actual != original:
            translated.append(name)
    protected = git(
        "diff",
        "--name-only",
        base,
        "--",
        "paper",
        "reports/stage5_1",
        "results/stage5_1",
        "reports/stage7",
        "results/stage7",
        "src/dart_ev/stage7",
        "configs/stage7.yaml",
    )
    require(
        not protected.strip(),
        "protected Stage 5.1, Stage 7 or manuscript paths changed",
    )
    return {
        "base": base,
        "records": len(frozen),
        "checkout_eol_only": translated,
        "evidence_index_sha256": canonical_sha(OLD / "evidence_index.json"),
    }


def key(row):
    return row["draw"], row["arm"], row["route"]


def indexed(rows, expected):
    mapping = {key(row): row for row in rows}
    require(
        len(mapping) == len(rows) and mapping.keys() == expected,
        "duplicate, absent, or out-of-split draw/arm/route identity",
    )
    return mapping


def plan_keys(draws, arms, routes):
    return {
        (draw["draw"], arm, route["route"])
        for draw in draws
        for arm in arms
        for route in routes
    }


def validate_forecasts(rows, planned):
    by_id = indexed(rows, planned)
    expected_fields = {
        "draw",
        "arm",
        "route",
        "times",
        "energy_wh",
        "view_sha256",
        "entry_age_s",
        "anomaly_share",
        "coverage",
    }
    require(
        all(set(row) == expected_fields for row in rows),
        "forecast includes unregistered fields",
    )
    return by_id


def validate_cohorts(training, validation, bank):
    require(
        len(training) == 12 and len(validation) == 8 and len(bank) == 12,
        "development draw counts differ",
    )
    require(
        all(
            row["split"] == expected
            for expected, rows in (("training", training), ("validation", validation))
            for row in rows
        ),
        "non-development draw entered calibration",
    )
    draws = training + validation
    require(
        len({row["draw"] for row in draws}) == len(draws), "development draws overlap"
    )
    seeds = [row[field] for row in draws for field in ("demand_seed", "behavior_seed")]
    require(len(set(seeds)) == len(seeds), "development seeds overlap")
    require(
        {(r["draw"], r["archetype"]) for r in bank}
        == {(r["draw"], r["archetype"]) for r in training},
        "history donors are not the training cohort",
    )
