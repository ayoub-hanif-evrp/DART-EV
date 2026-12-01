"""Recover the exact Casablanca-SUMO inputs from the public original ZIP."""

import gzip
import hashlib
import json
from pathlib import Path
import shutil
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "datasets/casablanca_sumo"
ARCHIVE = DATA / "raw/Casablanca-SUMO-v2.2.zip"
ZIP_SHA256 = "c1a6d34767749955d2b2c05c1bee41f73839d979176fabc46c7b94c6cd3556e4"
URL = "https://zenodo.org/records/21794792/files/Casablanca-SUMO-v2.2.zip"


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
    if not ARCHIVE.exists():
        stage = ARCHIVE.with_suffix(".partial")
        with urlopen(URL, timeout=45) as source, stage.open("wb") as target:
            shutil.copyfileobj(source, target)
        if checksum(stage) != ZIP_SHA256:
            raise ValueError("downloaded Casablanca source archive checksum mismatch")
        stage.replace(ARCHIVE)
    if checksum(ARCHIVE) != ZIP_SHA256:
        raise ValueError("local Casablanca source archive checksum mismatch")
    geometry = json.loads((DATA / "geometry.json").read_bytes())
    paths = {geometry["network"]: geometry["network_sha256"]} | {
        value: geometry["demand_sha256"][key] for key, value in geometry["demands"].items()
    }
    with ZipFile(ARCHIVE) as bundle:
        for path, sha in paths.items():
            name = path.split("/extracted/", 1)[1]
            destination = ROOT / path
            if not destination.exists():
                destination.parent.mkdir(parents=True, exist_ok=True)
                partial = destination.with_suffix(".partial")
                zipped = name + ".gz" if name.endswith(".net.xml") else name
                with bundle.open(zipped) as source, partial.open("wb") as target:
                    if zipped.endswith(".gz"):
                        with gzip.GzipFile(fileobj=source) as decompressed:
                            shutil.copyfileobj(decompressed, target)
                    else:
                        shutil.copyfileobj(source, target)
                if checksum(partial) != sha:
                    raise ValueError(f"incorrect source member {name}")
                partial.replace(destination)
            if checksum(destination) != sha:
                raise ValueError(f"local source member checksum mismatch: {name}")
        for name in ("LICENSE", "README.md", "CHECKSUMS.sha256", "CHANGELOG.md"):
            member = f"Casablanca-SUMO-v2.2/{name}"
            destination = DATA / "extracted" / member
            if not destination.exists():
                destination.write_bytes(bundle.read(member))
    print("Verified network, two original demand sources, archive and attribution")


if __name__ == "__main__":
    main()
