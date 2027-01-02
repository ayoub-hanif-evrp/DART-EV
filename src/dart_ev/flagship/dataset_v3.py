"""Build the complete local Zenodo publication package.

The historical V1 archive and the later complete dataset folder are read, never
rewritten. Nothing is published.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "EV-Charging-Accessibility-Dataset-V3"
ZIP_PATH = ROOT / "EV-Charging-Accessibility-Dataset-V3.zip"
BASE = ROOT / "EV-Charging-Accessibility-Dataset"
V1 = ROOT / "EV-Charging-Accessibility-Dataset-V1"
UPDATE = ROOT / "dataset_update"
FINAL_UPDATE = ROOT / "dataset_update_final_revision"

SKIP_DIR_NAMES = {"__pycache__", ".git"}
SKIP_SUFFIXES = {".pyc", ".tmp"}
SKIP_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}
TEXT_SUFFIXES = {
    ".md", ".csv", ".json", ".jsonl", ".txt", ".yaml", ".yml", ".svg",
    ".xml", ".log", ".sha256", ".cff",
}
TEXT_NAMES = {"README.md", "LICENSE", "MANIFEST.csv", "CITATION.cff", "DATA_DICTIONARY.md", "PROVENANCE.md", "CHANGELOG.md"}
TRAJECTORY_NAMES = {"tripinfo.xml.gz", "battery.xml.gz"}
LOCAL_PATH_MARKERS = (
    str(ROOT).replace("\\", "/"),
    str(ROOT),
    "C:/Users/AYOUB/OneDrive - EMSI/Bureau/PHD_WORK/DART-EV",
    r"C:\Users\AYOUB\OneDrive - EMSI\Bureau\PHD_WORK\DART-EV",
)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _is_text(path: Path) -> bool:
    return path.suffix.lower() in TEXT_SUFFIXES or path.name in TEXT_NAMES


def _normalize_text(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def _redact_text(text: str) -> str:
    redacted = text
    for marker in LOCAL_PATH_MARKERS:
        redacted = redacted.replace(marker, "DART-EV")
        redacted = redacted.replace(marker.replace("/", "\\"), "DART-EV")
    return redacted


def _prepare_bytes(path: Path, data: bytes) -> bytes:
    if path.suffix.lower() == ".gz" and path.name in TRAJECTORY_NAMES:
        try:
            text = gzip.decompress(data).decode("utf-8")
        except (OSError, UnicodeDecodeError):
            return data
        return gzip.compress(_redact_text(text).replace("\r\n", "\n").encode("utf-8"), mtime=0)
    if _is_text(path):
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            return _normalize_text(data)
        return _normalize_text(_redact_text(text).encode("utf-8"))
    return data


def _write(path: Path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _copy_file(source: Path, destination: Path):
    _write(destination, _prepare_bytes(source, source.read_bytes()))


def _copy_tree(source: Path, destination: Path, skip_names=()):
    if not source.exists():
        raise SystemExit(f"missing source {source}")
    for path in source.rglob("*"):
        rel = path.relative_to(source)
        if any(part in SKIP_DIR_NAMES for part in rel.parts):
            continue
        if path.name in SKIP_NAMES or path.name in skip_names:
            continue
        if path.suffix in SKIP_SUFFIXES:
            continue
        target = destination / rel
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        elif path.is_file():
            _copy_file(path, target)


def _copy_trajectories(source_root: Path, destination_root: Path):
    if not source_root.is_dir():
        return 0
    n = 0
    for path in source_root.rglob("*"):
        if path.is_file() and path.name in TRAJECTORY_NAMES:
            _copy_file(path, destination_root / path.relative_to(source_root))
            n += 1
    return n


def _write_text(path: Path, text: str):
    _write(path, _normalize_text(text.encode("utf-8")))


def _manifest_rows(root: Path):
    rows = []
    for path in sorted(p for p in root.rglob("*") if p.is_file() and p.name != "MANIFEST.csv"):
        data = path.read_bytes()
        rows.append({
            "path": path.relative_to(root).as_posix(),
            "bytes": len(data),
            "sha256": _sha256(data),
        })
    return rows


def _write_manifest(root: Path):
    rows = _manifest_rows(root)
    path = root / "MANIFEST.csv"
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        writer = csv.DictWriter(handle, fieldnames=["path", "bytes", "sha256"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return rows


def _zip_package(root: Path, zip_path: Path):
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(p for p in root.rglob("*") if p.is_file()):
            archive.write(path, arcname=f"{root.name}/{path.relative_to(root).as_posix()}")


def _validate(root: Path, zip_path: Path):
    prefix = root.name + "/"
    problems = []
    with zipfile.ZipFile(zip_path) as archive:
        names = [name for name in archive.namelist() if not name.endswith("/")]
        duplicates = sorted({name for name in names if names.count(name) > 1})
        if duplicates:
            problems.append(f"duplicate zip entries: {duplicates[:5]}")
        if any(Path(name).name in SKIP_NAMES or name.endswith(".tmp") for name in names):
            problems.append("temporary files present in zip")
        extracted = {}
        for name in names:
            if not name.startswith(prefix):
                problems.append(f"zip entry outside package root: {name}")
                continue
            extracted[name[len(prefix):]] = archive.read(name)
    if "MANIFEST.csv" not in extracted:
        problems.append("MANIFEST.csv missing from zip")
        manifest = []
    else:
        manifest = list(csv.DictReader(extracted["MANIFEST.csv"].decode("utf-8").splitlines()))
    listed = {row["path"] for row in manifest}
    actual = {path for path in extracted if path != "MANIFEST.csv"}
    missing = sorted(listed - actual)
    extra = sorted(actual - listed)
    if missing:
        problems.append(f"manifest paths missing after extract: {missing[:5]}")
    if extra:
        problems.append(f"extracted files absent from manifest: {extra[:5]}")
    mismatches = []
    for row in manifest:
        data = extracted.get(row["path"])
        if data is None:
            continue
        if str(len(data)) != str(row["bytes"]) or _sha256(data) != row["sha256"]:
            mismatches.append(row["path"])
    if mismatches:
        problems.append(f"checksum mismatches: {mismatches[:5]}")
    folder_files = [p for p in root.rglob("*") if p.is_file()]
    if len(folder_files) != len(extracted):
        problems.append(f"folder file count {len(folder_files)} != zip file count {len(extracted)}")
    zip_bytes = zip_path.read_bytes()
    return {
        "package": str(root),
        "zip": str(zip_path),
        "n_files_extracted": len(extracted),
        "n_manifest_rows": len(manifest),
        "zip_bytes": len(zip_bytes),
        "zip_sha256": _sha256(zip_bytes),
        "problems": problems,
        "status": "ok" if not problems else "failed",
    }


def _docs(n_traj_new, n_traj_original):
    readme = f"""# Dynamic Energy-Feasible Electric Vehicle Charging Accessibility: Road Networks, Traffic Scenarios, and Benchmark Data

