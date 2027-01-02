# DART-EV

DART-EV maintains, for each state of a time-expanded road graph, the minimum starting charge needed to reach the best distinct charging sites, and repairs those thresholds after forecast revisions.

The manuscript results catalog is [`results/`](results/README.md).

## Scientific status

- Bounded two-site labels matched complete-site witnesses on 48 origin-condition cases.
- At a 300 s deadline, finite first ranks are 63, 61 and 48 of 64 origin-condition cases at 1, 2 and 5 s. Finite second ranks are 21, 13 and 5.
- Direct simulation at the model threshold plus 50 Wh: 14 of 91 sealed routes miss the 1,340 Wh reserve, all in rush hour.
- At one common charge equal to the second-site threshold plus 50 Wh, 32 of 43 complete pairs keep both routes feasible.
- Three-site matched timing completed 288 of 288 lifecycles. At 5 s and eight queries, selective demand divided by repair is 1.640.
- On a constant 32-origin graph, maintained demand is faster than repair at one queried origin. The 2.059 ratio applies only to 32 queried origins.

Demand, traffic and battery outcomes are simulated. Sites beyond the three curated Casablanca access proxies are hypothetical.

## Install and check

Python 3.11 or 3.12.

```sh
python -m pip install -c requirements.lock.txt -e ".[dev,publication,data]"
dart-ev demo
python -m pytest
python -m dart_ev.flagship.manuscript_gallery --check
```

Regenerate the catalog from deposited measurements:

```sh
python -m dart_ev.flagship.manuscript_gallery
```

## Layout

- `src/dart_ev/` — method, studies and catalog builder
- `tests/` — exactness and catalog checks
- `configs/` — frozen protocols
- `results/` — manuscript figures, tables, source data and working measurements
- `EV-Charging-Accessibility-Dataset-V1/` — published dataset archive
- `EV-Charging-Accessibility-Dataset/` — later dataset package for Zenodo
- `dataset/` — working copy of the later measurements
- `dataset_update/` — later measurements staged for archive checks
- `dataset_update_final_revision/` — final-revision measurements staged for a later release
- `archive/` — sealed historical deposits
- `paper/` — researcher manuscript files
- `proofs/` — certificate and reuse notes

The published Version 1 dataset and DOI are unchanged. `EV-Charging-Accessibility-Dataset/` is the later deposit package. `dataset/` is a working copy of those later measurements. `dataset_update/` and `dataset_update_final_revision/` stage later measurements for archive checks. Distinct experimental records also remain under `results/flagship/`.
