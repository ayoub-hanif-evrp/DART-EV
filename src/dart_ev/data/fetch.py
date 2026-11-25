"""Download and extract Stage 1 datasets."""
from __future__ import annotations

import hashlib
import json
import logging
import zipfile
from pathlib import Path
from typing import Any

import requests
import yaml

from dart_ev.data.manifest import file_record, load_manifest, save_manifest
from dart_ev.paths import config_path, datasets_dir, project_root, resolve_data_path
from dart_ev.util.atomic_io import atomic_write_json, is_complete, write_success_marker
from dart_ev.util.hashing import sha256_file

logger = logging.getLogger(__name__)

ZENODO_API = "https://zenodo.org/api/records/21794792"
ZENODO_ZIP_NAME = "Casablanca-SUMO-v2.2.zip"
ZENODO_ZIP_MD5 = "282af17dc67e33fbfd10e0f5dc893534"
MENDELEY_LANDING = "https://data.mendeley.com/datasets/8hj76bpzpv/1"


def load_stage1_config() -> dict[str, Any]:
    with config_path().open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def _md5_file(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _download(url: str, dest: Path, force: bool = False) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file() and not force:
        logger.info("Skip download (exists): %s", dest)
        return
    logger.info("Downloading %s -> %s", url, dest)
    with requests.get(url, stream=True, timeout=600) as r:
        r.raise_for_status()
        with dest.open("wb") as out:
            for chunk in r.iter_content(chunk_size=1 << 20):
                if chunk:
                    out.write(chunk)


def _safe_extract_zip(archive: Path, dest_dir: Path) -> None:
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_resolved = dest_dir.resolve()
    with zipfile.ZipFile(archive) as zf:
        for info in zf.infolist():
            target = (dest_dir / info.filename).resolve()
            if not str(target).startswith(str(dest_resolved)):
                raise ValueError(f"Zip path traversal blocked: {info.filename}")
            zf.extract(info, dest_dir)


def fetch_casablanca_sumo(force: bool = False) -> dict[str, Any]:
    cfg = load_stage1_config()
    out_root = datasets_dir() / "casablanca_sumo"
    raw_dir = out_root / "raw"
    extract_dir = out_root / "extracted"
    marker = out_root / "fetch_sumo.complete.json"

    if marker.is_file() and not force:
        logger.info("Casablanca-SUMO fetch already complete")
        return json.loads(marker.read_text(encoding="utf-8"))

    meta_path = datasets_dir() / "manifests" / "zenodo_21794792_metadata.json"
    if meta_path.is_file():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    else:
        meta = requests.get(ZENODO_API, timeout=60).json()
        meta_path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(meta_path, meta)

    file_url = None
    for item in meta.get("files", []):
        if item.get("key") == ZENODO_ZIP_NAME:
            file_url = item.get("links", {}).get("self")
            break
    if not file_url:
        raise RuntimeError(f"Could not find {ZENODO_ZIP_NAME} in Zenodo metadata")

    zip_path = raw_dir / ZENODO_ZIP_NAME
    _download(file_url, zip_path, force=force)

    md5 = _md5_file(zip_path)
    if md5.lower() != ZENODO_ZIP_MD5.lower():
        raise ValueError(f"Zenodo zip MD5 mismatch: got {md5}, expected {ZENODO_ZIP_MD5}")

    _safe_extract_zip(zip_path, extract_dir)

    net_xml = resolve_data_path(cfg["paths"]["sumo_network_xml"])
    net_gz = resolve_data_path(cfg["paths"]["sumo_network_gz"])
    net_path = net_xml if net_xml.is_file() else net_gz
    if not net_path.is_file():
        raise FileNotFoundError(f"Network not found after extract: {net_path}")

    net_sha = sha256_file(net_xml) if net_xml.is_file() else None
    expected = cfg["paths"]["expected_net_sha256"]
    if net_xml.is_file() and net_sha != expected:
        logger.warning("Network SHA256 differs from expected: %s vs %s", net_sha, expected)

    files = [file_record(zip_path, role="raw", upstream_checksum=ZENODO_ZIP_MD5)]
    if net_xml.is_file():
        files.append(file_record(net_xml, role="extracted"))
    save_manifest(
        "casablanca_sumo_v2_2",
        url=meta.get("links", {}).get("self"),
        license_info="CC BY 4.0",
        files=files,
        extra={"network_sha256": net_sha, "expected_network_sha256": expected},
    )

    summary = {
        "status": "ok",
        "zip": str(zip_path),
        "extracted": str(extract_dir),
        "network_sha256": net_sha,
    }
    write_success_marker(marker, summary)
    atomic_write_json(marker, summary)
    return summary


def fetch_traffic_workbook(force: bool = False) -> dict[str, Any]:
    """Fetch Mendeley traffic workbook when a direct URL is configured or present locally."""
    raw_dir = datasets_dir() / "casablanca_traffic" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    marker = raw_dir / "fetch_traffic.complete.json"

    local = list(raw_dir.glob("*.xlsx")) + list(raw_dir.glob("*.xls"))
    if local and not force:
        rec = file_record(local[0], role="raw")
        save_manifest(
            "casablanca_traffic_workbook",
            url=MENDELEY_LANDING,
            license_info="CC BY 4.0",
            files=[rec],
            extra={"note": "pre-existing local download"},
        )
        return {"status": "ok", "path": str(local[0]), "source": "local"}

    url_file = raw_dir / "download_url.txt"
    if not url_file.is_file():
        save_manifest(
            "casablanca_traffic_workbook",
            url=MENDELEY_LANDING,
            license_info="CC BY 4.0",
            files=[],
            extra={
                "status": "pending",
                "instructions": (
                    "Place official Mendeley workbook under datasets/casablanca_traffic/raw/ "
                    "or add download_url.txt with a permitted direct URL, then re-run fetch."
                ),
            },
        )
        return {"status": "pending", "landing": MENDELEY_LANDING}

    url = url_file.read_text(encoding="utf-8").strip()
    dest = raw_dir / "casablanca_traffic_workbook.xlsx"
    _download(url, dest, force=force)
    save_manifest(
        "casablanca_traffic_workbook",
        url=url,
        license_info="CC BY 4.0",
        files=[file_record(dest, role="raw")],
    )
    write_success_marker(marker, {"path": str(dest)})
    return {"status": "ok", "path": str(dest)}


def fetch_charging(force: bool = False) -> dict[str, Any]:
    from dart_ev.data.charging import acquire_charging_inventory

    return acquire_charging_inventory(force=force)


def fetch_vehicle_specs(force: bool = False) -> dict[str, Any]:
    from dart_ev.data.vehicles import ensure_vehicle_spec_files

    return ensure_vehicle_spec_files(force=force)


def fetch_all(force: bool = False) -> dict[str, Any]:
    results = {
        "sumo": fetch_casablanca_sumo(force=force),
        "traffic": fetch_traffic_workbook(force=force),
        "charging": fetch_charging(force=force),
        "vehicles": fetch_vehicle_specs(force=force),
    }
    out = project_root() / "results" / "stage1" / "data_fetch_summary.json"
    atomic_write_json(out, results)
    return results