This package is the complete dataset for the manuscript experiments. It consolidates the later complete research dataset, the subsequent reviewer and final-revision measurements, and the ranking-reversal, traffic-condition and rounding analyses. The historical published archive remains unchanged.

Simulated traffic, forecast travel times and battery trajectories are model outputs. The primary Casablanca inventory uses three curated charging-access proxies. Larger inventories add hypothetical geometry-only sites.

## Folders

| Folder | Contents |
| --- | --- |
| `01_road_networks/` | Casablanca-SUMO network, derived experimental footprint, and Ingolstadt network |
| `02_charging_sites/` | Curated charging-site listings and access proxies |
| `03_traffic_simulation/` | Demand, forecasts, observations, and held-out trajectory exports |
| `04_vehicle_energy_models/` | Vehicle, reserve and energy-discretization parameters |
| `05_dynamic_network_scenarios/` | Frozen traces, origins, disruption sequences and placement seeds |
| `06_experimental_configurations/` | Protocols, locks, origins and revision configurations |
| `07_external_benchmarks/` | External-network provenance and synthetic external topology |
| `08_experimental_results/` | Historical and later experimental measurements, figures and tables |
| `09_historical_evidence/` | Earlier panels and superseded accessibility deposits |
| `10_analysis_documentation/` | Analysis scripts and regeneration notes |

