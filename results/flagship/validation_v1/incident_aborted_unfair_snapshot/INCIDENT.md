# Aborted run: snapshot fairness defect

`run_validation_v1` started after the occupancy-aware freeze and before any published prospective estimate.

The worker updated the maintained graph on every snapshot query, including cache hits. That violates the frozen equal-service rule: a complete scenario key is sufficient for a hit, and a later miss must charge deferred reconciliation.

The run was stopped after 19 partial rows. Those rows are quarantined here and must not be mixed with a later run. No trace was replaced. Production estimates use a new run ID after the hit path was corrected.
