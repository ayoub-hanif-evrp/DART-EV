from pathlib import Path

from dart_ev.util.atomic_io import atomic_write_json, is_complete, write_success_marker
from dart_ev.util.hashing import sha256_text, stable_json_hash


def test_sha256_stable():
    assert sha256_text("a") == sha256_text("a")
    assert sha256_text("a") != sha256_text("b")


def test_atomic_write_and_marker(tmp_path: Path):
    p = tmp_path / "out.json"
    atomic_write_json(p, {"x": 1})
    assert p.is_file()
    write_success_marker(p, {"y": 2})
    assert is_complete(p)
    assert stable_json_hash({"b": 1, "a": 2}) == stable_json_hash({"a": 2, "b": 1})