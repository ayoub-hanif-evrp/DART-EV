"""Legal passenger edge graph, SCC stats, coordinate snap."""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import networkx as nx
import yaml

from dart_ev.paths import config_path, resolve_data_path

logger = logging.getLogger(__name__)


@dataclass
class EdgeMeta:
    edge_id: str
    length_m: float
    speed_mps: float
    free_flow_time_s: float
    from_node: str
    to_node: str
    coords: list[tuple[float, float]] = field(default_factory=list)


@dataclass
class SnapResult:
    edge_id: str
    position_m: float
    distance_m: float
    lane_id: str | None = None
    rejected: bool = False
    reason: str = ""


@dataclass
class NetworkGraph:
    net_path: Path
    nx_digraph: nx.DiGraph
    edges: dict[str, EdgeMeta]
    bbox: tuple[float, float, float, float]  # xmin, ymin, xmax, ymax

    def is_legal_path(self, edges: list[str]) -> bool:
        if not edges:
            return False
        for e in edges:
            if e not in self.edges:
                return False
        for i in range(1, len(edges)):
            if not self.nx_digraph.has_edge(edges[i - 1], edges[i]):
                return False
        return True

    def strongly_connected_stats(self) -> dict[str, Any]:
        scc = list(nx.strongly_connected_components(self.nx_digraph))
        sizes = sorted((len(c) for c in scc), reverse=True)
        wcc = list(nx.weakly_connected_components(self.nx_digraph))
        w_sizes = sorted((len(c) for c in wcc), reverse=True)
        return {
            "num_strongly_connected_components": len(scc),
            "largest_scc": sizes[0] if sizes else 0,
            "num_weakly_connected_components": len(wcc),
            "largest_wcc": w_sizes[0] if w_sizes else 0,
        }


def _passenger_allowed(edge) -> bool:
    """Require at least one lane that allows class 'passenger' (not private-as-proxy)."""
    try:
        lanes = edge.getLanes()
        if not lanes:
            return False
        return any(lane.allows("passenger") for lane in lanes)
    except AttributeError:
        # Legacy sumolib Edge.getAllowed fallback — still require passenger token.
        try:
            allowed = edge.getAllowed()
            if allowed is None:
                return True
            return "passenger" in allowed
        except AttributeError:
            return False


def load_net_path() -> Path:
    cfg = yaml.safe_load(config_path().read_text(encoding="utf-8"))
    xml = resolve_data_path(cfg["paths"]["sumo_network_xml"])
    gz = resolve_data_path(cfg["paths"]["sumo_network_gz"])
    return xml if xml.is_file() else gz


def build_passenger_graph(net_path: Path | None = None) -> NetworkGraph:
    import sumolib

    net_path = net_path or load_net_path()
    net = sumolib.net.readNet(str(net_path), withInternal=True)
    edges: dict[str, EdgeMeta] = {}

    xmin = ymin = float("inf")
    xmax = ymax = float("-inf")

    for edge in net.getEdges():
        if edge.isSpecial():
            continue
        if not _passenger_allowed(edge):
            continue
        eid = edge.getID()
        length = float(edge.getLength())
        speed = float(edge.getSpeed())
        fft = length / speed if speed > 0 else float("inf")
        shape = [(p[0], p[1]) for p in edge.getShape()]
        for x, y in shape:
            xmin, xmax = min(xmin, x), max(xmax, x)
            ymin, ymax = min(ymin, y), max(ymax, y)
        meta = EdgeMeta(
            edge_id=eid,
            length_m=length,
            speed_mps=speed,
            free_flow_time_s=fft,
            from_node=edge.getFromNode().getID(),
            to_node=edge.getToNode().getID(),
            coords=shape,
        )
        edges[eid] = meta

    g = nx.DiGraph()
    passenger_ids = set(edges)
    for eid, meta in edges.items():
        g.add_node(eid, length=meta.length_m, fft=meta.free_flow_time_s)
    edge_by_id = {e.getID(): e for e in net.getEdges()}
    for from_id in passenger_ids:
        from_edge = edge_by_id.get(from_id)
        if from_edge is None:
            continue
        outgoing = from_edge.getOutgoing()
        to_edges = []
        if isinstance(outgoing, dict):
            seen = set()
            for conns in outgoing.values():
                for conn in conns:
                    te = getattr(conn, "getTo", None)
                    if callable(te):
                        to_edge = te()
                    else:
                        to_edge = getattr(conn, "toEdge", None)
                    if to_edge is None:
                        continue
                    tid = to_edge.getID()
                    if tid in seen:
                        continue
                    seen.add(tid)
                    to_edges.append(to_edge)
        else:
            to_edges = list(outgoing)
        for to_edge in to_edges:
            to_id = to_edge.getID()
            if to_id not in passenger_ids:
                continue
            if _passenger_connection_allowed(from_edge, to_edge):
                g.add_edge(from_id, to_id)

    bbox = (xmin, ymin, xmax, ymax)
    return NetworkGraph(net_path=net_path, nx_digraph=g, edges=edges, bbox=bbox)


