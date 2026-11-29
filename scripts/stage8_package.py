"""Archive local raw files and verify the complete compact release."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import subprocess
import sys
import tarfile

from PIL import Image

from dart_ev.stage7.common import read, require, save, sha
from dart_ev.stage8.inputs import OUT, REPORTS, ROOT, canonical_sha, preservation
from dart_ev.stage8.seal import RAW, require_lock

INDEX = OUT / "evidence_index.json"
ARCHIVES = RAW / "archives"


def archive():
    lock = require_lock()
    require(
        lock["go"] and (OUT / "fresh_outcomes.json").is_file(),
        "no completed fresh campaign to archive",
    )
    ARCHIVES.mkdir(parents=True, exist_ok=True)
    data = ARCHIVES / "stage8-sumo.tar.gz"
    ledger = ARCHIVES / "members.json"
    pending = data.with_suffix(".pending")
    local = [
        p for p in sorted(RAW.rglob("*")) if p.is_file() and ARCHIVES not in p.parents
    ]
    require(
        all(
            not p.is_symlink() and p.resolve().is_relative_to(RAW.resolve())
            for p in local
        ),
        "raw path escapes the isolated campaign",
    )
    indexed = {
        p.relative_to(RAW).as_posix(): {"bytes": p.stat().st_size, "sha256": sha(p)}
        for p in local
    }
    if data.exists():
        require(
            indexed == read(ledger),
            "local evidence changed against the existing archive",
        )
    else:
        require(not pending.exists(), "an incomplete Stage 8 archive exists")
        with (
            pending.open("wb") as target,
            gzip.GzipFile(
                fileobj=target, filename="", mode="wb", compresslevel=1, mtime=0
            ) as zipped,
            tarfile.open(fileobj=zipped, mode="w|") as bundle,
        ):
            for path in local:
                info = bundle.gettarinfo(path, arcname=path.relative_to(RAW).as_posix())
                info.uid = info.gid = info.mtime = 0
                info.uname = info.gname = ""
                with path.open("rb") as contents:
                    bundle.addfile(info, contents)
        save(ledger, indexed)
        pending.replace(data)
    count = set()
    with tarfile.open(data, "r|gz") as bundle:
        for item in bundle:
            require(
                item.isfile() and item.name in indexed and item.name not in count,
                "unexpected archive member",
            )
            expected = indexed[item.name]
            require(item.size == expected["bytes"], "archive length mismatch")
            with bundle.extractfile(item) as contents:
                require(
                    hashlib.file_digest(contents, "sha256").hexdigest()
                    == expected["sha256"],
                    "archive SHA mismatch",
                )
            count.add(item.name)
    require(count == indexed.keys(), "missing archive entries")
    save(
        OUT / "archive.json",
        {
            "archive": data.relative_to(ROOT).as_posix(),
            "bytes": data.stat().st_size,
            "sha256": sha(data),
            "members": len(count),
            "ledger": ledger.relative_to(ROOT).as_posix(),
            "ledger_sha256": sha(ledger),
            "verification": "Every member re-read and verified.",
        },
    )
    print("Verified raw archive with", len(count), "members", flush=True)


def inherited():
    proof = preservation()
    for key, args in (
        ("p5", ["scripts/stage5_1_p5_manifest.py", "--verify"]),
        ("p6", ["paper/stage5_1/build_tables.py", "--verify"]),
    ):
        proof[key] = subprocess.check_output(
            [sys.executable, *args], cwd=ROOT, text=True
        ).strip()
    require(
        proof == read(OUT / "preservation_before.json"), "inherited evidence changed"
    )
    save(OUT / "preservation_after.json", proof)
    print("Verified previous frozen stages and manuscript", flush=True)


def index(verify):
    sources = [
        p
        for root in (OUT, REPORTS)
        for p in root.rglob("*")
        if p.is_file() and p != INDEX and RAW not in p.parents
    ]
    added = [p for p in (ROOT / "scripts").glob("stage8_*.py")]
    entries = {
        p.relative_to(ROOT).as_posix(): canonical_sha(p)
        for p in sorted([*sources, *added])
    }
    if verify:
        require(
            read(INDEX)["files"] == entries, "compact file membership or hash differs"
        )
        print("Verified", len(entries), "Stage 8 compact files", flush=True)
        return
    figures = list((OUT / "figures").glob("*.png"))
    tables = list((OUT / "tables").glob("T*.md"))
    require(len(figures) == 6 and len(tables) == 6, "package is incomplete")
    for file in figures:
        with Image.open(file) as image:
            require(min(image.info["dpi"]) >= 300, "PNG resolution below 300 DPI")
        require(
            file.with_suffix(".pdf").read_bytes().startswith(b"%PDF"),
            "missing or invalid PDF",
        )
    require(
        all(
            table.with_suffix(".csv").exists() and table.with_suffix(".json").exists()
            for table in tables
        ),
        "numerical table version missing",
    )
    require(
        read(OUT / "audit.json")["status"]
        == read(OUT / "reproduction.json")["status"]
        == "PASS",
        "release audit or reproduction has not passed",
    )
    save(INDEX, {"files": entries, "lock_id": require_lock()["lock_id"]})
    print("Indexed", len(entries), "Stage 8 compact files", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("archive", "preservation", "index", "verify"))
    selected = parser.parse_args().phase
    phases = {
        "archive": archive,
        "preservation": inherited,
        "index": lambda: index(False),
        "verify": lambda: index(True),
    }
    phases[selected]()