`DATA_DICTIONARY.md` describes the principal files. `PROVENANCE.md` records origin, simulation status and redistribution limits. `MANIFEST.csv` lists sizes and SHA-256 checksums.

## What this release adds

Relative to the later complete dataset folder, this package adds the reviewer-follow-up and matched-timing deposits that were staged separately, the final-revision correctness, accessibility, rounding and traffic-realization measurements, the ranking-reversal and traffic-condition analyses, figures F11–F16, tables T10–T18 and ST07–ST09, and derived plus detailed held-out trajectories where redistribution is permitted.

Trajectory exports included here: {n_traj_new} files from the ten additional realizations and {n_traj_original} files from the original held-out follow-up. Local machine paths inside those exports were replaced. Full SUMO working directories, including edge, event and state dumps, remain outside the package.

## Sources and licenses

- Casablanca-SUMO v2.2: Attioui (2026), DOI 10.5281/zenodo.21794792, CC BY 4.0. The road network is derived from OpenStreetMap, © OpenStreetMap contributors, ODbL.
- InTAS: https://github.com/silaslobo/InTAS, GPL-3.0.
- Charging-site listings: public directory sources. Redistribution terms were not independently verified. Source URLs are in `02_charging_sites/sites_primary_snapped.csv`.

No new DOI is assigned in this package. The researcher-stated previous dataset DOI is 10.5281/zenodo.25871573.
"""
    dictionary = """# Data dictionary

## Measurement classes

| Class | Meaning |
| --- | --- |
| Third-party network | Casablanca-SUMO and InTAS source networks |
| Research-generated scenario | Derived footprint, forecasts, hypothetical inventories, disruption traces |
| Simulated measurement | SUMO travel time, battery energy, trajectory samples |
| Analytically estimated measurement | Common-charge margins inferred from screening requirements |
| Hypothetical charging location | Sites beyond the three curated Casablanca access proxies; Ingolstadt placements |

## Principal manuscript evidence

| Result | Files |
| --- | --- |
| Original traffic and energy benchmarks | `08_experimental_results/extended_validation/`, `08_experimental_results/reviewer_followup/` |
| Original and additional origin panels | `06_experimental_configurations/`, `08_experimental_results/review2/` |
| Original held-out simulation | `08_experimental_results/reviewer_followup/` |
| Ten additional realizations | `08_experimental_results/final_revision/traffic/` |
| Demand and simulation seeds | `06_experimental_configurations/final_revision/protocol.json` |
| 1,340 additional simulation observations | `08_experimental_results/final_revision/traffic/route_rows.csv` and realization folders |
| 432 correctness configurations | `08_experimental_results/final_revision/correctness/` |
| 216 graph reconstruction checks | correctness records with reconstruction phases |
| 192 accessibility observations | `08_experimental_results/final_revision/accessibility/` |
| 302 retained-route rounding diagnostics | `08_experimental_results/final_revision/rounding/witness_rounding.csv` |
| 31 lost-rank diagnostics | `08_experimental_results/final_revision/rounding/lost_rank_rounding.csv` |
| Ranking-reversal analysis | `08_experimental_results/final_revision/analysis/` |
| Traffic-condition and margin analysis | `08_experimental_results/final_revision/analysis/traffic_summary.json`, `margin_sensitivity.csv` |
| Figures, tables and source measurements | `08_experimental_results/figures_*`, `tables_*`, `source_data/` |
| Held-out trajectories | `03_traffic_simulation/held_out_trajectories/` |

Signed energy error is simulated required entry energy minus the sealed model threshold. A ranking reversal occurs when first-route simulated energy exceeds second-route simulated energy. Common-charge success requires both prescribed routes to meet the reserve and deadline at the stated departure charge.
"""
    provenance = """# Provenance

Scientific measurements were copied from deposited experimental records. Historical measurements were not rewritten.

