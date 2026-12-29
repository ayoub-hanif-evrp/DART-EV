# Path redaction

The SUMO invocation records originally contained absolute workstation paths. Those local paths were replaced in this dataset copy with `REPOSITORY/` and `sumo.exe`.

The scientific simulation outputs were not edited: battery traces, trip information, vehicle routes, events, and the deposited outcome tables are byte copies of the experimental records.

Because the invocation text changed, the SHA-256 values stored inside each run `manifest.json` for `invocation.json` no longer match the redacted file. The dataset `MANIFEST.csv` records the published bytes.
