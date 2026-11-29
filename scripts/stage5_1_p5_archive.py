#!/usr/bin/env python3
"""Stream the entire frozen P4 archive against its independent external index."""

from __future__ import annotations

import argparse
import hashlib
import json
import tarfile
from pathlib import Path, PurePosixPath


def sha_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())


def audit_archive(path, index_path, output):
    index = json.loads(index_path.read_bytes())
    require(path.name == index["archive_name"] and path.stat().st_size == index["archive_bytes"], "archive size or name differs")
    archive_hash = sha_file(path)
    require(archive_hash == index["archive_sha256"], "complete archive SHA-256 differs")
    expected = index["members"]
    embedded, verified = None, {}
    with tarfile.open(path, "r|gz") as archive:
        for member in archive:
            name = member.name
            parsed = PurePosixPath(name)
            require(member.isfile() and not parsed.is_absolute() and ".." not in parsed.parts and "\\" not in name,
                    f"noncanonical archive member {name}")
            with archive.extractfile(member) as stream:
                if name == "index.json":
                    require(embedded is None, "duplicate archive index")
                    embedded = json.load(stream)
                    continue
                require(name not in verified and name in expected and expected[name]["bytes"] == member.size,
                        f"unexpected, repeated or differently sized member {name}")
                record = {"bytes": member.size, "sha256": hashlib.file_digest(stream, "sha256").hexdigest()}
                require(record == expected[name], f"archive member checksum differs: {name}")
                verified[name] = record
    require(verified == embedded == expected, "complete external and embedded inventories differ")
    result = {"status": "VERIFIED_FULL_P4_ARCHIVE", "archive_sha256": archive_hash, "archive_bytes": path.stat().st_size,
              "external_index_sha256": sha_file(index_path), "member_count": len(verified),
              "uncompressed_indexed_bytes": sum(item["bytes"] for item in verified.values()),
              "index_check_includes_every_member": True}
    save(output, result)
    print(result, flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive", type=Path, default=Path("results/stage5_1/raw/p4-confirmatory-v1/p4_full_raw_evidence.tar.gz"))
    cli.add_argument("--index", type=Path, default=Path("results/stage5_1/p4/full_archive_index.json"))
    cli.add_argument("--output", type=Path, default=Path("results/stage5_1/p5/full_archive_audit.json"))
    args = cli.parse_args()
    audit_archive(args.archive, args.index, args.output)
