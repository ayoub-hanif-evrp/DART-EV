"""Versioned JSON inputs, canonical digests, and reproducible index reloads."""

from dataclasses import asdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
from uuid import uuid4

from .graph import Arc, Batch, Graph, Grid
from .index import Index

SCHEMA = 1
MODEL_CONTRACT = "integer Wh, signed steps, reserve at every step, upper clipping, forward-time DAG, v1"
MAX_JSON_BYTES = 256 * 1024**2


class ResourceLimit(ValueError):
    """An input exceeds an explicit implementation bound."""


def campaign_output(root, requested):
    destination = (root / requested).resolve()
    if destination == root or not destination.is_relative_to(root):
        raise ValueError("campaign output must be a subdirectory of the project")
    return destination


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()


def digest(data):
    return hashlib.sha256(canonical(data)).hexdigest()


def checksum(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    path = Path(path)
    if path.stat().st_size > MAX_JSON_BYTES:
        raise ResourceLimit("JSON input exceeds 256 MiB")
    return json.loads(path.read_bytes())


def write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{uuid4().hex}.tmp")
    try:
        temporary.write_bytes(canonical(data) + b"\n")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def _fields(value, required, optional=()):
    if not isinstance(value, dict):
        raise ValueError("expected a JSON object")
    keys = value.keys()
    if not set(required) <= keys or keys - set(required) - set(optional):
        raise ValueError(f"unexpected or missing fields, expected {required}")


def _arc(row):
    if not isinstance(row, list) or len(row) != 4 or not isinstance(row[3], list):
        raise ValueError("arc must be [id, source, target, [energy samples]]")
    return Arc(*row[:3], tuple(row[3]))


def _pack_arc(arc):
    return [arc.id, arc.source, arc.target, list(arc.samples)]


def parse_batch(data):
    _fields(data, ("schema",), ("upsert", "delete", "terminals"))
    if type(data["schema"]) is not int or data["schema"] != SCHEMA:
        raise ValueError("unsupported batch schema")
    return Batch(tuple(map(_arc, data.get("upsert", []))), tuple(data.get("delete", [])),
                 tuple(tuple(row) for row in data.get("terminals", [])))


def pack_graph(graph, metadata):
    return {
        "schema": SCHEMA, "grid": asdict(graph.grid),
        "states": [list(state) for state in graph.states],
        "arcs": [_pack_arc(graph.arcs[a].arc) for a in sorted(graph.arcs)],
        "terminals": [[i, s] for i, row in enumerate(graph.terminals) for s in sorted(row)],
        "metadata": metadata,
    }


def parse_graph(data):
    _fields(data, ("schema", "grid", "states", "arcs", "terminals", "metadata"))
    if type(data["schema"]) is not int or data["schema"] != SCHEMA:
        raise ValueError("unsupported graph schema")
    meta = data["metadata"]
    _fields(meta, ("model_sha256", "station_inventory_sha256", "forecast_issue_utc"))
    for name in ("model_sha256", "station_inventory_sha256"):
        if not isinstance(meta[name], str) or not re.fullmatch("[0-9a-f]{64}", meta[name]):
            raise ValueError(f"invalid {name}")
    issued = datetime.fromisoformat(meta["forecast_issue_utc"])
    if issued.utcoffset() is None or issued.utcoffset().total_seconds() != 0:
        raise ValueError("forecast_issue_utc must be a UTC timestamp")
    grid = Grid(**data["grid"])
    graph = Graph(grid, data["states"], map(_arc, data["arcs"]), data["terminals"])
    return graph, meta


def pack_index(index, metadata):
    index._check_revision()
    graph = pack_graph(index.graph, metadata)
    body = {
        "schema": SCHEMA, "graph": graph, "graph_sha256": digest(graph),
        "site_eligibility_sha256": digest(graph["terminals"]),
        "k": index.k,
        "labels": [[[s, item.need_wh, item.arc_id] for s, item in sorted(row.items())] for row in index.rows],
    }
    if index.all_sites:
        raise ValueError("serialization is defined for the compressed index")
    return {"index": body, "sha256": digest(body)}


def load_index(saved, expected_graph=None):
    _fields(saved, ("index", "sha256"))
    body = saved["index"]
    _fields(body, ("schema", "graph", "graph_sha256", "site_eligibility_sha256", "k", "labels"))
    if (
        type(body["schema"]) is not int or body["schema"] != SCHEMA or saved["sha256"] != digest(body)
        or body["graph_sha256"] != digest(body["graph"])
    ):
        raise ValueError("index or graph digest mismatch")
    graph, metadata = parse_graph(body["graph"])
    normalized = pack_graph(graph, metadata)
    if normalized != body["graph"] or body["site_eligibility_sha256"] != digest(normalized["terminals"]):
        raise ValueError("noncanonical graph or site eligibility mismatch")
    if expected_graph is not None:
        expected, meta = parse_graph(expected_graph)
        if pack_graph(expected, meta) != normalized:
            raise ValueError("index belongs to a different graph, model, station inventory or forecast")
    # Recompute to reject semantically stale witness pointers even after rehashing.
    index = Index(graph, body["k"])
    if pack_index(index, metadata) != saved:
        raise ValueError("serialized labels disagree with an exact rebuild")
    return index, metadata
