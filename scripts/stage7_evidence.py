"""Build and independently digest the local raw bundle and compact evidence index."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import tarfile
from datetime import UTC, datetime

from dart_ev.stage7.common import OUTPUT, RAW, ROOT, read, require, save, sha

ARCHIVE = RAW / "archives"
TARBALL = ARCHIVE / "stage7-sumo-evidence.tar.gz"
MEMBERS = ARCHIVE / "stage7-sumo-evidence.members.json"
MANIFEST = OUTPUT / "raw_archive.json"
INDEX = OUTPUT / "evidence_index.json"
EVIDENCE_ROOTS = {"engineering","screen-v1","panel-v1","panel-v2","demands","evaluation-started.json"}


def raw_paths():
    for path in sorted(RAW.rglob("*")):
        if path.relative_to(RAW).parts[0] in EVIDENCE_ROOTS and path.is_file():
            require(not path.is_symlink() and path.resolve().is_relative_to(RAW.resolve()),
                    f"raw evidence path escapes workspace: {path}")
            yield path


def check_archive(expected):
    seen = set()
    with tarfile.open(TARBALL, "r|gz") as archive:
        for member in archive:
            require(member.isfile() and member.name in expected and member.name not in seen,
                    f"unexpected archive member {member.name}")
            wanted = expected[member.name]
            with archive.extractfile(member) as stream:
                found = hashlib.file_digest(stream, "sha256").hexdigest()
            require(member.size==wanted["bytes"] and found==wanted["sha256"],f"raw archive hash differs: {member.name}")
            seen.add(member.name)
    require(seen==expected.keys(),"raw archive membership incomplete")
    return len(seen)


def archive_raw():
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    if TARBALL.is_file():
        require(MEMBERS.is_file(),"raw bundle exists without its member ledger")
        expected=read(MEMBERS)
        require({p.relative_to(RAW).as_posix() for p in raw_paths()}==expected.keys(),
                "archive membership differs from live evidence")
    else:
        pending=TARBALL.with_suffix(".partial")
        require(not pending.exists(), "an interrupted archive is present; inspect the retained partial archive")
        paths=list(raw_paths())
        require(paths,"no raw evidence to archive")
        expected={p.relative_to(RAW).as_posix():{"bytes":p.stat().st_size,"sha256":sha(p)} for p in paths}
        with (
            pending.open("wb") as binstream,
            gzip.GzipFile(fileobj=binstream,mode="wb",compresslevel=1,mtime=0) as zipped,
            tarfile.open(fileobj=zipped,mode="w|",format=tarfile.PAX_FORMAT) as tar,
        ):
            for path in paths:
                name=path.relative_to(RAW).as_posix()
                item=tar.gettarinfo(path,arcname=name)
                item.uid=item.gid=0
                item.uname=item.gname=""
                item.mtime=0
                with path.open("rb") as source:
                    tar.addfile(item,source)
        save(MEMBERS,expected)
        pending.replace(TARBALL)
    count=check_archive(expected)
    entry={"archive":TARBALL.relative_to(ROOT).as_posix(),"sha256":sha(TARBALL),"bytes":TARBALL.stat().st_size,
           "members":count,"raw_bytes":sum(x["bytes"] for x in expected.values()),
           "member_index":MEMBERS.relative_to(ROOT).as_posix(),"member_index_sha256":sha(MEMBERS),
           "verification":"all tar member SHA-256 and sizes re-read and matched",
           "utc":datetime.now(UTC).isoformat(),"scope":"full available Stage 7 raw tree, including failed attempts; local"}
    save(MANIFEST,entry)
    print(entry,flush=True)


def entries():
    prefixes=(OUTPUT,ROOT/"reports/stage7")
    return {p.relative_to(ROOT).as_posix():{"sha256":sha(p),"bytes":p.stat().st_size}
            for prefix in prefixes for p in sorted(prefix.rglob("*"))
            if p.is_file() and RAW not in p.parents and p!=INDEX}


def index(verify):
    files=entries()
    if verify:
        require(read(INDEX)["files"]==files,"compact bundle membership or content changed")
        print(f"Verified {len(files)} compact files.",flush=True)
        return
    lock=read(OUTPUT/"lock.json") if (OUTPUT/"lock.json").is_file() else {}
    save(INDEX,{"files":files,"scope":"Stage 7 compact outputs and reports","lock_id":lock.get("lock_id"),
                "indexed_files":len(files)})
    print(f"Indexed {len(files)} compact files.",flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["archive","index","verify"])
    action=parser.parse_args().action
    if action=="archive":
        archive_raw()
    else:
        index(action=="verify")


if __name__=="__main__":
    main()