| Component | Origin |
| --- | --- |
| Casablanca network and demand | Casablanca-SUMO v2.2, https://doi.org/10.5281/zenodo.21794792 |
| Experimental footprint | Derived from that SUMO network |
| Charging sites | Public directory listings retrieved 2026-11-25, snapped to SUMO edges |
| Forecasts | Fitted from simulated draws |
| Vehicle parameters | Frozen values in `04_vehicle_energy_models/` |
| Dynamic scenarios | Frozen traces, origins, placement seeds and disruption sequences |
| Earlier accessibility and timing results | `08_experimental_results/` historical folders |
| Reviewer follow-up and matched timing | `dataset_update` sources copied into this package |
| Final revision measurements | `results/flagship/final_revision/` |
| Ranking, traffic and rounding reanalysis | Computed from deposited rows; no simulation rerun |
| Ingolstadt benchmark | InTAS, https://github.com/silaslobo/InTAS |

Road geometry comes from OpenStreetMap: https://www.openstreetmap.org/copyright

Simulated demand, forecasts and battery trajectories are model outputs. Charging listings are directory records. Ingolstadt charging sites are synthetic placements. Sites beyond the three curated Casablanca access proxies are hypothetical.

The historical V1 archive `EV-Charging-Accessibility-Dataset-V1/` was not modified. The later complete folder `EV-Charging-Accessibility-Dataset/` was used as the consolidation base and was not rewritten.

Analytically estimated common-charge outcomes are labelled separately from directly simulated +50 Wh checks.
"""
    changelog = """# Changelog

## V3

Complete consolidation package for manuscript submission.

- Preserves the historical V1 archive unchanged.
- Uses the later complete dataset folder as the base release.
- Adds reviewer-follow-up, matched-timing and final-revision measurements that were previously staged outside that base.
- Adds ranking-reversal diagnostics, traffic-condition bootstrap comparisons, margin sensitivity and paired rounding diagnostics.
- Adds figures F11–F16, tables T10–T18 and ST07–ST09, and regeneration scripts.
- Adds held-out tripinfo and battery trajectory exports after local-path redaction.
- Does not assign a new DOI.

## Previous releases

- V1: historical published archive retained in the repository.
- Later complete dataset folder: extended validation and matched-timing measurements without the final-revision campaign.
"""
    citation = """cff-version: 1.2.0
message: Cite this dataset using the DOI assigned at publication.
title: Dynamic Energy-Feasible Electric Vehicle Charging Accessibility Dataset
type: dataset
authors:
  - name: DART-EV contributors
repository-code: https://github.com/ayoub-hanif-evrp/DART-EV
"""
    analysis = """# Analysis documentation

Regenerate the ranking-reversal, traffic-condition and rounding summaries from the deposited measurements:

```sh
python -m dart_ev.flagship.final_revision_analysis
python -m dart_ev.flagship.final_revision_catalog
```

The scripts read archived pair rows, sealed routes, realization summaries and rounding diagnostics. They do not rerun SUMO or the routing algorithm.

The traffic comparison uses the traffic realization as the independent experimental unit. Bootstrap intervals use 100,000 independent two-sample percentile resamples and seed 20270102.

