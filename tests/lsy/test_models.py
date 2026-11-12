import numpy as np
import pytest

from flightdelay.evaluation.split import assign_split
from flightdelay.models.baselines import PriorBaseline
from flightdelay.models.registry import build_models
from flightdelay.models.store import list_models, load_model, save_model
from flightdelay.models.train import fit_predict
from flightdelay.schema import TARGET, feature_columns, validate_predictions


def test_prior_baseline_predicts_training_delay_rate():
    model = PriorBaseline().fit(np.zeros((4, 1)), [1, 0, 0, 0])
    proba = model.predict_proba(np.zeros((3, 1)))
    assert proba.shape == (3, 2)
    assert np.allclose(proba[:, 1], 0.25)
    assert model.predict(np.zeros((3, 1))).tolist() == [0, 0, 0]


def test_registry_includes_a_baseline():
    models = build_models()
    assert "prior" in models
    assert all(hasattr(model, "predict_proba") for model in models.values())


def test_predictions_meet_contract_and_cover_held_out_flights(features_small):
    predictions, fitted = fit_predict(features_small)
    validate_predictions(predictions)
    split = assign_split(features_small["flight_date"])
    held_out = set(features_small.loc[split != "train", "flight_id"])
    for name in fitted:
        rows = predictions[predictions["model"] == name]
        assert set(rows["flight_id"]) == held_out
        assert set(rows["split"]) == {"valid", "test"}


def test_models_are_fitted_on_training_period_only(features_small):
    split = assign_split(features_small["flight_date"])
    predictions, _ = fit_predict(features_small, {"prior": PriorBaseline()})
    train_rate = features_small.loc[split == "train", TARGET].mean()
    assert np.allclose(predictions["y_prob"], train_rate)


def test_fit_predict_fails_without_training_rows(features_small):
    split = assign_split(features_small["flight_date"])
    with pytest.raises(ValueError):
        fit_predict(features_small[split == "test"])


def test_saved_model_gives_same_predictions(ws, features_small):
    columns = feature_columns(features_small)
    _, fitted = fit_predict(features_small)
    for name, model in fitted.items():
        save_model(ws, name, model)
    assert list_models(ws) == sorted(fitted)
    X = features_small[columns].head(50)
    assert np.allclose(load_model(ws, "logreg").predict_proba(X), fitted["logreg"].predict_proba(X))


def test_lightgbm_is_the_registered_main_model(features_small):
    pytest.importorskip("lightgbm")
    models = build_models()
    assert "lgbm" in models
    first, _ = fit_predict(features_small, {"lgbm": models["lgbm"]}, calibrated=())
    second, _ = fit_predict(features_small, {"lgbm": build_models()["lgbm"]}, calibrated=())
    validate_predictions(first)
    assert first["y_prob"].nunique() > 10
    assert np.allclose(first["y_prob"], second["y_prob"])  # 重跑结果相同
