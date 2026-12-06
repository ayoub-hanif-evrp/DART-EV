# DART-EV final report

Authoritative evidence package:

- `results/RESULTS.md` — scientific reading guide
- `results/source/validated_claims.json`
- `results/verification/release_manifest.json`
- `docs/final_release_inventory.md`
- `scripts/verify_final_release.py`

## Method

Unchanged finite exact method: deterministic signed-energy time-expanded graph, exact top-k distinct-site threshold index, and causal incremental maintenance under fixed-request forecast revisions.

## Definitive findings

1. **Exactness.** Package 2 campaign 114/114 completed jobs with **0** threshold mismatches under corrected equal-service accounting, including the maintained-demand baseline.
2. **Compression.** At nominal S=100 and k=2, median label reduction **0.7876315 (78.8%)** with median effective reachable sites S_x=6. S=3 real approaches show **0** reduction. Label reduction is not total RAM.
3. **Short lifecycle vs maintained demand.** Design-level median ratio **0.955** (6/16 wins); run-level **0.978** (23/48). Short-panel verdict: `EXACT_METHOD_NO_CLEAR_PERFORMANCE_ADVANTAGE`.
4. **Long localized revisions.** Under amendment `long-revision-demand-maintained-v1` (equivalent queries after every revision):
   - sparse update-only rebuild/repair median **5.70×**
   - full lifecycle maintained-demand/repair median **9.03×** (12/12 wins); per workload 9.70×, 10.40×, 8.16× and 1.49× (mixed with network-wide changes)
   - graph-only demand updates can be cheaper than index repair; repeated queries make the index advantageous
5. **Physical prediction limits.** Package 3 same-SOC rank-2: MedAE 63 s, reserve FP=0 (16/16 TN — no positive second-site feasibility evidence). Near-reserve stress still shows FP. Simulator scope only; not on-road validation.
6. **Historical invalidations retained.** Step 7 1.239×/2.119× remain `INVALID_AS_EQUAL_SERVICE_EVIDENCE`. Missed 1.5× local end-to-end goal retained (1.02 [0.85, 94.80]).

## Results package

`results/RESULTS.md` has six sections (study setting and correctness, charging accessibility, compression efficiency, computational performance, simulated physical validation, limitations) built on five main figures and four main tables, with three supplementary tables:

| Figure | Question | Table |
| --- | --- | --- |
| F01 study area | Where was the study run? | — |
| F02 charging accessibility | How much starting charge reaches the first and second options? | ST01 |
| F03 compression | How many stored labels does top-2 remove? | T01 |
| F04 computational performance | How long do 100 revisions take for each method? | T02, T03 |
| F05 feasibility validation | How often is the simulated feasibility decision wrong? | T04, ST03 |

The study map is drawn in WGS 84 / UTM zone 29N metres from Casablanca-SUMO road classes and a pinned OpenStreetMap coastline (`results/source/prior/study_area_map.json`, built by `scripts/build_study_area_map.py`). Every displayed statistic is recomputed from deposited records and checked against the sealed summaries during the build.

The method figure was withdrawn for the researcher to prepare. `paper/MANUSCRIPT.tex` still includes `F01_method.png` and `F02_study_area.png` (lines 39 and 54); the manuscript was not edited, so those references need updating when the manuscript is revised.

## Manuscript

Researcher-owned under `paper/`. Not modified by this release.

## Reproduction

```sh
python -m pip install -c requirements.lock.txt -e ".[dev,publication]"
dart-ev demo
dart-ev reproduce
python scripts/verify_final_release.py
python -m pytest
```

See `docs/reproducibility.md` and `docs/archives.md`.
