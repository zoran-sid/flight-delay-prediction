"""真实实现串起来跑：原始表 → 清洗 → 特征 → 训练 → 评价 → 解释。"""

import pandas as pd

from flightdelay import sample
from flightdelay.data.clean import clean_flights
from flightdelay.pipeline import STAGES, check, run_all, run_stage


def test_full_pipeline_on_sample(ws):
    run_all(ws)
    assert all("符合契约" in message for message in check(ws))
    metrics = pd.read_csv(ws.metrics_path).set_index(["model", "split"])
    assert metrics.loc[("logreg", "test"), "pr_auc"] > metrics.loc[("prior", "test"), "pr_auc"]
    assert (ws.report_dir("yht") / "missing_summary.csv").exists()
    assert (ws.report_dir("gsb") / "delay_rate_by_dep_hour.png").exists()
    assert (ws.report_dir("gsb") / "importance_logreg.csv").exists()
    assert (ws.report_dir("tyx") / "pr_auc_by_model.png").exists()


def test_running_one_stage_builds_missing_upstream(ws):
    run_stage("evaluate", ws)
    assert ws.clean_path.exists() and ws.features_path.exists() and ws.predictions_path.exists()
    assert ws.metrics_path.exists()


def test_every_stage_with_dependants_declares_an_output():
    needed = {upstream for stage in STAGES.values() for upstream in stage.needs}
    assert all(STAGES[name].output is not None for name in needed)


def test_cleaning_recovers_the_labelled_sample_flights():
    expected = sample.make_clean(1200).set_index("flight_id")
    cleaned = clean_flights(sample.make_raw(1200)).set_index("flight_id")
    assert set(cleaned.index) < set(expected.index)
    expected = expected.loc[cleaned.index]
    for name in ("carrier", "origin", "crs_dep_time", "arr_delay", "is_delayed"):
        assert (cleaned[name].to_numpy() == expected[name].to_numpy()).all()
    assert (cleaned["crs_dep_ts"].to_numpy() == expected["crs_dep_ts"].to_numpy()).all()
