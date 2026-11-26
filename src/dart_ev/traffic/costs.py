"""Free-flow, causal persistence snapshot, and realized interval edge travel times.

Stage 2 semantics (Prompt 02 §2.1):
- Causal policies use only completed intervals with end <= decision as_of.
- Causal traversal does NOT advance information along the route (frozen snapshot).
- Realized evaluation uses the interval containing entry time (begin <= t < end).
- Missing observations fall back to free-flow only when flagged as imputed.
"""
from __future__ import annotations

import logging
import math
import pickle
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from dart_ev.network.graph import EdgeMeta, NetworkGraph

logger = logging.getLogger(__name__)


@dataclass
class IntervalRecord:
    begin: int
    end: int
    traveltime: float
    sampled_seconds: float
    speed: float = float("nan")

    @property
    def valid(self) -> bool:
        return (
            self.sampled_seconds > 0
            and math.isfinite(self.traveltime)
            and self.traveltime > 0
        )


@dataclass
class LegCost:
    edge_id: str
    depart_t: float
    arrival_t: float
    travel_time_s: float
    distance_m: float
    imputed: bool
    source: str
    interval_begin: int | None = None
    interval_end: int | None = None


@dataclass
class PathTraversal:
    legs: list[LegCost]
    total_time_s: float
    total_distance_m: float
    imputed_fraction: float
    status: str = "ok"


@dataclass
class ForecastSnapshot:
    """Frozen persistence forecast available at decision time as_of."""

    as_of: float
    bin_seconds: int
    # edge_id -> IntervalRecord from latest completed interval ending <= as_of
    values: dict[str, IntervalRecord] = field(default_factory=dict)
    allowed_interval_ids: list[tuple[int, int]] = field(default_factory=list)
    version: str = "persistence_v2"

    def travel_time(self, edge_id: str, free_flow_s: float) -> tuple[float, bool, IntervalRecord | None]:
        rec = self.values.get(edge_id)
        if rec is None or not rec.valid:
            return free_flow_s, True, rec
        return rec.traveltime, False, rec


