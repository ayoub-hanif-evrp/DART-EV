"""Configured simulation horizon vs sparse edgeData observation coverage."""
from __future__ import annotations

import json
import logging
import math
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from dart_ev.paths import project_root
from dart_ev.traffic.costs import IntervalRecord

logger = logging.getLogger(__name__)


def load_stage5_config() -> dict[str, Any]:
    path = project_root() / "configs" / "stage5.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


@dataclass
class HorizonMetadata:
    """Distinguish configured SUMO horizon from last positive-sampled interval."""

    configured_begin_s: float
    configured_end_s: float
    bin_seconds: int
    persist_empty_bins: bool
    last_positive_sample_begin_s: float | None = None
    last_positive_sample_end_s: float | None = None
    n_positive_sample_bins: int = 0
    n_interval_boundaries_persisted: int = 0
    n_positive_edge_records: int = 0
    source_path: str | None = None

    @property
    def effective_censor_horizon_s(self) -> float:
        """Use configured end for censoring; not the sparse parser tail."""
        return float(self.configured_end_s)

    @property
    def observed_cost_horizon_end_s(self) -> float:
        if self.last_positive_sample_end_s is not None:
            return float(self.last_positive_sample_end_s)
        return 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "configured_begin_s": self.configured_begin_s,
            "configured_end_s": self.configured_end_s,
            "bin_seconds": self.bin_seconds,
            "persist_empty_bins": self.persist_empty_bins,
            "last_positive_sample_begin_s": self.last_positive_sample_begin_s,
            "last_positive_sample_end_s": self.last_positive_sample_end_s,
            "n_positive_sample_bins": self.n_positive_sample_bins,
            "n_interval_boundaries_persisted": self.n_interval_boundaries_persisted,
            "n_positive_edge_records": self.n_positive_edge_records,
            "effective_censor_horizon_s": self.effective_censor_horizon_s,
            "observed_cost_horizon_end_s": self.observed_cost_horizon_end_s,
            "source_path": self.source_path,
        }


def horizon_from_config(cfg: dict[str, Any] | None = None) -> HorizonMetadata:
    cfg = cfg or load_stage5_config()
    sim = cfg.get("simulation", {})
    begin = float(sim.get("begin_s", 0.0))
    end = float(sim.get("total_horizon_s", 7200))
    return HorizonMetadata(
        configured_begin_s=begin,
        configured_end_s=end,
        bin_seconds=int(sim.get("bin_seconds", sim.get("edgedata_period_s", 60))),
        persist_empty_bins=bool(sim.get("persist_empty_bins", True)),
    )


def _interval_begin_end(elem: ET.Element, bin_seconds: int) -> tuple[int, int]:
    begin = int(float(elem.attrib.get("begin", elem.attrib.get("start", 0))))
    end_attr = elem.attrib.get("end")
    end = int(float(end_attr)) if end_attr is not None else begin + bin_seconds
    return begin, end


