# synthetic_external_v1

**Class:** `SYNTHETIC_STRESS`  
**Role:** STEP 13 second network (author-owned interim external topology)  
**Permission:** Created for DART-EV research v2; no third-party download required.

## What this is

A frozen finite time-expanded corridor DAG with three **physical** site IDs
(`101`, `202`, `303`). It exercises the same reference-service semantics as the
demo fixture and Casablanca-derived DAGs, without claiming city geography.

## What this is not

- Not Casablanca-SUMO, InTAS, MoST, LuST, TAPASCologne, or DIMACS Challenge downloads
- Not field-validated chargers or live operational status
- Not evidence for multi-city geographic generalization

## Files

| File | Role |
|---|---|
| `network.json` | Frozen states/arcs/terminals + metadata |
| `PROVENANCE.md` | This note |

## Preferred real external network (not downloaded)

InTAS (Ingolstadt) remains the preferred licensed city network for a later
authorized download (`GPL-3.0` per https://github.com/silaslobo/InTAS). This
package exists so STEP 13 can integrate a second network **without** unauthorized
large downloads.
