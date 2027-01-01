# Commands

All commands were run from the repository root with `PYTHONPATH=src`.

```text
python -m dart_ev.flagship.review2 freeze
python -m dart_ev.flagship.review2 pairs
python -m dart_ev.flagship.review2 traces
python -m dart_ev.flagship.review2 losses
python -m dart_ev.flagship.review2 k2
python -m dart_ev.flagship.review2 sumo
python -m dart_ev.flagship.review2 direct
python -m dart_ev.flagship.review2 forecast
python -m dart_ev.flagship.review2 timing-pilot
python -m dart_ev.flagship.review2 timing
python -m dart_ev.flagship.review2 analyze-timing
python -m dart_ev.flagship.review2 verify-timing
python -m dart_ev.flagship.review2 timing25
python -m dart_ev.flagship.review2 analyze-timing25
python -m dart_ev.flagship.review2_report
python -m dart_ev.flagship.dataset_update
python -m pytest tests/test_review2.py -q
```

`review2_report` regenerates the figures and checks every reported timing ratio against the raw lifecycle rows. `dataset_update` writes LF text files and then checks every staged size and SHA-256 checksum. `timing25` resumes from existing files under `results/flagship/review2/timing25/jobs/`. The published dataset, the manuscript, historical deposits and sealed follow-up inputs were not rewritten.
