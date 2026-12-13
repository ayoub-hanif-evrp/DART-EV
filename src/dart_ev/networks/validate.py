"""Small-instance oracle / solver smoke across registered networks (STEP 13)."""

from __future__ import annotations

from dart_ev.incremental import Index
from dart_ev.incremental.fixtures import demo_graph
from dart_ev.incremental.forward_oracle import forward_thresholds
from dart_ev.incremental.forward_search import DemandDrivenBackward, ForwardModel, replay_arcs
from dart_ev.incremental.path_oracle import path_enumeration_thresholds
from dart_ev.incremental.reference import full_direct
from dart_ev.networks.synthetic_external import NETWORK_ID, build_synthetic_external_graph


def _check_graph(name, graph, source=0, k=2):
    fwd = forward_thresholds(graph, source)
    paths = path_enumeration_thresholds(graph, source)
    direct = full_direct(graph)[source]
    if fwd != paths or paths != direct:
        return {
            "network": name,
            "status": "FAIL",
            "reason": "oracle_disagreement",
            "forward": fwd,
            "paths": paths,
            "direct": direct,
        }
    index = Index(graph, k)
    demand = DemandDrivenBackward(graph, k)
    model = ForwardModel(graph)
    expected = sorted(fwd.values())[:k]
    got_index = [lab.need_wh for lab in index.labels(source)]
    got_demand = [lab.need_wh for lab in demand.labels(source)]
    got_model = [row["threshold_wh"] for row in model.rank_thresholds(source, k)]
    if got_index != expected or got_demand != expected or got_model != expected:
        return {
            "network": name,
            "status": "FAIL",
            "reason": "solver_mismatch",
            "expected": expected,
            "index": got_index,
            "demand": got_demand,
            "forward_model": got_model,
        }
    for lab in index.labels(source):
        witness = index.witness(source, lab.site)
        replay = replay_arcs(graph, source, lab.need_wh, witness["arc_ids"])
        if lab.site not in graph.terminals[replay["terminal_state"]]:
            return {
                "network": name,
                "status": "FAIL",
                "reason": "witness_replay",
                "site": lab.site,
            }
    return {
        "network": name,
        "status": "PASS",
        "n_states": len(graph.states),
        "n_arcs": len(graph.arcs),
        "n_sites_reachable": len(fwd),
        "thresholds": expected,
        "source": source,
        "k": k,
    }


def run_network_oracle_smoke():
    """Validate demo (regression) + synthetic external second network."""
    rows = [_check_graph("demo_fixture", demo_graph(), source=0, k=2)]
    graph, meta = build_synthetic_external_graph()
    rows.append(_check_graph(NETWORK_ID, graph, source=int(meta["default_source"]), k=int(meta["default_k"])))
    return {
        "status": "PASS" if all(r["status"] == "PASS" for r in rows) else "FAIL",
        "networks": rows,
        "geo_claim": (
            "No multi-city geographic generalization. Casablanca remains the only "
            "licensed city-network panel; synthetic_external_v1 is SYNTHETIC_STRESS only."
        ),
        "intas_status": "PENDING_USER_DOWNLOAD_AUTH",
        "third_network": {
            "selected": "MoST (Monaco)",
            "status": "PENDING_USER_DOWNLOAD_AUTH",
            "caveat": "Verify grade/elevation semantics before claiming model coverage.",
        },
    }
