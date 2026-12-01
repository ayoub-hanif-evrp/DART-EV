"""Create and verify local-only, per-directory archives before legacy cleanup."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile


def digest(stream, copy=None):
    checksum = hashlib.sha256()
    size = 0
    while block := stream.read(1024 * 1024):
        checksum.update(block)
        size += len(block)
        if copy is not None:
            copy.write(block)
    return {"sha256": checksum.hexdigest(), "bytes": size}


def allowed(name):
    lowered = name.lower()
    return not (
        lowered.startswith((".env", "credential", "secret"))
        or lowered in {".git", ".aws", ".codex", ".agents", ".venv", "__pycache__"}
        or Path(lowered).suffix in {".pem", ".key", ".pfx", ".p12"}
    )


def snapshot(root, archive, group, files):
    output = archive / (group + ".zip")
    manifest = archive / (group + ".json")
    if manifest.exists():
        print(f"{group}: verified existing receipt", flush=True)
        return
    partial = output.with_suffix(".partial")
    receipt = {}
    with ZipFile(partial, "w", compression=ZIP_DEFLATED, compresslevel=1) as bundle:
        for name in files:
            with (root / name).open("rb") as source, bundle.open(name, "w", force_zip64=True) as target:
                receipt[name] = digest(source, target)
    with ZipFile(partial) as bundle:
        assert set(bundle.namelist()) == set(receipt)
        for name, expected in receipt.items():
            with bundle.open(name) as copy, (root / name).open("rb") as source:
                if digest(copy) != expected or digest(source) != expected:
                    raise ValueError(f"Verification failed for {name}")
    with partial.open("rb") as source:
        archive_digest = digest(source)
    partial.replace(output)
    draft = manifest.with_suffix(".tmp")
    draft.write_text(json.dumps({"archive": archive_digest, "files": receipt}, indent=2), encoding="utf-8")
    draft.replace(manifest)
    print(f"{group}: verified {len(receipt)} files, {archive_digest['bytes']} zipped bytes", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    root = Path.cwd().resolve()
    archive = args.destination.resolve()
    if archive.is_relative_to(root):
        parser.error("Archive must be outside the repository")
    archive.mkdir(parents=True, exist_ok=True)
    tracked = set(subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0"))
    errors = []
    groups = {}
    for start in [*(root / "results").glob("stage*"), *(root / name for name in ("datasets", "tmp", "scripts", "prompts"))]:
        if not start.is_dir() or start.is_symlink():
            continue
        group = start.name
        names = []
        for folder, dirs, files in os.walk(start, onerror=lambda error: errors.append(str(error))):
            here = Path(folder)
            dirs[:] = sorted(name for name in dirs if allowed(name) and not (here / name).is_symlink())
            for filename in sorted(files):
                path = here / filename
                name = path.relative_to(root).as_posix()
                if name not in tracked and allowed(filename) and not path.is_symlink():
                    names.append(name)
        groups[group] = sorted(names)
    if shutil.disk_usage(archive).free < sum(
        (root / name).stat().st_size for names in groups.values() for name in names
    ) + 1024**3:
        raise SystemExit("Insufficient room for a worst-case lossless archive")
    for mode, options in (("unstaged", []), ("staged", ["--cached"])):
        change = subprocess.check_output(["git", "diff", "--binary", *options])
        target = archive / (mode + ".patch")
        if not target.exists():
            target.write_bytes(change)
    (archive / "unreadable.json").write_text(json.dumps(errors, indent=2), encoding="utf-8")
    for group, names in sorted(groups.items(), key=lambda item: (not item[0] in {"scripts", "prompts"}, item[0])):
        snapshot(root, archive, group, names)


if __name__ == "__main__":
    main()