class EdgeCostModel:
    """Edge travel times with separated causal forecast vs realized evaluation."""

    def __init__(
        self,
        graph: NetworkGraph,
        scenario_bins: dict[int, dict[str, dict[str, float]]] | None = None,
        bin_seconds: int = 60,
        free_flow_fallback: bool = True,
        *,
        interval_table: dict[int, dict[str, IntervalRecord]] | None = None,
    ):
        self.graph = graph
        self.bin_seconds = bin_seconds
        self.free_flow_fallback = free_flow_fallback
        # Normalized: begin -> edge_id -> IntervalRecord (end = begin + bin_seconds)
        if interval_table is not None:
            self.intervals = interval_table
        else:
            self.intervals = self._normalize_legacy_bins(scenario_bins or {}, bin_seconds)
        self._bin_starts = sorted(self.intervals.keys())
        # Back-compat attribute used by older callers/tests
        self.scenario_bins = {
            b: {
                eid: {
                    "traveltime": rec.traveltime,
                    "sampledSeconds": rec.sampled_seconds,
                    "speed": rec.speed,
                    "begin": rec.begin,
                    "end": rec.end,
                }
                for eid, rec in edges.items()
            }
            for b, edges in self.intervals.items()
        }

    @staticmethod
    def _normalize_legacy_bins(
        bins: dict[int, dict[str, dict[str, float]]],
        bin_seconds: int,
    ) -> dict[int, dict[str, IntervalRecord]]:
        out: dict[int, dict[str, IntervalRecord]] = {}
        for begin, edges in bins.items():
            b = int(begin)
            end = b + bin_seconds
            out[b] = {}
            for eid, rec in edges.items():
                out[b][eid] = IntervalRecord(
                    begin=b,
                    end=int(rec.get("end", end)),
                    traveltime=float(rec.get("traveltime", float("nan"))),
                    sampled_seconds=float(rec.get("sampledSeconds", 0.0)),
                    speed=float(rec.get("speed", float("nan"))),
                )
        return out

    def _free_flow(self, meta: EdgeMeta) -> float:
        return meta.free_flow_time_s

    def build_snapshot(self, as_of: float, *, max_age_s: float | None = None) -> ForecastSnapshot:
        """Persistence forecast: latest completed interval per edge with end <= as_of.

        If max_age_s is set, discard observations older than (as_of - end) > max_age_s
        (Stage 3 primary: 300 s). Stale ages fall through to free-flow via missing values.
        """
        values: dict[str, IntervalRecord] = {}
        allowed: list[tuple[int, int]] = []
        for begin in self._bin_starts:
            edges = self.intervals[begin]
            sample = next(iter(edges.values()), None)
            end = sample.end if sample else begin + self.bin_seconds
            if end > as_of:
                continue
            if max_age_s is not None and (as_of - end) > max_age_s:
                continue
            allowed.append((begin, end))
            for eid, rec in edges.items():
                values[eid] = rec
        return ForecastSnapshot(
            as_of=float(as_of),
            bin_seconds=self.bin_seconds,
            values=values,
            allowed_interval_ids=allowed,
            version=f"persistence_v3_age_{max_age_s}",
        )

    def _causal_tt(self, edge_id: str, t: float) -> tuple[float, bool]:
        """Causal lookup at clock t: only intervals with end <= t (completed)."""
        meta = self.graph.edges.get(edge_id)
        if meta is None:
            return float("nan"), True
        snap = self.build_snapshot(t)
        tt, imputed, _ = snap.travel_time(edge_id, self._free_flow(meta))
        if imputed and not self.free_flow_fallback:
            return float("nan"), True
        return tt, imputed

    def _realized_tt(self, edge_id: str, t: float) -> tuple[float, bool, IntervalRecord | None]:
        """Interval containing entry time: begin <= t < end. No future nearest fill."""
        meta = self.graph.edges.get(edge_id)
        if meta is None:
            return float("nan"), True, None
        if not self._bin_starts:
            return self._free_flow(meta), True, None
        for begin in reversed(self._bin_starts):
            rec = self.intervals[begin].get(edge_id)
            if rec is None:
                continue
            if rec.begin <= t < rec.end:
                if rec.valid:
                    return rec.traveltime, False, rec
                # Invalid observation in containing interval → imputed free-flow
                return self._free_flow(meta), True, rec
        # No containing interval → last completed with end <= t (age-capped by availability)
        last: IntervalRecord | None = None
        for begin in reversed(self._bin_starts):
            rec = self.intervals[begin].get(edge_id)
            if rec is None:
                continue
            if rec.end <= t and rec.valid:
                last = rec
                break
        if last is not None:
            return last.traveltime, True, last  # age-fallback flagged imputed
        return self._free_flow(meta), True, None

    def _retrospective_tt(self, edge_id: str, t: float) -> tuple[float, bool]:
        """Realized evaluation alias (no nearest-future borrow)."""
        tt, imputed, _ = self._realized_tt(edge_id, t)
        return tt, imputed

    def traverse(
        self,
        edges: list[str],
        depart_t: float,
        *,
        mode: str = "causal",
        snapshot: ForecastSnapshot | None = None,
    ) -> PathTraversal:
        """Traverse a path.

        Modes:
        - free_flow: static free-flow times
        - causal / snapshot: frozen ForecastSnapshot at depart_t (or provided snapshot);
          lookup does not advance information with arrival time
        - realized / retrospective: interval containing each edge entry time
        """
        t = depart_t
        legs: list[LegCost] = []
        imputed_time = 0.0
        total_time = 0.0
        total_dist = 0.0

        if mode in {"causal", "snapshot"}:
            snap = snapshot or self.build_snapshot(depart_t)
            info_mode = "causal_snapshot"
        else:
            snap = None
            info_mode = mode

        for eid in edges:
            meta = self.graph.edges.get(eid)
            if meta is None:
                return PathTraversal([], 0.0, 0.0, 1.0, status=f"unknown_edge:{eid}")
            ibegin = iend = None
            if mode == "free_flow":
                tt, imp = self._free_flow(meta), False
                src = "free_flow"
            elif mode in {"causal", "snapshot"}:
                assert snap is not None
                tt, imp, rec = snap.travel_time(eid, self._free_flow(meta))
                if imp and not self.free_flow_fallback:
                    return PathTraversal(legs, total_time, total_dist, 1.0, status="missing_observation")
                src = info_mode
                if rec is not None:
                    ibegin, iend = rec.begin, rec.end
            elif mode in {"realized", "retrospective"}:
                tt, imp, rec = self._realized_tt(eid, t)
                src = "realized"
                if rec is not None:
                    ibegin, iend = rec.begin, rec.end
            else:
                return PathTraversal([], 0.0, 0.0, 1.0, status=f"unknown_mode:{mode}")

            if not math.isfinite(tt) or tt <= 0:
                return PathTraversal(legs, total_time, total_dist, 1.0, status="invalid_travel_time")
            arrival = t + tt
            leg = LegCost(
                edge_id=eid,
                depart_t=t,
                arrival_t=arrival,
                travel_time_s=tt,
                distance_m=meta.length_m,
                imputed=imp,
                source=src,
                interval_begin=ibegin,
                interval_end=iend,
            )
            legs.append(leg)
            if imp:
                imputed_time += tt
            total_time += tt
            total_dist += meta.length_m
            t = arrival

        imp_frac = imputed_time / total_time if total_time > 0 else 0.0
        return PathTraversal(legs, total_time, total_dist, imp_frac, status="ok")


