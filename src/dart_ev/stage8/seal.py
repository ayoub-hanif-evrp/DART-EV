"""Frozen operating points, simulator inputs, and finite execution membership."""

from __future__ import annotations

import shutil
from datetime import UTC, datetime

import yaml

from dart_ev.stage7.common import ROOT, digest, load_sumo, read, require, save, sha
from dart_ev.stage8.inputs import (
    OLD,
    OUT,
    canonical,
    canonical_sha,
    config,
    git,
    plan_keys,
)

PROTOCOL = ROOT / "prompts/PROMPT_08_DART_EV_FINAL_TARGETED_VALIDATION.md"
RAW = OUT / "raw"
DEV_ARTIFACTS = (
    "development_gate.json",
    "corrections.json",
    "development_inputs.json",
    "oof_residuals.json",
    "validation_decisions.json",
    "development_precision.json",
    "preservation_before.json",
)


def prior_seeds(value, in_seed_field=False):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from prior_seeds(item, in_seed_field or "seed" in key.lower())
    elif isinstance(value, list):
        for item in value:
            yield from prior_seeds(item, in_seed_field)
    elif in_seed_field and isinstance(value, int) and not isinstance(value, bool):
        yield value


def seed_registry():
    tracked = [
        ROOT / name
        for name in git("ls-files", "-z", "configs", "results", "experiments")
        .decode()
        .split("\0")
        if name
        and not name.startswith("results/stage8/")
        and not name.startswith("configs/stage8.")
    ]
    paths = [
        p
        for p in tracked
        if p.name.startswith(
            ("stage", "split", "SPLIT", "lock", "proposed_confirmatory_lock")
        )
        and p.suffix in {".json", ".yaml"}
        and p.stat().st_size < 8_000_000
    ]
    paths += list((OLD / "raw/demands").glob("*.json"))
    paths += list((OLD / "raw/engineering").rglob("manifest.json"))
    seeds = set()
    for path in sorted(set(paths)):
        seeds.update(
            prior_seeds(
                yaml.safe_load(path.read_text(encoding="utf-8"))
                if path.suffix == ".yaml"
                else read(path)
            )
        )
    return seeds, sorted(p.relative_to(ROOT).as_posix() for p in set(paths))


def unused_draws(n, first, reserved):
    require(n in (0, 12, 16), "unregistered fresh draw count")
    while set(range(first, first + 2 * n)) & reserved:
        first += 1000
    return [
        {
            "draw": f"stage8-{i + 1:02d}",
            "split": "stage8-fresh",
            "demand_seed": first + 2 * i,
            "behavior_seed": first + 2 * i + 1,
            "archetype": "rush_hour" if i % 2 == 0 else "normal",
        }
        for i in range(n)
    ]


def code_paths():
    return [
        PROTOCOL,
        ROOT / "configs/stage8.yaml",
        ROOT / "configs/stage7.yaml",
        ROOT / "reports/stage8/PROTOCOL.md",
        *sorted((ROOT / "src/dart_ev/stage8").glob("*.py")),
        *sorted((ROOT / "scripts").glob("stage8_*.py")),
        *sorted((ROOT / "src/dart_ev/stage7").glob("*.py")),
        *sorted((ROOT / "tests").glob("test_stage8_*.py")),
    ]


def lock():
    require(
        not (OUT / "lock.json").exists()
        and not (OUT / "retro_decisions.json").exists()
        and not (RAW / "started.json").exists(),
        "Stage 8 exposure already recorded",
    )
    settings, gate = config(), read(OUT / "development_gate.json")
    geometry = read(OLD / "geometry-panel-v1.json")
    frozen = read(OLD / "evidence_index.json")["files"]
    inherited = yaml.safe_load(
        (ROOT / "configs/stage7.yaml").read_text(encoding="utf-8")
    )
    old_binary = read(OLD / "preflight.json")["sumo"]["sha256"]
    require(sha(load_sumo()) == old_binary, "SUMO binary differs from Stage 7")
    prior, registries = seed_registry()
    rosters = unused_draws(gate["fresh_draws"], settings["fresh_seed_base"], prior)
    plan = sorted(plan_keys(rosters, ("U2",), geometry["routes"]))
    files = {}
    for path in code_paths():
        name = path.relative_to(ROOT).as_posix()
        require(
            git("show", f"HEAD:{name}") == canonical(path),
            f"uncommitted scientific source {name}",
        )
        files[name] = canonical_sha(path)
    initial = read(OLD / "fitted.json")["allocation"]
    disk = shutil.disk_usage(ROOT)
    estimate = len(plan) * initial["probe_p90_bytes"]
    require(
        disk.free - estimate * 2 - 2_000_000_000
        >= disk.total * settings["min_free_fraction"],
        "insufficient working disk reserve",
    )
    tracked = set(gate["methods"]) - set(gate["operating_points"])
    tracked |= {
        name
        for name, row in gate["methods"].items()
        if row["family"] in ("fixed", "point", "legacy")
    }
    tracked |= {item["selection"] for item in gate["families"].values()}
    tracked.add(gate["chosen"])
    payload = {
        "utc": datetime.now(UTC).isoformat(),
        "code_commit": git("rev-parse", "HEAD").decode().strip(),
        "settings": settings,
        "simulator": inherited,
        "binary_sha256": old_binary,
        "code": files,
        "development": {name: canonical_sha(OUT / name) for name in DEV_ARTIFACTS},
        "stage7": {
            name: frozen[f"results/stage7/{name}"]["sha256"]
            for name in (
                "geometry-panel-v1.json",
                "history_bank.json",
                "fitted.json",
                "predictions.json",
                "outcomes.json",
                "lock.json",
            )
        },
        "event_sha256": digest(geometry["events"]["U2"]),
        "chosen": gate["chosen"],
        "reference": gate["reference"],
        "best_tuned_distance": gate["best_tuned_distance"],
        "methods": {n: gate["methods"][n] for n in sorted(tracked)},
        "go": gate["go"],
        "draws": rosters,
        "plan": plan,
        "verified_prior_seed_values": sorted(prior),
        "registries": registries,
        "projection": {
            "probes": len(plan),
            "controls": 2 * len(rosters),
            "p90_seconds_per_probe": initial["probe_p90_s"],
            "p90_bytes_per_probe": initial["probe_p90_bytes"],
            "p90_probe_hours": len(plan)
            * initial["probe_p90_s"]
            / settings["workers"]
            / 3600,
            "p90_probe_bytes": estimate,
            "free_bytes": disk.free,
        },
    }
    save(OUT / "lock.json", payload | {"lock_id": digest(payload)})
    print(
        "Stage 8 lock", digest(payload), "with", len(plan), "planned probes", flush=True
    )


def require_lock():
    path = OUT / "lock.json"
    require(
        git("show", "HEAD:results/stage8/lock.json") == canonical(path),
        "evaluation requires the committed Stage 8 lock",
    )
    registered = read(path)
    payload = {key: val for key, val in registered.items() if key != "lock_id"}
    require(digest(payload) == registered["lock_id"], "lock fingerprint differs")
    for name, expected in registered["code"].items():
        require(
            canonical_sha(ROOT / name) == expected,
            f"locked scientific source differs: {name}",
        )
    for name, expected in registered["development"].items():
        require(
            canonical_sha(OUT / name) == expected,
            f"locked development evidence differs: {name}",
        )
    for name in (
        "geometry-panel-v1.json",
        "history_bank.json",
        "fitted.json",
        "lock.json",
    ):
        require(
            canonical_sha(OLD / name) == registered["stage7"][name],
            f"frozen Stage 7 input differs: {name}",
        )
    return registered
