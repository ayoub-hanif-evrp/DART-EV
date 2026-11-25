import io
import zipfile
from pathlib import Path

import pytest

from dart_ev.data.fetch import _safe_extract_zip


def test_zip_path_traversal_blocked(tmp_path: Path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zi = zipfile.ZipInfo("../evil.txt")
        zf.writestr(zi, "bad")
    arc = tmp_path / "a.zip"
    arc.write_bytes(buf.getvalue())
    with pytest.raises(ValueError, match="traversal"):
        _safe_extract_zip(arc, tmp_path / "out")