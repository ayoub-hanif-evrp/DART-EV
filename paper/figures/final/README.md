# Publication figures

Regenerate with:

```powershell
$env:PYTHONPATH = "src"; python -m dart_ev.flagship.final_figures
```

The script only reads committed results; it does not run experiments or modify numerical results. Each figure is exported as vector PDF (TrueType fonts embedded), SVG (text kept as text), and 600-DPI PNG. Widths follow journal columns: 90 mm (single), 140 mm (1.5), 190 mm (double). Captions with interpretations, sample sizes and caveats are in `CAPTIONS.md`. Plotted values are in `source_data/`.

| File | Content | Source |
| --- | --- | --- |
| `Fig1_study_area` | Network, curated and hypothetical sites, origins, disrupted roads | `results/source/prior/{study_area_map,network_display}.json`, `configs/flagship/validation_v2/traces.json`, placement of the 100-site B00 job in `final_eval` |
| `Fig2_mechanism` | Top-k labels, disruption cone, localized repair (toy DAG) | Computed in the script |
| `Fig3_scalability` | Lifecycle time and paired speedups vs sites, 8 blocks | `final_eval` `blocks` panel |
| `Fig4_index_efficiency` | Label reduction, rank sensitivity, memory | `final_eval` `rank` and `memory` panels |
| `Fig5_dynamic_repair` | Repair vs rebuild under local-low, local-high, mixed | `final_audit/run_corrected_timing`, `final_eval` `blocks`, `scale_v1` `core_inventory` |
| `Fig6_cache` | Controlled and natural cache workloads | `final_eval` `cache_controlled`, `cache_natural` |
| `Fig7_accessibility` | Rank availability, single-outage recovery, R2 − R1 | `final_eval/run_final_eval/accessibility_corrected.json` only |
| `Fig8_temporal_scalability` | Cold time, speedup, graph size, memory across 5–30 min | `final_eval` `rank` and `horizon` panels, `scale_v2` `horizon` panel |
| `FigS1_placement_seeds` | Seed robustness on B00 and B04 | `final_eval` `blocks`, `placements` |
| `FigS2_block_ratios` | Per-block ratio heatmaps | `final_eval` `blocks` |
| `FigS3_deadline_accessibility` | 5 vs 10 min accessibility on B00 | `accessibility_corrected.json` |
| `Table_exactness` | Exactness checks, 0 mismatches | `final_eval` correctness jobs, `agree_with_allsite` flags, `accessibility_corrected.json` |

Paths without a prefix are under `results/flagship/`; `final_eval` is `results/flagship/final_eval/run_final_eval/rows.jsonl`. The quarantined `tables/accessibility.*` from the original run is not used.

Style: Okabe–Ito colours fixed per method (vermillion full rebuild, orange full repair, sky-blue top-k rebuild, blue DART-EV, green cached top-k, pink cached demand), with filled/open markers and solid/dashed lines distinguishing repair/rebuild. Hypothetical site counts sit on a light-grey band. Individual observations are always drawn under the medians.