@lru_cache(maxsize=1)
def get_cached_graph() -> NetworkGraph:
    return build_passenger_graph()


def _point_seg_projection(
    px: float, py: float, x1: float, y1: float, x2: float, y2: float
) -> tuple[float, float]:
    """Return (distance_m, along_segment_m) for projection onto segment."""
    dx, dy = x2 - x1, y2 - y1
    seg_len = math.hypot(dx, dy)
    if seg_len == 0:
        return math.hypot(px - x1, py - y1), 0.0
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / (seg_len * seg_len)))
    qx, qy = x1 + t * dx, y1 + t * dy
    return math.hypot(px - qx, py - qy), t * seg_len


def _point_seg_dist(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    d, _ = _point_seg_projection(px, py, x1, y1, x2, y2)
    return d


def _passenger_connection_allowed(from_edge, to_edge) -> bool:
    """Require at least one passenger-legal lane-to-lane connection when available."""
    try:
        outgoing = from_edge.getOutgoing()
        # sumolib: getOutgoing may return dict lane->list(connections) or list of edges
        if isinstance(outgoing, dict):
            for _lane, conns in outgoing.items():
                for conn in conns:
                    to = getattr(conn, "getTo", None)
                    if callable(to):
                        te = to()
                    else:
                        te = getattr(conn, "toEdge", None) or getattr(conn, "getToEdge", lambda: None)()
                    if te is None:
                        continue
                    if te.getID() != to_edge.getID():
                        continue
                    # If connection exposes allowed classes, require passenger.
                    allowed = getattr(conn, "getAllowed", None)
                    if callable(allowed):
                        a = allowed()
                        if a is not None and "passenger" not in a and "private" not in a:
                            continue
                    return True
            return False
        # Fallback list-of-edges API: presence implies connection exists
        for te in outgoing:
            if te.getID() == to_edge.getID():
                return True
        return False
    except Exception:
        return True


def snap_xy_to_edge(
    graph: NetworkGraph,
    x: float,
    y: float,
    screen_m: float = 100.0,
) -> SnapResult | None:
    best: SnapResult | None = None
    for eid, meta in graph.edges.items():
        if len(meta.coords) < 2:
            continue
        acc = 0.0
        for i in range(len(meta.coords) - 1):
            x1, y1 = meta.coords[i]
            x2, y2 = meta.coords[i + 1]
            d, along = _point_seg_projection(x, y, x1, y1, x2, y2)
            pos_m = acc + along
            if d <= screen_m and (best is None or d < best.distance_m):
                best = SnapResult(edge_id=eid, position_m=pos_m, distance_m=d)
            seg_len = math.hypot(x2 - x1, y2 - y1)
            acc += seg_len
    if best is None:
        return None
    if best.distance_m > screen_m:
        return SnapResult(
            edge_id=best.edge_id,
            position_m=best.position_m,
            distance_m=best.distance_m,
            rejected=True,
            reason=f"exceeds_screen_{screen_m}m",
        )
    return best