def _parse_edgedata_sparse(
    edgedata_path: Path, bin_seconds: int = 60
) -> dict[int, dict[str, dict[str, float]]]:
    """Stream-parse edgeData; keep only edges with positive sampledSeconds.

    Stores begin/end explicitly. Availability for causal use is end (interval complete).
    """
    bins: dict[int, dict[str, dict[str, float]]] = {}
    if not edgedata_path.is_file():
        return bins
    context = ET.iterparse(edgedata_path, events=("end",))
    for _event, elem in context:
        if elem.tag != "interval":
            continue
        begin = int(float(elem.attrib.get("begin", elem.attrib.get("start", 0))))
        end_attr = elem.attrib.get("end")
        end = int(float(end_attr)) if end_attr is not None else begin + bin_seconds
        bin_id = (begin // bin_seconds) * bin_seconds
        edge_map: dict[str, dict[str, float]] = {}
        for edge in elem.findall("edge"):
            eid = edge.attrib.get("id")
            if not eid:
                continue
            sampled = float(edge.attrib.get("sampledSeconds") or edge.attrib.get("entered") or 0.0)
            if sampled <= 0:
                continue
            tt = edge.attrib.get("traveltime")
            speed = edge.attrib.get("speed")
            edge_map[eid] = {
                "traveltime": float(tt) if tt else float("nan"),
                "speed": float(speed) if speed else float("nan"),
                "sampledSeconds": sampled,
                "begin": float(begin),
                "end": float(end),
            }
        if edge_map:
            bins.setdefault(bin_id, {}).update(edge_map)
        elem.clear()
    return bins


def load_scenario_cost_bins(scenario: str, bin_seconds: int = 60) -> dict[int, dict[str, dict[str, float]]]:
    from dart_ev.paths import results_dir, project_root
    from dart_ev.util.hashing import sha256_file

    # Prefer Stage 1 simulation artifacts (immutable); Stage 2 reuses by hash.
    stage1 = project_root() / "results" / "stage1" / "simulations" / scenario
    stage_cur = results_dir() / "simulations" / scenario
    base = stage1 if (stage1 / f"{scenario}_edgedata.xml").is_file() else stage_cur

    edgedata = base / f"{scenario}_edgedata.xml"
    cache = base / f"edgedata_bins_{bin_seconds}.sparse.pkl"
    meta_path = base / f"edgedata_bins_{bin_seconds}.meta.json"

    if cache.is_file() and edgedata.is_file() and meta_path.is_file():
        import json

        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta.get("source_sha256") == sha256_file(edgedata):
            with cache.open("rb") as f:
                return pickle.load(f)

    logger.info("Parsing sparse edgeData for %s (%s)", scenario, edgedata)
    bins = _parse_edgedata_sparse(edgedata, bin_seconds=bin_seconds)
    if edgedata.is_file():
        import json

        with cache.open("wb") as f:
            pickle.dump(bins, f, protocol=pickle.HIGHEST_PROTOCOL)
        meta_path.write_text(
            json.dumps(
                {
                    "source_sha256": sha256_file(edgedata),
                    "bin_seconds": bin_seconds,
                    "n_bins": len(bins),
                    "n_edge_records": sum(len(v) for v in bins.values()),
                    "sparse": True,
                    "interval_semantics": "end_leq_as_of_for_causal",
                }
            ),
            encoding="utf-8",
        )
        logger.info(
            "Cached sparse bins for %s: %d bins, %d edge-records",
            scenario,
            len(bins),
            sum(len(v) for v in bins.values()),
        )
    return bins
