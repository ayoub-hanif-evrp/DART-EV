"""Run the optional finite fresh U2 panel using the existing Stage 7 simulator."""

from __future__ import annotations

import random
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from itertools import product

from dart_ev.stage7.campaign import batch, make_spec
from dart_ev.stage7.common import ROOT, load_sumo, read, require, save, sha
from dart_ev.stage7.models import causal_view, route_times
from dart_ev.stage7.observations import measure
from dart_ev.stage7.workflow import historical, predict_energy
from dart_ev.stage8.inputs import (
    OLD,
    OUT,
    canonical,
    canonical_sha,
    git,
    indexed,
    validate_forecasts,
)
from dart_ev.stage8.policy import adjudicate, issue, with_oracle
from dart_ev.stage8.seal import RAW, require_lock


def fresh_config(lock):
    original = lock["simulator"]
    settings = lock["settings"]
    return original | {
        "experiment": original["experiment"]
        | {
            "workers": settings["workers"],
            "min_free_fraction": settings["min_free_fraction"],
        }
    }


def demand(geometry, draw, jitter):
    original = ROOT / geometry["demands"][draw["archetype"]]
    require(
        sha(original) == geometry["demand_sha256"][draw["archetype"]],
        "source demand SHA differs",
    )
    target = RAW / "demands" / f"{draw['draw']}.rou.xml"
    stamp = target.with_suffix(".json")
    if stamp.exists():
        row = read(stamp)
        require(
            all(row[k] == v for k, v in draw.items()) and row["sha256"] == sha(target),
            "fresh demand differs on resume",
        )
        return row
    tree = ET.parse(original)
    root = tree.getroot()
    require(
        all(v.tag == "vehicle" for v in root),
        "expected explicit vehicles in source demand",
    )
    rng = random.Random(draw["demand_seed"])

    def vehicle_order(v):
        return float(v.attrib["depart"]), v.attrib["id"]

    vehicles = sorted(root, key=vehicle_order)
    require(
        len({v.attrib["id"] for v in vehicles}) == len(vehicles),
        "repeated source vehicles",
    )
    for v in vehicles:
        v.attrib["depart"] = (
            f"{max(0, min(3599, float(v.attrib['depart']) + rng.randint(-jitter, jitter))):.2f}"
        )
    root[:] = sorted(vehicles, key=vehicle_order)
    target.parent.mkdir(parents=True, exist_ok=True)
    pending = target.with_suffix(".pending")
    tree.write(pending, encoding="utf-8", xml_declaration=True)
    pending.replace(target)
    row = draw | {"file": target.relative_to(ROOT).as_posix(), "sha256": sha(target)}
    save(stamp, row)
    return row


def home(draw, name):
    return RAW / draw["draw"] / "U2" / name


def forecast():
    lock = require_lock()
    require(
        lock["go"] and len(lock["plan"]) in (288, 384),
        "Stage 8 development did not authorize fresh simulation",
    )
    require(
        not (RAW / "started.json").exists() and not (OUT / "fresh_issue.json").exists(),
        "fresh forecasts have already been issued or probes started",
    )
    configuration = fresh_config(lock)
    exp = configuration["experiment"]
    geometry, bank, fitted = (
        read(OLD / name)
        for name in ("geometry-panel-v1.json", "history_bank.json", "fitted.json")
    )
    require(sha(load_sumo()) == lock["binary_sha256"], "SUMO binary hash differs")
    draws = [demand(geometry, d, exp["jitter_s"]) for d in lock["draws"]]
    wanted = [
        (home(draw, kind), make_spec(geometry, draw, "U2", configuration, kind))
        for draw, kind in product(draws, ("stopped", "full"))
    ]
    done = batch(configuration, wanted, retry=True)
    rows = []
    controls = []
    for draw in draws:
        path = home(draw, "stopped")
        stopped, full = done[path], done[home(draw, "full")]
        require(
            stopped["physical"]["status"] == full["physical"]["status"] == "control",
            "fresh matched control missing",
        )
        cutoff = exp["cutoff_s"]
        for field in ("state_hashes", "prefix_hashes"):
            require(
                stopped["physical"][field][str(cutoff)]
                == full["physical"][field][str(cutoff)],
                f"fresh stopped and continuing {field} diverge",
            )
        raw = measure(
            path, stopped, set(geometry["geometry"]), cutoff, exp["profile_bin_s"]
        )
        fenced = {key: raw[key] for key in ("horizon_s", "cutoff_s", "current")}
        current = causal_view(fenced, cutoff, geometry["geometry"].keys())
        saved = path / "forecast-view.json"
        save(saved, fenced)
        profile = historical(geometry, bank, draw, cutoff)
        predicted = route_times(
            geometry["routes"],
            geometry["geometry"],
            current,
            profile,
            exp["request_s"],
            cutoff,
            fixed=fitted["hyper"]["fixed"],
            entry=fitted["hyper"]["entry"],
        )
        for route in geometry["routes"]:
            row = predicted[route["route"]] | {
                "draw": draw["draw"],
                "arm": "U2",
                "route": route["route"],
                "view_sha256": sha(saved),
            }
            rows.append(
                predict_energy(row, route, fitted["coefficients"], configuration)
            )
        controls.append(
            {
                "draw": draw["draw"],
                "seed": draw["behavior_seed"],
                "demand_sha256": draw["sha256"],
                "stopped": stopped["identity"],
                "full": full["identity"],
                "raw_view_sha256": sha(saved),
            }
        )
    lookup = validate_forecasts(rows, {tuple(r) for r in lock["plan"]})
    choices = issue(
        lookup,
        geometry["routes"],
        lock["methods"],
        read(OUT / "corrections.json"),
        fitted,
        exp["soc_grid"],
        lock["settings"],
        configuration["vehicle"],
        exp["loss_horizon_s"],
    )
    save(OUT / "fresh_forecasts.json", rows)
    save(OUT / "fresh_choices.json", choices)
    save(OUT / "fresh_controls.json", controls)
    save(
        OUT / "fresh_issue.json",
        {
            "utc": datetime.now(UTC).isoformat(),
            "lock_id": lock["lock_id"],
            "files": {
                name: canonical_sha(OUT / name)
                for name in (
                    "fresh_forecasts.json",
                    "fresh_choices.json",
                    "fresh_controls.json",
                )
            },
        },
    )
    print(
        "Issued",
        len(rows),
        "route forecasts and",
        len(choices),
        "decisions",
        flush=True,
    )