def parse_edgedata_with_horizon(
    edgedata_path: Path,
    *,
    horizon: HorizonMetadata | None = None,
    cfg: dict[str, Any] | None = None,
) -> tuple[dict[int, dict[str, IntervalRecord]], HorizonMetadata]:
    """Parse edgeData retaining empty intervals when persist_empty_bins is set.

    Returns interval_table suitable for EdgeCostModel(interval_table=...)
    and metadata separating configured vs last-positive-sample horizons.
    """
    horizon = horizon or horizon_from_config(cfg)
    cfg = cfg or load_stage5_config()
    bin_seconds = horizon.bin_seconds
    horizon.source_path = str(edgedata_path)

    sparse_positive: dict[int, dict[str, IntervalRecord]] = {}
    interval_boundaries: dict[int, tuple[int, int]] = {}

    if not edgedata_path.is_file():
        if horizon.persist_empty_bins:
            b = int(horizon.configured_begin_s)
            while b < horizon.configured_end_s:
                interval_boundaries[b] = (b, b + bin_seconds)
                b += bin_seconds
        horizon.n_interval_boundaries_persisted = len(interval_boundaries)
        return _materialize_table(sparse_positive, interval_boundaries, bin_seconds), horizon

    context = ET.iterparse(edgedata_path, events=("end",))
    for _event, elem in context:
        if elem.tag != "interval":
            continue
        begin, end = _interval_begin_end(elem, bin_seconds)
        bin_id = (begin // bin_seconds) * bin_seconds
        interval_boundaries[bin_id] = (begin, end)
        edge_map: dict[str, IntervalRecord] = {}
        for edge in elem.findall("edge"):
            eid = edge.attrib.get("id")
            if not eid:
                continue
            sampled = float(edge.attrib.get("sampledSeconds") or edge.attrib.get("entered") or 0.0)
            if sampled <= 0:
                continue
            tt = edge.attrib.get("traveltime")
            speed = edge.attrib.get("speed")
            edge_map[eid] = IntervalRecord(
                begin=begin,
                end=end,
                traveltime=float(tt) if tt else float("nan"),
                sampled_seconds=sampled,
                speed=float(speed) if speed else float("nan"),
            )
        if edge_map:
            sparse_positive.setdefault(bin_id, {}).update(edge_map)
        elem.clear()

    if horizon.persist_empty_bins:
        b = int(horizon.configured_begin_s)
        end_cfg = int(horizon.configured_end_s)
        while b < end_cfg:
            if b not in interval_boundaries:
                interval_boundaries[b] = (b, b + bin_seconds)
            b += bin_seconds

    if sparse_positive:
        last_begin = max(sparse_positive.keys())
        recs = sparse_positive[last_begin]
        ends = [r.end for r in recs.values()]
        horizon.last_positive_sample_begin_s = float(last_begin)
        horizon.last_positive_sample_end_s = float(max(ends)) if ends else float(last_begin + bin_seconds)
        horizon.n_positive_sample_bins = len(sparse_positive)
        horizon.n_positive_edge_records = sum(len(v) for v in sparse_positive.values())

    horizon.n_interval_boundaries_persisted = len(interval_boundaries)
    table = _materialize_table(sparse_positive, interval_boundaries, bin_seconds)
    return table, horizon


def _materialize_table(
    sparse_positive: dict[int, dict[str, IntervalRecord]],
    boundaries: dict[int, tuple[int, int]],
    bin_seconds: int,
) -> dict[int, dict[str, IntervalRecord]]:
    """Merge sparse positives with empty-bin shells for every persisted boundary."""
    out: dict[int, dict[str, IntervalRecord]] = {}
    for bin_id in sorted(boundaries.keys()):
        begin, end = boundaries[bin_id]
        edges = dict(sparse_positive.get(bin_id, {}))
        if not edges:
            out[bin_id] = {}
            continue
        normalized: dict[str, IntervalRecord] = {}
        for eid, rec in edges.items():
            normalized[eid] = IntervalRecord(
                begin=begin,
                end=end,
                traveltime=rec.traveltime,
                sampled_seconds=rec.sampled_seconds,
                speed=rec.speed,
            )
        out[bin_id] = normalized
    if not boundaries and sparse_positive:
        return sparse_positive
    return out


def last_positive_sample_horizon(
    interval_table: dict[int, dict[str, IntervalRecord]],
    bin_seconds: int = 60,
) -> tuple[float, float]:
    positive_bins = [
        b
        for b, edges in interval_table.items()
        if any(rec.sampled_seconds > 0 and rec.valid for rec in edges.values())
    ]
    if not positive_bins:
        return 0.0, 0.0
    last = max(positive_bins)
    recs = interval_table[last]
    pos = [r for r in recs.values() if r.sampled_seconds > 0 and r.valid]
    if pos:
        return float(last), float(max(r.end for r in pos))
    return float(last), float(last + bin_seconds)


def write_horizon_sidecar(meta_path: Path, horizon: HorizonMetadata) -> None:
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    meta_path.write_text(json.dumps(horizon.to_dict(), indent=2) + "\n", encoding="utf-8")