from pathlib import Path

from dart_ev.flagship.manuscript_gallery import check


ROOT = Path(__file__).resolve().parents[1]


def test_manuscript_catalog_protected_values():
    errors = check(ROOT / "results")
    assert errors == []
