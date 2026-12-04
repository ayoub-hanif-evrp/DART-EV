# DART-EV final-fix progress ledger

Authoritative plan: `prompts/DART_EV_CURSOR_FINAL_FIX.md`.  
Environment: Windows, Python 3.12.10. Package 1 base HEAD `5a1a92b…`; Packages 2–3 local uncommitted work.

| Gate | Status | Notes |
| --- | --- | --- |
| P1.1–P1.4 Timing contract + regressions | PASS (local) | Public CI pending authorized push |
| P2.1 Freeze corrected campaign protocol/lock | PASS | `configs/package2_corrected_campaign.{yaml,lock.json}` sealed `2026-12-04T20:41:07Z` before outcomes |
| P2.2 Compression S/k + S_x + memory | PASS | S=3…100; reduction 0→0.788 at k=2; S_x median 1→6; 0 mismatches |
| P2.3 Lifecycle + long-revision + break-even | PASS | 114/114 ok; vs demand median 1.763 (46/48); long sparse repair ~5.06×; short-cluster rebuild often faster |
| P2 gate (honest help/no-help) | PASS | Verdict `EXACT_METHOD_DEMONSTRATED_CONDITIONAL_BENEFIT` |
| P3.1 Step 8 rank-2 diagnosis | PASS | Deficits 14.818/37.050/71.069 Wh verified; same-battery misread corrected |
| P3.2 Predictor selection | PASS | Retain `historical_motion`; reserve buffer deferred |
| P3.3 Fresh same-SOC physical panel | PASS | Lock `2026-12-04T21:21:30Z`; 56/56 valid; R2 MedAE 63.0 s; R2 same-SOC FP=0 |
| P3 gate | PASS | Verdict `PACKAGE3_PHYSICAL_COMPLETE`; Step 8 deposits unchanged |
| P4.1 Independent claim/evidence registry | PASS (local) | `results/source/validated_claims.json` extended with Package 3 active claims; verifier assertions added |
| P4.2 Compact figures/tables/RESULTS sync | PASS (local) | Main/supp counts unchanged (6/3 PNG, 4/3 MD); captions + tables + RESULTS switched to Package 2/3 active evidence |
| P4.3 Release verification + manifest | PASS (local) | `scripts/build_release_manifest.py` refreshed to 113 files incl. Package 3 deposits; `verify_final_release.py` PASS |
| P4.4 Tests and cleanup inventory | PASS (local) | `pytest -q` PASS (one skip); no destructive cleanup performed without explicit archival/delete instruction |

Manuscript: untouched. Step 7 1.239×/2.119× remain invalid as equal-service evidence.