The rounding study is a fixed-route diagnostic. It does not rebuild the routing graph.
"""
    _write_text(OUT / "README.md", readme)
    _write_text(OUT / "DATA_DICTIONARY.md", dictionary)
    _write_text(OUT / "PROVENANCE.md", provenance)
    _write_text(OUT / "CHANGELOG.md", changelog)
    _write_text(OUT / "CITATION.cff", citation)
    _write_text(OUT / "10_analysis_documentation" / "README.md", analysis)


def build():
    if not BASE.is_dir():
        raise SystemExit("later complete dataset folder is missing")
    if OUT.exists():
        shutil.rmtree(OUT)
    print("copying base dataset")
    _copy_tree(BASE, OUT, skip_names={"MANIFEST.csv", "README.md", "PROVENANCE.md"})
    if UPDATE.is_dir():
        print("merging dataset_update")
        for name in ("06_experimental_configurations", "08_experimental_results"):
            source = UPDATE / name
            if source.is_dir():
                _copy_tree(source, OUT / name)
    if FINAL_UPDATE.is_dir():
        print("merging final revision staging")
        for name in ("06_experimental_configurations", "08_experimental_results"):
            source = FINAL_UPDATE / name
            if source.is_dir():
                _copy_tree(source, OUT / name)

    extras = (
        (ROOT / "configs" / "flagship" / "reviewer_followup", OUT / "06_experimental_configurations" / "reviewer_followup"),
        (ROOT / "configs" / "flagship" / "review2", OUT / "06_experimental_configurations" / "review2"),
        (ROOT / "configs" / "flagship" / "final_revision", OUT / "06_experimental_configurations" / "final_revision"),
        (ROOT / "results" / "flagship" / "reviewer_followup", OUT / "08_experimental_results" / "reviewer_followup"),
        (ROOT / "results" / "flagship" / "review2", OUT / "08_experimental_results" / "review2"),
        (ROOT / "results" / "flagship" / "final_revision", OUT / "08_experimental_results" / "final_revision"),
        (ROOT / "results" / "figures" / "main", OUT / "08_experimental_results" / "figures_main"),
        (ROOT / "results" / "figures" / "supplementary", OUT / "08_experimental_results" / "figures_supplementary"),
        (ROOT / "results" / "tables" / "main", OUT / "08_experimental_results" / "tables_main"),
        (ROOT / "results" / "tables" / "supplementary", OUT / "08_experimental_results" / "tables_supplementary"),
        (ROOT / "results" / "source_data", OUT / "08_experimental_results" / "source_data"),
    )
    for source, destination in extras:
        if source.exists():
            _copy_tree(source, destination)
    catalog_docs = (
        "README.md", "CAPTIONS.md", "MANUSCRIPT_HANDOFF.md", "CLAIM_SOURCES.csv", "FINAL_SCIENTIFIC_HANDOFF.md",
    )
    for name in catalog_docs:
        source = ROOT / "results" / name
        if source.is_file():
            _copy_file(source, OUT / "08_experimental_results" / "catalog" / name)
    docx = ROOT / "results" / "tables" / "Manuscript_Tables.docx"
    if docx.is_file():
        _copy_file(docx, OUT / "08_experimental_results" / "tables" / "Manuscript_Tables.docx")

    analysis_src = ROOT / "src" / "dart_ev" / "flagship"
    for name in ("final_revision_analysis.py", "final_revision_catalog.py", "dataset_v3.py"):
        _copy_file(analysis_src / name, OUT / "10_analysis_documentation" / name)

    print("copying trajectories")
    n_new = _copy_trajectories(
        ROOT / "tmp" / "final-revision-sumo",
        OUT / "03_traffic_simulation" / "held_out_trajectories" / "additional_realizations",
    )
    n_original = _copy_trajectories(
        ROOT / "tmp" / "reviewer-followup-sumo",
        OUT / "03_traffic_simulation" / "held_out_trajectories" / "original_held_out",
    )
    _write_text(
        OUT / "03_traffic_simulation" / "held_out_trajectories" / "README.md",
        "Held-out tripinfo and battery exports from the original follow-up and the ten additional realizations.\n"
        "Local machine paths were replaced. Other SUMO working files are retained only in the local experiment directories.\n"
        "Derived trajectory summaries are in `08_experimental_results/final_revision/analysis/trajectory_diagnostics.csv`.\n",
    )

    (OUT / "10_analysis_documentation").mkdir(parents=True, exist_ok=True)
    _docs(n_new, n_original)
    rows = _write_manifest(OUT)
    print("zipping", len(rows), "manifest rows")
    _zip_package(OUT, ZIP_PATH)
    report = _validate(OUT, ZIP_PATH)
    report["n_trajectory_files_additional"] = n_new
    report["n_trajectory_files_original"] = n_original
    report["base_release"] = str(BASE)
    report["historical_v1_preserved"] = V1.is_dir()
    report["n_manifest_rows"] = len(rows)
    _write_text(OUT / "VALIDATION.md", json.dumps(report, indent=2) + "\n")
    rows = _write_manifest(OUT)
    _zip_package(OUT, ZIP_PATH)
    final = _validate(OUT, ZIP_PATH)
    final["n_trajectory_files_additional"] = n_new
    final["n_trajectory_files_original"] = n_original
    final["n_manifest_rows"] = len(rows)
    if final["status"] != "ok":
        _write_text(OUT / "VALIDATION.md", json.dumps(final, indent=2) + "\n")
        raise SystemExit("V3 validation failed")
    print(json.dumps(final, indent=2))
    return final


def main():
    build()


if __name__ == "__main__":
    main()
