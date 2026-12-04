"""Machine-readable cost boundaries for the fair benchmark (review step 6).

Two boundaries are defined before any confirmatory timing:

1. ``shared_preconstructed_graph`` — every method sees the same already-built
   graph / patch; report cold solver setup, warm query, and graph-update plus
   solver service as separate components.  Shared infrastructure costs are
   either paid equally or omitted from both sides with an explicit note.

2. ``end_to_end_lifecycle`` — cold build and every subsequent revision /
   query, including each method's actual graph construction (or explicitly
   shared infrastructure), forecast work, updates, outputs and cache
   maintenance.  A one-origin baseline is not charged for an eight-origin
   graph unless the workload genuinely makes that shared graph available.

Ratio convention for new results: ``baseline_elapsed / dart_ev_elapsed``
(values above one favor DART-EV).  Historical unequal-service figures are
retained only as labeled diagnostics and must never be republished as
equivalent speedups.
"""

from dataclasses import dataclass, field


COMPONENTS = (
    "input_loading_ms",
    "forecast_preparation_ms",
    "movement_cost_generation_ms",
    "state_discovery_ms",
    "id_mapping_ms",
    "graph_build_ms",
    "patch_construction_ms",
    "mutation_ms",
    "solver_preparation_or_repair_ms",
    "threshold_evaluation_ms",
    "witness_reconstruction_ms",
    "query_serialization_ms",
    "cleanup_compaction_ms",
)

BOUNDARIES = ("shared_preconstructed_graph", "end_to_end_lifecycle")

# Historical unequal-service diagnostics retained for transparency (plan §6.2).
# These are NOT fair benchmark results and MUST NOT be republished as speedups.
HISTORICAL_UNEQUAL_SERVICE = {
    "label": "unequal-service historical diagnostics — do not republish as speedups",
    "ratio_direction_then": "dart_ev / baseline (smaller looked better); superseded",
    "ratio_direction_now": "baseline / dart_ev (larger favors DART-EV)",
    "cases": [
        {
            "name": "restricted 300 s component diagnostic",
            "index_repair_plus_queries_ms": 23.4096,
            "demand_driven_labels_ms": 209.6764,
            "forward_setup_plus_thresholds_ms": 894.6079,
            "forward_five_extra_known_charge_ms": 476.3326,
            "discovery_field_mapping_ms": 19.1278,
            "indicative_demand_ratio_mismatched_witness_contract": round(209.6764 / 23.4096, 2),
            "note": "demand-driven labels alone vs repair+queries; witness contracts mismatched",
        },
        {
            "name": "600 s component diagnostic",
            "index_repair_plus_queries_ms": 462.4422,
            "demand_driven_labels_ms": 3274.3891,
            "indicative_demand_ratio_component_only": round(3274.3891 / 462.4422, 2),
            "note": "component-only diagnostic, not a fair lifecycle result",
        },
        {
            "name": "banned unequal headlines",
            "values": [
                "0.32 ms vs 1371 ms (index query vs repeated on-demand after shared repair)",
                "1.7 ms vs 38.8 s (unequal origin/service contracts)",
            ],
            "note": "never republish as equivalent speedups",
        },
        {
            "name": "historical fresh-sequence ratios vs rebuild (secondary)",
            "ratios_repair_over_rebuild": [0.86, 0.94, 6.52, 4.03, 0.83, 4.76, 5.21, 8.08],
            "median_approx": 4.39,
            "wins": "5/8",
            "note": "old original-direction statistic; not proof of general speedup",
        },
        {
            "name": "frozen 1.5x full-pipeline goal",
            "local_full_pipeline_ratio": [1.02, 0.85, 94.80],
            "verdict": "missed",
            "note": "retain rather than replace with later favorable experiments",
        },
    ],
}


@dataclass
class CostRecord:
    """One timed observation under an explicit boundary."""

    boundary: str
    method: str
    service: str
    cold: bool
    components_ms: dict = field(default_factory=dict)
    total_ms: float | None = None
    notes: str = ""

    def finalize(self):
        if self.boundary not in BOUNDARIES:
            raise ValueError(f"unknown boundary {self.boundary}")
        missing = [name for name in COMPONENTS if name not in self.components_ms]
        for name in missing:
            self.components_ms[name] = 0.0
        self.total_ms = round(sum(float(self.components_ms[name]) for name in COMPONENTS), 6)
        return self

    def to_dict(self):
        self.finalize()
        return {
            "boundary": self.boundary, "method": self.method, "service": self.service,
            "cold": self.cold, "components_ms": dict(self.components_ms),
            "total_ms": self.total_ms, "notes": self.notes,
        }


def lifecycle_total(initial_setup_ms, initial_queries_ms, revisions):
    """T_lifecycle = T_initial_setup + T_initial_queries + sum_j (T_rev + T_update + T_queries)."""
    total = initial_setup_ms + initial_queries_ms
    for row in revisions:
        total += (row.get("revision_processing_ms", 0.0)
                  + row.get("method_update_or_rebuild_ms", 0.0)
                  + row.get("revision_queries_ms", 0.0))
    return total


def paired_ratio(baseline_ms, dart_ev_ms):
    """New ratio direction: baseline / DART-EV; values > 1 favor DART-EV."""
    if dart_ev_ms <= 0:
        return float("inf")
    return baseline_ms / dart_ev_ms


def boundary_contract():
    return {
        "components": list(COMPONENTS),
        "boundaries": list(BOUNDARIES),
        "lifecycle_formula": "T_initial_setup + T_initial_queries + sum_j(T_revision_processing + T_method_update_or_rebuild + T_revision_queries)",
        "ratio_direction": "baseline_elapsed / dart_ev_elapsed (larger favors DART-EV)",
        "exclusions_default": "upstream observation acquisition and input loading are excluded unless a row says otherwise",
        "historical_unequal_service": HISTORICAL_UNEQUAL_SERVICE,
    }
