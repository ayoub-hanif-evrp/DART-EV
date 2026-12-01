"""Checksum the immutable compact evidence and manuscript files in the release."""

from pathlib import Path

from dart_ev.incremental.benchmark import load_protocol
from dart_ev.incremental.schema import checksum, digest, write


def main():
    root = Path(__file__).resolve().parents[1]
    _, protocol = load_protocol(root, "configs/experiment.yaml")
    folder = root / "results/final"
    paths = {
        *folder.glob("*.json"), *folder.glob("figures/*"), *folder.glob("tables/*"),
        *folder.glob("source/*"), *folder.glob("verification/*"),
        *(root / "paper").glob("*.tex"), *(root / "paper").glob("*.bib"),
        *(root / "paper").glob("*.md"), *(root / "paper").glob("*.pdf"),
    } - {folder / "output_manifest.json"}
    files = {path.relative_to(root).as_posix(): {"sha256": checksum(path), "bytes": path.stat().st_size}
             for path in sorted(paths) if path.is_file()}
    write(folder / "output_manifest.json", {"schema": 1, "protocol_sha256": digest(protocol), "files": files})
    print(f"Sealed {len(files)} compact artifacts")


if __name__ == "__main__":
    main()
