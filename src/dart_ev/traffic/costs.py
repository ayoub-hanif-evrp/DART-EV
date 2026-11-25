"""Free-flow, causal snapshot, and retrospective edge travel times."""
from __future__ import annotations

import logging
import math
import pickle
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dart_ev.network.graph import EdgeMeta, NetworkGraph

logger = logging.getLogger(__name__)


@dataclass
class LegCost:
    edge_id: str
    depart_t: float
    arrival_t: float
    travel_time_s: float
    distance_m: float
    imputed: bool
    source: str


@dataclass
class PathTraversal:
    legs: list[LegCost]
    total_time_s: float
    total_distance_m: float
    imputed_fraction: float
    status: str = "ok"


class EdgeCostModel:
    """Causal bins: only use intervals with begin <= t (no future leakage).

    FIFO is not guaranteed for stepwise edge travel-time bins; sequential replay
    only documents violations when they occur.
    """

    def __init__(
        self,
        graph: NetworkGraph,
        scenario_bins: dict[int, dict[str, dict[str, float]]] | None = None,
        bin_seconds: int = 60,
        free_flow_fallback: bool = True,
    ):
        self.graph = graph
        self.scenario_bins = scenario_bins or {}
        self.bin_seconds = bin_seconds
        self.free_flow_fallback = free_flow_fallback
        # Sorted bin starts for O(log n) causal lookup
        self._bin_starts = sorted(self.scenario_bins.keys())

    def _free_flow(self, meta: EdgeMeta) -> float:
        return meta.free_flow_time_s

    def _causal_tt(self, edge_id: str, t: float) -> tuple[float, bool]:
        meta = self.graph.edges.get(edge_id)
        if meta is None:
            return float("nan"), True
        if not self._bin_starts:
            return self._free_flow(meta), True
        # latest bin with begin <= t
        b = None
        for start in reversed(self._bin_starts):
            if start <= t:
                b = start
                break
        if b is None:
            return self._free_flow(meta), True
        rec = self.scenario_bins[b].get(edge_id)
        if not rec:
            return (self._free_flow(meta), True) if self.free_flow_fallback else (float("nan"), True)
        tt = rec.get("traveltime", float("nan"))
        sampled = rec.get("sampledSeconds", 0.0)
        imputed = not (sampled and sampled > 0 and math.isfinite(tt) and tt > 0)
        if imputed and self.free_flow_fallback:
            return self._free_flow(meta), True
        return tt, imputed

    def _retrospective_tt(self, edge_id: str, t: float) -> tuple[float, bool]:
        meta = self.graph.edges.get(edge_id)
        if meta is None or not self.scenario_bins:
            return self._free_flow(meta) if meta else float("nan"), True
        candidates = []
        for b, edges in self.scenario_bins.items():
            rec = edges.get(edge_id)
            if rec and rec.get("traveltime"):
                candidates.append((abs(b - t), rec["traveltime"], rec.get("sampledSeconds", 0)))
        if not candidates:
            return self._free_flow(meta), True
        candidates.sort(key=lambda x: x[0])
        tt = candidates[0][1]
        imputed = candidates[0][2] <= 0
        return tt, imputed

    def traverse(
        self,
        edges: list[str],
        depart_t: float,
        *,
        mode: str = "causal",
    ) -> PathTraversal:
        t = depart_t
        legs: list[LegCost] = []
        imputed_time = 0.0
        total_time = 0.0
        total_dist = 0.0
        prev_arrival = t

        for eid in edges:
            meta = self.graph.edges.get(eid)
            if meta is None:
                return PathTraversal([], 0.0, 0.0, 1.0, status=f"unknown_edge:{eid}")
            if mode == "free_flow":
                tt, imp = self._free_flow(meta), False
                src = "free_flow"
            elif mode == "retrospective":
                tt, imp = self._retrospective_tt(eid, t)
                src = "retrospective"
            else:
                tt, imp = self._causal_tt(eid, t)
                src = "causal"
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
            )
            legs.append(leg)
            if imp:
                imputed_time += tt
            total_time += tt
            total_dist += meta.length_m
            prev_arrival = arrival
            t = arrival

        imp_frac = imputed_time / total_time if total_time > 0 else 0.0
        return PathTraversal(legs, total_time, total_dist, imp_frac, status="ok")


def _parse_edgedata_sparse(edgedata_path: Path, bin_seconds: int = 60) -> dict[int, dict[str, dict[str, float]]]:
    """Stream-parse edgeData; keep only edges with positive sampledSeconds."""
    bins: dict[int, dict[str, dict[str, float]]] = {}
    if not edgedata_path.is_file():
        return bins
    context = ET.iterparse(edgedata_path, events=("end",))
    for _event, elem in context:
        if elem.tag != "interval":
            continue
        begin = int(float(elem.attrib.get("begin", elem.attrib.get("start", 0))))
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
            }
        if edge_map:
            # merge if multiple intervals collapse into same bin
            bins.setdefault(bin_id, {}).update(edge_map)
        elem.clear()
    return bins


def load_scenario_cost_bins(scenario: str, bin_seconds: int = 60) -> dict[int, dict[str, dict[str, float]]]:
    from dart_ev.paths import results_dir
    from dart_ev.util.hashing import sha256_file

    edgedata = results_dir() / "simulations" / scenario / f"{scenario}_edgedata.xml"
    cache = results_dir() / "simulations" / scenario / f"edgedata_bins_{bin_seconds}.sparse.pkl"
    meta_path = results_dir() / "simulations" / scenario / f"edgedata_bins_{bin_seconds}.meta.json"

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
