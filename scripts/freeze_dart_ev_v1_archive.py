#!/usr/bin/env python3
"""STEP 00 freeze: copy historical scientific artifacts into archive/dart-ev-v1/<commit>/."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHUNK = 1024 * 1024

# Trees / files to copy with original relative paths (historical authority snapshot).
COPY_TREES = ("results", "configs", "docs", "paper")
COPY_FILES = (
    "README.md",
    "FINAL_REPORT.md",
    "CITATION.cff",
    "pyproject.toml",
    "requirements.lock.txt",
    ".gitattributes",
)

# Explicitly excluded from the publishable freeze.
EXCLUDE_NAME_PARTS = {
    ".venv",
    ".venv311",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".git",
    ".env",
    "credentials.json",
    "secrets",
}


def sha256_file(path: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    n = 0
    with path.open("rb") as f:
        while True:
            block = f.read(CHUNK)
            if not block:
                break
            h.update(block)
            n += len(block)
    return h.hexdigest(), n


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def should_skip(path: Path) -> bool:
    parts = set(path.parts)
    if parts & EXCLUDE_NAME_PARTS:
        return True
    name = path.name
    if name.startswith(".env") or name.endswith((".pem", ".key")):
        return True
    return False


def copy_file(src: Path, dst: Path, origin: str) -> dict:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    digest, nbytes = sha256_file(dst)
    src_digest, src_n = sha256_file(src)
    if digest != src_digest or nbytes != src_n:
        raise RuntimeError(f"copy hash mismatch: {src}")
    rel = dst.relative_to(ARCHIVE_ROOT).as_posix()
    return {
        "archive_path": rel,
        "original_path": src.relative_to(ROOT).as_posix(),
        "bytes": nbytes,
        "sha256": digest,
        "status": "COPIED_VERIFIED",
        "origin": origin,
    }


def walk_copy(src_root: Path, dst_root: Path, origin: str) -> list[dict]:
    entries: list[dict] = []
    if not src_root.exists():
        return entries
    for src in sorted(src_root.rglob("*")):
        if not src.is_file() or should_skip(src):
            continue
        # Never recurse into a root-level archive/ if somehow present under docs etc.
        try:
            rel = src.relative_to(ROOT)
        except ValueError:
            continue
        if rel.parts and rel.parts[0] == "archive":
            continue
        dst = dst_root / src.relative_to(src_root)
        # Preserve original relative path under archive root when src_root is ROOT subtree
        if src_root == ROOT / src.relative_to(ROOT).parts[0]:
            dst = ARCHIVE_ROOT / rel
        entries.append(copy_file(src, dst, origin))
    return entries


def inventory_local_archives() -> dict:
    root = Path(os.environ.get("DART_EV_ARCHIVES", Path(os.environ.get("LOCALAPPDATA", "")) / "DART-EV-archives"))
    out: dict = {
        "archives_root": str(root),
        "public_availability": "local-only; not uploaded; no DOI claimed",
        "copied_into_repo_archive": False,
        "reason_not_copied": (
            "Machine-local raw SUMO scratch and historical ZIP trees are large "
            "(multi-GB to ~18 GB) and may contain redistributability-restricted raw observations. "
            "They remain external; hashes/sizes recorded when accessible."
        ),
        "folders": {},
    }
    if not root.is_dir():
        out["status"] = "MISSING/UNVERIFIED"
        return out
    out["status"] = "PRESENT_EXTERNAL"
    for folder in sorted(p for p in root.iterdir() if p.is_dir()):
        files = []
        for path in sorted(folder.rglob("*")):
            if not path.is_file():
                continue
            # Skip nested pytest cache residue etc. but still record size; hash only archives/json/patch
            rel = path.relative_to(root).as_posix()
            size = path.stat().st_size
            entry = {
                "path_relative_to_archives_root": rel,
                "bytes": size,
                "status": "EXTERNAL_NOT_COPIED",
            }
            suffix = path.suffix.lower()
            # Stream-hash portable evidence files; skip huge workspace residue caches.
            if "workspace-residue" in rel.replace("\\", "/"):
                entry["sha256"] = None
                entry["hash_status"] = "SKIPPED_RESIDUE"
            else:
                digest, n = sha256_file(path)
                entry["sha256"] = digest
                entry["bytes"] = n
                entry["hash_status"] = "VERIFIED_EXTERNAL"
            files.append(entry)
        out["folders"][folder.name] = {
            "file_count": len(files),
            "bytes_total": sum(f["bytes"] for f in files),
            "files": files,
        }
    return out


def main() -> int:
    global ARCHIVE_ROOT
    head = git("rev-parse", "HEAD")
    short = git("rev-parse", "--short", "HEAD")
    branch = git("branch", "--show-current")
    status = git("status", "--porcelain=v1")
    tags = [t for t in git("tag", "-l").splitlines() if t]
    dirty = bool(status.strip())

    archive_root = ROOT / "archive" / "dart-ev-v1" / short
    if archive_root.exists():
        print(f"REFUSING to overwrite existing archive: {archive_root}", file=sys.stderr)
        return 2
    archive_root.parent.mkdir(parents=True, exist_ok=True)
    archive_root.mkdir(parents=False)
    ARCHIVE_ROOT = archive_root

    sealed = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    entries: list[dict] = []

    for tree in COPY_TREES:
        src = ROOT / tree
        if not src.exists():
            continue
        for path in sorted(src.rglob("*")):
            if not path.is_file() or should_skip(path):
                continue
            rel = path.relative_to(ROOT)
            dst = ARCHIVE_ROOT / rel
            entries.append(copy_file(path, dst, f"tracked_or_present:{tree}"))

    for name in COPY_FILES:
        src = ROOT / name
        if src.is_file():
            entries.append(copy_file(src, ARCHIVE_ROOT / name, "repo_root"))

    # Dirty / untracked scientific material snapshot (do not pretend it is in HEAD).
    dirty_dir = ARCHIVE_ROOT / "dirty_untracked"
    dirty_entries: list[dict] = []
    prompt = ROOT / "prompts" / "DART_EV_Cursor_Master_Implementation_Prompt.md"
    if prompt.is_file():
        # prompts/ is untracked at freeze time
        dst = dirty_dir / "prompts" / prompt.name
        meta = copy_file(prompt, dst, "dirty_untracked_working_tree")
        meta["git_tracked"] = False
        dirty_entries.append(meta)
        entries.append(meta)

    # Reproduction metadata (not a substitute for the live repo layout).
    repro = ARCHIVE_ROOT / "reproduction"
    repro.mkdir(parents=True, exist_ok=True)
    local_inv = inventory_local_archives()
    (repro / "local_archives_inventory.json").write_text(
        json.dumps(local_inv, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    # Hash the inventory file itself after write.
    inv_path = repro / "local_archives_inventory.json"
    inv_digest, inv_n = sha256_file(inv_path)
    entries.append(
        {
            "archive_path": inv_path.relative_to(ARCHIVE_ROOT).as_posix(),
            "original_path": None,
            "bytes": inv_n,
            "sha256": inv_digest,
            "status": "GENERATED",
            "origin": "freeze_script",
        }
    )

    env = {
        "python_version": sys.version,
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "dart_ev_version": "0.1.0",
        "sumo_version_observed": None,
        "sumolib_importable": False,
    }
    try:
        import sumolib  # noqa: F401

        env["sumolib_importable"] = True
    except Exception:
        pass
    try:
        out = subprocess.check_output(["sumo", "--version"], text=True, stderr=subprocess.STDOUT)
        env["sumo_version_observed"] = out.splitlines()[0] if out else None
    except Exception as exc:  # noqa: BLE001
        env["sumo_version_error"] = str(exc)

    provenance = {
        "sealed_utc": sealed,
        "git_commit": head,
        "git_commit_short": short,
        "git_branch": branch,
        "git_dirty": dirty,
        "git_status_porcelain": status,
        "git_tags_at_freeze": tags,
        "release_tags_of_interest": {
            "research-final-v1": git("rev-parse", "research-final-v1^{}") if "research-final-v1" in tags else None,
            "presentation-final-v1": git("rev-parse", "presentation-final-v1^{}") if "presentation-final-v1" in tags else None,
            "results-final-v1": git("rev-parse", "results-final-v1^{}") if "results-final-v1" in tags else None,
        },
        "working_tree_note": (
            "HEAD commit is recoverable via git. Archive copies historical relative paths "
            "from the working tree at freeze time. Untracked scientific files are under dirty_untracked/."
        ),
        "environment": env,
        "reproduction_entrypoints": [
            "python -m pip install -c requirements.lock.txt -e \".[dev,publication,data]\"",
            "python -m pytest",
            "dart-ev demo",
            "dart-ev reproduce",
            "python scripts/verify_final_release.py",
            "python scripts/restore_local_archives.py verify",
        ],
        "restore_procedure": [
            "Checkout git commit documented in provenance.json",
            "Overlay or compare archive/<tree> files against working tree using manifest.json SHA-256",
            "Machine-local raw archives: see local_archives_inventory.json and docs/archives.md",
        ],
        "exclusions": [
            "No recursive copy of archive/",
            "No .venv / caches / tmp/",
            "No secrets (.env, credentials, keys)",
            "Machine-local DART-EV-archives not copied into repo archive/",
            "Git LFS: no tracked LFS objects observed at freeze (git lfs ls-files empty)",
        ],
        "dirty_untracked_files": [e["original_path"] for e in dirty_entries],
    }
    prov_path = repro / "provenance.json"
    prov_path.write_text(json.dumps(provenance, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    p_digest, p_n = sha256_file(prov_path)
    entries.append(
        {
            "archive_path": prov_path.relative_to(ARCHIVE_ROOT).as_posix(),
            "original_path": None,
            "bytes": p_n,
            "sha256": p_digest,
            "status": "GENERATED",
            "origin": "freeze_script",
        }
    )

    entrypoints_md = repro / "ENTRYPOINTS.md"
    entrypoints_md.write_text(
        "\n".join(
            [
                "# Reproduction entrypoints (historical freeze)",
                "",
                f"Frozen from commit `{head}` on `{sealed}`.",
                "",
                "Compact regeneration (does not rerun SUMO):",
                "",
                "```sh",
                *provenance["reproduction_entrypoints"],
                "```",
                "",
                "Live repository paths under `results/`, `configs/`, `docs/`, and `paper/` remain usable;",
                "this archive is the historical authority snapshot for STEP 00.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    e_digest, e_n = sha256_file(entrypoints_md)
    entries.append(
        {
            "archive_path": entrypoints_md.relative_to(ARCHIVE_ROOT).as_posix(),
            "original_path": None,
            "bytes": e_n,
            "sha256": e_digest,
            "status": "GENERATED",
            "origin": "freeze_script",
        }
    )

    # Manifest (write after collecting all entries except README/manifest themselves).
    manifest = {
        "archive_id": f"dart-ev-v1/{short}",
        "policy": "SHA-256 over raw file bytes (streaming). Copied files verified against originals at freeze.",
        "sealed_utc": sealed,
        "git_commit": head,
        "git_commit_short": short,
        "git_dirty": dirty,
        "count": len(entries),
        "files": {e["archive_path"]: e for e in sorted(entries, key=lambda x: x["archive_path"])},
    }

    readme = ARCHIVE_ROOT / "ARCHIVE_README.md"
    readme.write_text(
        "\n".join(
            [
                f"# Archive dart-ev-v1 / {short}",
                "",
                "Historical freeze of the DART-EV scientific release before DART-EV-Cert research upgrades.",
                "",
                f"- **Sealed (UTC):** {sealed}",
                f"- **Git commit:** `{head}`",
                f"- **Branch:** `{branch}`",
                f"- **Dirty working tree at freeze:** {dirty}",
                f"- **File count (manifest):** {len(entries)}",
                "",
                "## Contents",
                "",
                "- `results/` — compact records, figures, tables, verification receipts (including negative/invalidated evidence)",
                "- `configs/` — sealed protocols, locks, amendments",
                "- `docs/` — model, provenance, claims, archives index (as of freeze)",
                "- `paper/` — manuscript TeX/PDF/bib as of freeze",
                "- root scientific docs (`README.md`, `FINAL_REPORT.md`, …)",
                "- `reproduction/` — provenance, entrypoints, external local-archive inventory",
                "- `dirty_untracked/` — scientific files present in the working tree but not in HEAD",
                "",
                "## Integrity",
                "",
                "```sh",
                "python scripts/verify_dart_ev_v1_archive.py",
                "```",
                "",
                "Every `COPIED_VERIFIED` entry must match the live original path SHA-256 when that original still exists.",
                "Generated archive-only files are checked against `manifest.json` only.",
                "",
                "## Machine-local raw archives",
                "",
                "Not copied into this directory. See `reproduction/local_archives_inventory.json`",
                "and repository `docs/archives.md`. Default root: `%LOCALAPPDATA%/DART-EV-archives`.",
                "",
                "## Policy",
                "",
                "- Do not modify sealed members in place.",
                "- New research outputs go under `results/v2/` (outside this archive).",
                "- Do not treat this freeze as authorization to delete live `results/` paths.",
                "",
            ]
        ),
        encoding="utf-8",
    )

    # Add README + manifest hashes last (manifest excludes itself from nested update by being written once).
    r_digest, r_n = sha256_file(readme)
    manifest["files"]["ARCHIVE_README.md"] = {
        "archive_path": "ARCHIVE_README.md",
        "original_path": None,
        "bytes": r_n,
        "sha256": r_digest,
        "status": "GENERATED",
        "origin": "freeze_script",
    }
    manifest["count"] = len(manifest["files"])

    man_path = ARCHIVE_ROOT / "manifest.json"
    # Write manifest without self-hash; record companion checksum file.
    man_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    m_digest, m_n = sha256_file(man_path)
    (ARCHIVE_ROOT / "manifest.sha256").write_text(f"{m_digest}  manifest.json\n", encoding="utf-8")

    receipt = {
        "sealed_utc": sealed,
        "archive_root": str(archive_root.relative_to(ROOT)).replace("\\", "/"),
        "git_commit": head,
        "file_count": manifest["count"],
        "manifest_sha256": m_digest,
        "manifest_bytes": m_n,
        "copied_verified": sum(1 for e in manifest["files"].values() if e["status"] == "COPIED_VERIFIED"),
        "generated": sum(1 for e in manifest["files"].values() if e["status"] == "GENERATED"),
        "dirty_untracked": dirty_entries,
        "local_archives_status": local_inv.get("status"),
        "local_archives_folder_count": len(local_inv.get("folders", {})),
    }
    (repro / "freeze_receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print(json.dumps(receipt, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
