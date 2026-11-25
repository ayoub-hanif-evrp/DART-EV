import xml.etree.ElementTree as ET
from pathlib import Path

from dart_ev.traffic.simulate import _parse_summary_steps, parse_edgedata_to_bins


def test_parse_edgedata_intervals(tmp_path: Path):
    p = tmp_path / "ed.xml"
    root = ET.Element("meandata")
    iv = ET.SubElement(root, "interval", {"begin": "0", "end": "60"})
    ET.SubElement(iv, "edge", {"id": "e1", "traveltime": "12", "sampledSeconds": "30"})
    ET.ElementTree(root).write(p, encoding="utf-8")
    parsed = parse_edgedata_to_bins(p, 60)
    assert parsed["status"] == "ok"
    assert 0 in parsed["bins"]
    assert parsed["bins"][0]["e1"]["traveltime"] == 12.0


def test_parse_summary_final(tmp_path: Path):
    p = tmp_path / "sum.xml"
    root = ET.Element("summary")
    ET.SubElement(
        root,
        "step",
        {
            "time": "10",
            "inserted": "5",
            "arrived": "3",
            "teleports": "1",
            "collisions": "0",
        },
    )
    ET.ElementTree(root).write(p, encoding="utf-8")
    stats = _parse_summary_steps(p)
    assert stats["inserted_final"] == 5
    assert stats["teleports_max"] == 1