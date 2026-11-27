"""Stage 5 measurement validation and historical audit."""

from dart_ev.stage5.assignment_map import (
    audit_cardinality,
    build_assignment_table,
    dedupe_executions,
    join_outcomes_to_roles,
)
from dart_ev.stage5.holdout_guard import HoldoutReleaseBlockedError, holdout_release_allowed
from dart_ev.stage5.historical_audit import run_historical_audit

__all__ = [
    "audit_cardinality",
    "build_assignment_table",
    "dedupe_executions",
    "join_outcomes_to_roles",
    "HoldoutReleaseBlockedError",
    "holdout_release_allowed",
    "run_historical_audit",
]