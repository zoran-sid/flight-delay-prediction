"""Raw -> clean cohort changes must not alter another target's donor context."""

import numpy as np
import pandas as pd

from flightdelay.config import Workspace
from flightdelay.data.run import run as clean_stage
from flightdelay.features.run import run as feature_stage
from flightdelay.schema import feature_columns


def test_pipeline_uses_raw_donors_even_when_future_arrival_label_disappears(tmp_path, raw_small):
    raw = raw_small.head(3).copy().reset_index(drop=True)
    raw["FlightDate"] = "2025-05-03"
    raw["Origin"], raw["Dest"] = "ATL", "ORD"
    raw["Tail_Number"] = ["N1", "N2", "N3"]
    raw["CRSDepTime"], raw["CRSArrTime"] = [600, 800, 1200], [630, 830, 1230]
    raw["CRSElapsedTime"], raw["DepDelay"] = 90.0, 0.0
    raw["ArrDelay"] = [400.0, 300.0, 0.0]
    raw["Cancelled"] = raw["Diverted"] = 0.0
    ws = Workspace("real", root=tmp_path)
    ws.dataset_path.parent.mkdir(parents=True)
    raw.to_parquet(ws.dataset_path, index=False)
    clean_stage(ws)
    feature_stage(ws)
    before = pd.read_parquet(ws.features_path).set_index("flight_id")
    raw.loc[0, "ArrDelay"] = np.nan  # Outcome not available at target 2's T=10:00.
    raw.to_parquet(ws.dataset_path, index=False)
    clean_stage(ws)
    feature_stage(ws)
    after = pd.read_parquet(ws.features_path).set_index("flight_id")
    assert 0 in before.index and 0 not in after.index
    columns = feature_columns(before.reset_index())
    pd.testing.assert_series_equal(before.loc[2, columns], after.loc[2, columns])
