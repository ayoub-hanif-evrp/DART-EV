# Confirmatory-v2-amendment-02 campaign report

**Status:** `COMPLETE`
**Stop reason:** `complete`
**G2 / G3–G4 / G5:** `ITERATE` / `ITERATE` / `COMPLETE_NO_GO_CLAIM`
**Rows:** 1138 (success=1138, validity_fail=0, resource_limit=15)

## Panel stats

{
  "A_correctness": {
    "attempted": 160,
    "completed": 160,
    "failed": 0,
    "resource_limit": 0,
    "skipped": 0
  },
  "B_static_characterization": {
    "attempted": 864,
    "completed": 849,
    "failed": 0,
    "resource_limit": 15,
    "skipped": 0
  },
  "C_dynamic_lifecycle": {
    "attempted": 72,
    "completed": 72,
    "failed": 0,
    "resource_limit": 0,
    "skipped": 0
  },
  "D_external_synthetic": {
    "attempted": 6,
    "completed": 6,
    "failed": 0,
    "resource_limit": 0,
    "skipped": 0
  },
  "E_casablanca_neighborhood": {
    "attempted": 8,
    "completed": 8,
    "failed": 0,
    "resource_limit": 0,
    "skipped": 0
  },
  "F_scalability": {
    "attempted": 28,
    "completed": 28,
    "failed": 0,
    "resource_limit": 0,
    "skipped": 0
  }
}

## Classification

{
  "n_method_invocations_enumerated": 1138,
  "n_independent_graph_seeds": 28,
  "independent_graph_seeds": [
    15000,
    15005,
    15010,
    15015,
    15020,
    15025,
    15030,
    15035,
    15040,
    15045,
    15050,
    15055,
    15060,
    15065,
    15070,
    15075,
    15080,
    15085,
    15090,
    15095,
    16101,
    16102,
    16103,
    16104,
    16201,
    16202,
    16301,
    16302
  ],
  "n_independent_revision_sequences": 6,
  "n_query_design_combinations": 162,
  "n_timing_repeat_slots": 366,
  "by_panel": {
    "A_correctness": 160,
    "B_static_characterization": 864,
    "C_dynamic_lifecycle": 72,
    "D_external_synthetic": 6,
    "E_casablanca_neighborhood": 8,
    "F_scalability": 28
  },
  "by_seed_class": {
    "confirmatory": 1124,
    "reference": 6,
    "casablanca_local": 8
  },
  "note": "Do not equate design-combination IDs with independent graph realizations. Report completion rates separately from paired ratios."
}

## Dynamic medians (certified-service)

{
  "cert-dynamic": 33.70165,
  "cert-static": 38.1481,
  "demand-driven": 0.5326,
  "index-topk": 0.23240000000000002
}

## Casablanca

{
  "n_rows": 8,
  "scopes": [
    "CASABLANCA_NEIGHBORHOOD depth=1 roads=3",
    "CASABLANCA_NEIGHBORHOOD depth=2 roads=7"
  ],
  "city_scale": false
}

## Negative findings

- No automatic competitive/top-tier claim
- Bound tables not retained across revisions
- Structured DAG scalability is over preconstructed graphs
- Casablanca results are neighborhood-scoped only

Protocol SHA-256: `535377aeb553b939830464216b99c9cf6fe62260d2d7e09363e7c7191e1dee4c`
Implementation commit: `5128fe1a65994d1946081799119ffed0735c3f12`

Do not interpret RESOURCE_LIMIT as mathematical infeasibility.
