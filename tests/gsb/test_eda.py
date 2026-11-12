import pandas as pd
from sklearn.linear_model import LogisticRegression

from flightdelay.eda.explain import permutation_table
from flightdelay.eda.patterns import delay_rate_by, plot_delay_rate, with_dep_hour
from flightdelay.schema import TARGET, feature_columns


def test_delay_rate_by_exact_values():
    clean = pd.DataFrame({"carrier": ["AA", "AA", "AA", "DL"], TARGET: [1, 0, 0, 1]})
    table = delay_rate_by(clean, "carrier")
    assert table.to_dict("list") == {
        "carrier": ["AA", "DL"],
        "flights": [3, 1],
        "delayed": [1, 1],
        "delay_rate": [1 / 3, 1.0],
    }


def test_delay_rate_by_covers_every_flight(clean_small):
    table = delay_rate_by(clean_small, "carrier")
    assert table["flights"].sum() == len(clean_small)
    assert table["delayed"].sum() == clean_small[TARGET].sum()
    assert table["delay_rate"].between(0, 1).all()


def test_with_dep_hour_does_not_modify_input(clean_small):
    before = list(clean_small.columns)
    hours = with_dep_hour(clean_small)["dep_hour"]
    assert list(clean_small.columns) == before
    assert hours.between(0, 23).all()


def test_plot_delay_rate_writes_file(tmp_path, clean_small):
    table = delay_rate_by(with_dep_hour(clean_small), "dep_hour")
    path = plot_delay_rate(table, "dep_hour", tmp_path / "plots" / "hour.png")
    assert path.exists() and path.stat().st_size > 0


def test_permutation_table_has_one_row_per_feature(features_small):
    columns = feature_columns(features_small)
    X, y = features_small[columns], features_small[TARGET]
    model = LogisticRegression(max_iter=500).fit(X, y)
    table = permutation_table(model, X, y, n_repeats=2, max_rows=500)
    assert sorted(table["feature"]) == sorted(columns)
    assert table["importance_mean"].is_monotonic_decreasing
