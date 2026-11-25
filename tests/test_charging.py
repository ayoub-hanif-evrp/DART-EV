import pandas as pd

from dart_ev.data.charging import dedupe_physical_sites


def test_dedupe_flags_co_located():
    df = pd.DataFrame(
        [
            {"source_id": "a/1", "latitude": 33.5, "longitude": -7.6},
            {"source_id": "a/2", "latitude": 33.5, "longitude": -7.6},
        ]
    )
    out = dedupe_physical_sites(df)
    assert out.loc[out["source_id"] == "a/2", "canonical_id"].iloc[0] == "a/1"