def require_issue(lock):
    path = OUT / "fresh_issue.json"
    require(
        git("show", "HEAD:results/stage8/fresh_issue.json") == canonical(path),
        "fresh forecast issue needs a commit",
    )
    stamp = read(path)
    require(stamp["lock_id"] == lock["lock_id"], "issue lock mismatch")
    for name, expected in stamp["files"].items():
        require(
            canonical_sha(OUT / name) == expected, f"issued artifact differs: {name}"
        )
    return stamp


def run_fresh():
    lock = require_lock()
    require(lock["go"], "development gate denied fresh simulation")
    issued = require_issue(lock)
    configuration, geometry = fresh_config(lock), read(OLD / "geometry-panel-v1.json")
    require(sha(load_sumo()) == lock["binary_sha256"], "SUMO binary hash differs")
    stamp = RAW / "started.json"
    if not stamp.exists():
        save(stamp, {"utc": datetime.now(UTC).isoformat(), "issue": issued})
    require(read(stamp)["issue"] == issued, "fresh simulation release marker differs")
    draws = [
        demand(geometry, d, configuration["experiment"]["jitter_s"])
        for d in lock["draws"]
    ]
    controls = {r["draw"]: r for r in read(OUT / "fresh_controls.json")}
    tasks = [
        (
            home(draw, route["route"]),
            make_spec(geometry, draw, "U2", configuration, "probe", route),
        )
        for draw, route in product(draws, geometry["routes"])
    ]
    done = batch(configuration, tasks, retry=True)
    rows = []
    req = str(configuration["experiment"]["request_s"])
    for path, outcome in sorted(done.items()):
        spec, p = outcome["spec"], outcome["physical"]
        draw = spec["draw"]
        full = read(home({"draw": draw}, "full") / "manifest.json")
        require(
            full["identity"] == controls[draw]["full"]
            and spec["seed"] == controls[draw]["seed"]
            and spec["demand_sha256"] == controls[draw]["demand_sha256"],
            "fresh run identity differs from sealed control",
        )
        if p["status"] != "missing":
            for field in ("state_hashes", "prefix_hashes"):
                require(
                    p[field][req] == full["physical"][field][req],
                    f"fresh probe {field} diverges at {path}",
                )
        rows.append(
            {
                "draw": draw,
                "arm": spec["arm"],
                "route": spec["route"],
                "physical": p,
                "status": p["status"],
                "directory": path.relative_to(ROOT).as_posix(),
                "identity": outcome.get("identity"),
                "attempts": len(list(path.glob("attempt-*"))),
                "started_utc": outcome.get("started_utc"),
                "ended_utc": outcome.get("ended_utc"),
            }
        )
    keys = {tuple(r) for r in lock["plan"]}
    indexed(rows, keys)
    save(OUT / "fresh_outcomes.json", rows)
    decisions = adjudicate(
        with_oracle(read(OUT / "fresh_choices.json")),
        rows,
        keys,
        geometry,
        configuration["vehicle"],
        configuration["experiment"]["loss_horizon_s"],
    )
    save(OUT / "fresh_decisions.json", decisions)
