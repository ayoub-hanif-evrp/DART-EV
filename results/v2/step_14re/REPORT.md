# STEP 14R-E limited evaluation

**Implementation gate:** PASS (genuine seeded reuse + classification)

**Scientific gates G2 / G3–G4:** remain `ITERATE`

This is not a campaign and does not change G3/G4.

## What is genuine reuse here

After a nonempty revision the session:

1. Classifies the batch (worsening / improving / mixed).
2. Revalidates witnesses by replay.
3. Continues refinement from the previous expanded set (`seed_expanded`).
4. Emits a new certificate whose ranks match a cold static solve and the independent checker.

`reuse=False` still cold-solves. Cache-clear + `solve()` is no longer the reuse path.

## Limited demo-graph smoke

See `summary.json`. Do not interpret expansion counts as a G3/G4 pass.
