import numpy as np
import pytest

from config import CLASS_ORDER, FEATURE_COLS, ROAD_PROFILES
from core import (
    TARGET_COL, all_day_slots, best_departure, build_profile, engineer_features,
    load_raw, make_features, make_model, rank_routes, TrafficPredictor,
)

ROADS = list(ROAD_PROFILES)


@pytest.fixture(scope="module")
def df():
    return engineer_features(load_raw())


@pytest.fixture(scope="module")
def predictor(df):
    model = make_model().fit(df[FEATURE_COLS], df[TARGET_COL])
    return TrafficPredictor(model, build_profile(df))


def test_dataset_shape_and_three_classes(df):
    assert df["DayIndex"].nunique() == 62
    assert df.groupby("DayIndex").size().eq(96).all()
    assert set(df[TARGET_COL].unique()) == {"low", "normal", "padat"}


def test_profile_covers_every_slot(df):
    assert len(build_profile(df)) == 7 * 96


def test_make_features_columns():
    f = make_features([8], [15], [0], [0], [10], [5], [2], [1])
    assert list(f.columns) == FEATURE_COLS
    assert f.loc[0, "Total"] == 18 and f.loc[0, "IsRushHour"] == 1


def test_probabilities_sum_to_100(predictor):
    out = predictor.predict(ROADS[:3], 0, all_day_slots(), "Hujan")
    assert len(out) == 3 * 96
    assert np.allclose(out[[f"P_{c}" for c in CLASS_ORDER]].sum(axis=1), 100)
    assert out["RiskScore"].between(0, 100).all()


def test_rain_never_lowers_volume(predictor):
    sunny = predictor.predict(ROADS[:1], 1, [(8, 0)], "Cerah").iloc[0]
    rainy = predictor.predict(ROADS[:1], 1, [(8, 0)], "Hujan").iloc[0]
    assert rainy["Total"] >= sunny["Total"]


def test_minute_changes_volume(predictor):
    a = predictor.predict(ROADS[:1], 2, [(8, 0)]).iloc[0]["Total"]
    b = predictor.predict(ROADS[:1], 2, [(8, 45)]).iloc[0]["Total"]
    assert a != b


def test_holiday_uses_weekend_pattern(predictor):
    hol = predictor.predict(ROADS[:1], 0, [(8, 0)], holiday=True).iloc[0]["Total"]
    sun = predictor.predict(ROADS[:1], 6, [(8, 0)]).iloc[0]["Total"]
    assert hol == sun


def test_ranking_and_best_departure(predictor):
    day = predictor.predict(ROADS[:3], 0, all_day_slots())
    now = rank_routes(day[(day.Hour == 8) & (day.Minute == 0)])
    assert list(zip(now["RiskScore"].round(1), now["Total"])) == sorted(
        zip(now["RiskScore"].round(1), now["Total"])
    )
    dep = best_departure(day, (8, 0), 2)
    assert len(dep) == 3 and (dep["RiskDrop"] >= -1e-6).all()


def test_load_monotone_in_volume(predictor):
    out = predictor.predict(ROADS, 0, all_day_slots())
    s = out.sort_values("Total")
    assert s["Load"].is_monotonic_increasing
