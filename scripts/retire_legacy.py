"""Retire explicitly inventoried legacy paths only after full archived readback."""

import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path
import subprocess

from archive_legacy import digest

BASELINE = "25cd85d73e8f843fd2887e3c2bb9d5188ce9ca04"
BRANCH = "dart-ev-incremental-routing"
RETAIN_TRACKED = {
    ".gitignore", "README.md", "pyproject.toml", "src/dart_ev/__init__.py", "src/dart_ev/__main__.py",
    "datasets/charging_stations/processed/sites_primary_snapped.csv",
    "datasets/manifests/charging_inventory.json", "datasets/manifests/zenodo_21794792_metadata.json",
    "datasets/vehicle_specs/profiles.yaml", "datasets/vehicle_specs/SOURCE_NOTES.md",
}
RETAIN_LOCAL_DATA = {
    "datasets/casablanca_sumo/raw/Casablanca-SUMO-v2.2.zip",
    *{"datasets/casablanca_sumo/extracted/Casablanca-SUMO-v2.2/" + name for name in (
        "network/casablanca_real.net.xml", "routes/normal.rou.xml", "routes/rush_hour.rou.xml",
        "README.md", "LICENSE", "CHECKSUMS.sha256", "CHANGELOG.md",
    )},
}
MIGRATED = {
    "src/dart_ev/stage7/runner.py": "src/dart_ev/incremental/sumo_replay.py",
    "src/dart_ev/stage7/energy.py": "src/dart_ev/incremental/sumo_trace.py",
    "src/dart_ev/stage7/common.py": "src/dart_ev/incremental/sumo_support.py",
    "src/dart_ev/stage7/observations.py": "src/dart_ev/incremental/sumo_observations.py",
    "tests/test_stage7_integrity.py": "tests/test_incremental_physics.py",
    "results/stage7/geometry-panel-v1.json": "datasets/casablanca_sumo/geometry.json",
    "configs/stage7.yaml": "configs/experiment.yaml",
}


def git(*args):
    return subprocess.check_output(["git", *args])


def resolved_member(root, name):
    path = root / name
    if path.resolve() != path or not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"unexpected source on the removal list: {name}")
    return path


def tracked_entries():
    result = {}
    files = git("ls-tree", "-rlz", BASELINE).decode().split("\0")
    for entry in filter(None, files):
        info, name = entry.split("\t", 1)
        _, kind, blob, size = info.split()
        if kind != "blob":
            raise ValueError("expected a blob in archive baseline")
        result[name] = {"blob": blob, "bytes": int(size)}
    return result


def check():
    tag = git("rev-parse", "archive/pre-incremental-routing^{commit}").decode().strip()
    branch = git("branch", "--show-current").decode().strip()
    if tag != BASELINE or branch != BRANCH:
        raise ValueError("wrong pre-change tag or implementation branch")
    if git("diff", "--name-only") or git("diff", "--cached", "--name-only"):
        raise ValueError("commit or preserve tracked changes first")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    check()
    root = Path.cwd().resolve()
    archive = args.archive.resolve()
    if archive.is_relative_to(root):
        raise ValueError("expected a verified archive outside the repository")
    statuses = defaultdict(lambda: {"files": 0, "bytes": 0})
    baseline = tracked_entries()
    removal = sorted(baseline.keys() - RETAIN_TRACKED)
    currently_tracked = set(git("ls-files", "-z").decode().split("\0"))
    if absent := set(removal) - currently_tracked:
        raise ValueError(f"tracked sources missing before archival removal: {sorted(absent)[:5]}")
    receipts = {}
    local_removal = {}
    modified_on = {}
    for receipt in sorted(archive.glob("*.json")):
        if receipt.name == "unreadable.json":
            errors = json.loads(receipt.read_bytes())
            if errors:
                raise ValueError("archive reports unreadable paths")
            continue
        record = json.loads(receipt.read_bytes())
        backup = receipt.with_suffix(".zip")
        with backup.open("rb") as stream:
            if digest(stream) != record["archive"]:
                raise ValueError(f"archive checksum drift for {backup.name}")
        receipts[backup.name] = record["archive"] | {
            "entries": len(record["files"]), "source_bytes": sum(row["bytes"] for row in record["files"].values()),
        }
        if receipt.stem == "prompts":
            continue
        for name, stat in record["files"].items():
            if name in RETAIN_LOCAL_DATA or name == "scripts/archive_legacy.py" or name in baseline:
                continue
            path = resolved_member(root, name)
            with path.open("rb") as stream:
                if digest(stream) != stat:
                    raise ValueError(f"source changed after archival verification: {name}")
            modified_on[name] = path.stat().st_mtime_ns
            local_removal[name] = stat | {"archive": backup.name, "reason": "legacy local evidence"}
            group = statuses[backup.name]
            group["files"] += 1
            group["bytes"] += stat["bytes"]
        print(f"Checked {backup.name}", flush=True)
    tracked = {name: baseline[name] | {"reason": "superseded by focused implementation",
                                     "migrated_to": MIGRATED.get(name)} for name in removal}
    report = {"baseline": BASELINE, "tree": git("rev-parse", BASELINE + "^{tree}").decode().strip(),
              "retained_tracked": sorted(RETAIN_TRACKED), "retained_local_data": sorted(RETAIN_LOCAL_DATA),
              "tracked_retired": tracked, "local_retired": local_removal, "verified_archives": receipts,
              "baseline_tracked_bytes": sum(row["bytes"] for row in baseline.values()),
              "baseline_tracked_files": len(baseline), "local_totals_by_archive": statuses}
    target = root / "docs/legacy_manifest.json.gz"
    target.write_bytes(gzip.compress(json.dumps(report, sort_keys=True, separators=(",", ":")).encode(), mtime=0))
    print(f"Audited {len(removal)} tracked paths and {len(local_removal)} local paths", flush=True)
    if args.apply:
        # Each resolved target was checked against the allowed workspace and its verified receipt.
        parents = set()
        for name, stat in local_removal.items():
            path = resolved_member(root, name)
            current = path.stat()
            if current.st_size != stat["bytes"] or current.st_mtime_ns != modified_on[name]:
                raise ValueError(f"file changed before retiring {name}")
            path.unlink()
            parents.update(parent for parent in path.parents if parent != root and parent.is_relative_to(root))
        for path in sorted(parents, key=lambda item: len(item.parts), reverse=True):
            if path.is_dir() and not any(path.iterdir()):
                path.rmdir()
        subprocess.run(["git", "rm", "--pathspec-from-file=-", "--pathspec-file-nul"],
                       input="\0".join(removal).encode() + b"\0", check=True, capture_output=True)
        print("Retired only the manifest's verified paths", flush=True)


if __name__ == "__main__":
    main()
