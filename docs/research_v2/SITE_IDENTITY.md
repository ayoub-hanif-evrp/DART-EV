# Site-identity grouping contract (STEP 13)

**Rule:** multiple charging connectors / EVSE at the same physical destination are **one** distinct site for top-k services. Connector counts must not inflate `k`-site cardinality.

## Grouping precedence

1. Explicit location / `canonical_id` / `location_key`
2. Same snapped access edge + arrival-position bucket (25 m)
3. Geographic cell (~50 m) with optional merge if haversine ≤ snap radius (default **75 m**)
4. Else `unmatched` singleton (flagged; may be excluded)

## Access and eligibility

| Check | Policy |
|---|---|
| Access direction | Retained as metadata; conflicting directions → `ambiguous` |
| Route / Type-2 compatibility | Caller filters (historical audit: Type 2 in `connector_types`, snap ≤ 100 m) |
| Snap status | Non-`ok` → `exclusion_reason` |
| Operational status | Directory / registry strings **do not** prove live availability |
| Unmatched / ambiguous | Counted in summary; excluded from primary site lists when `exclusion_reason` set |

## Reporting

`dart_ev.networks.site_identity.summarize_groups` reports:

- connector member count vs physical site count  
- included / excluded / ambiguous / unmatched  
- operational-claimed count (disclosure: not live validation)

## Casablanca primary inventory

Source: `datasets/charging_stations/processed/sites_primary_snapped.csv`

- Already one row per physical site (`canonical_id`)
- Connector types are multi-valued on the row; explosion + regroup must recover the same site IDs

## Synthetic / hypothetical sites

Hypothetical placements (`hypothetical/H###`) and `SYNTHETIC_STRESS` terminals are labeled separately and never presented as registered operational chargers.

## Implementation

- Module: `src/dart_ev/networks/site_identity.py`
- Tests: `tests/test_site_identity.py`
