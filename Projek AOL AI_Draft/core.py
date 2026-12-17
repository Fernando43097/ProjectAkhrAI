"""Logika inti (tanpa UI): data, fitur, model 3-kelas, dan estimasi berbasis probabilitas.

Dipakai bersama oleh app.py (web), predict_routes.py (CLI), train_model.py,
dan tests/. Dengan begitu rumus estimasi hanya ada di satu tempat.
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Iterable

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestClassifier

from config import (
    CLASS_ORDER, DAY_TO_NUM, DATA_PATH, FEATURE_COLS, METRICS_PATH, MINUTES,
    MODEL_PATH, PROFILE_PATH, RAW_LABEL_MAP, ROAD_PROFILES, RUSH_HOURS,
    SEVERITY, STATUS_INFO, VEHICLE_COLS, WEATHER_OPTIONS,
)

RAW_TARGET_COL = "Traffic Situation"
TARGET_COL = "TrafficClass"
PROFILE_KEYS = ["DayNum", "Hour", "Minute"]


# --------------------------------------------------------------------------- #
# Data & fitur
# --------------------------------------------------------------------------- #
def load_raw(path=DATA_PATH) -> pd.DataFrame:
    df = pd.read_csv(path)
    missing = {"Time", "Day of the week", RAW_TARGET_COL, *VEHICLE_COLS} - set(df.columns)
    if missing:
        raise ValueError(f"Kolom wajib tidak ada di dataset: {sorted(missing)}")
    return df


def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """Tambah Hour, Minute, DayNum, IsWeekend, IsRushHour, DayIndex, dan target 3 kelas."""
    out = df.copy()
    t = pd.to_datetime(out["Time"], format="%I:%M:%S %p")
    out["Hour"] = t.dt.hour
    out["Minute"] = t.dt.minute
    out["DayNum"] = out["Day of the week"].map(DAY_TO_NUM)
    out["IsWeekend"] = (out["DayNum"] >= 5).astype(int)
    out["IsRushHour"] = out["Hour"].isin(RUSH_HOURS).astype(int)
    out["Total"] = out[VEHICLE_COLS].sum(axis=1)

    # Gabungkan 'high' + 'heavy' menjadi 'padat' -> 3 kelas: low, normal, padat
    out[TARGET_COL] = out[RAW_TARGET_COL].map(RAW_LABEL_MAP)
    if out[TARGET_COL].isna().any():
        raise ValueError("Ada nilai label kemacetan yang tidak dikenali di dataset.")

    # DayIndex = nomor urut hari (0,1,2,...) untuk GroupKFold per hari utuh
    out["DayIndex"] = ((out["Hour"] == 0) & (out["Minute"] == 0)).cumsum() - 1
    if out["DayNum"].isna().any():
        raise ValueError("Ada nama hari yang tidak dikenali di kolom 'Day of the week'.")
    if out.groupby("DayIndex")["DayNum"].nunique().max() > 1:
        raise ValueError("Urutan baris dataset tidak kronologis (satu hari berisi >1 nama hari).")
    return out


def make_features(hour, minute, day_num, is_weekend, car, bike, bus, truck) -> pd.DataFrame:
    """Satu-satunya tempat yang merakit baris fitur untuk model."""
    car, bike, bus, truck = (np.asarray(x) for x in (car, bike, bus, truck))
    hour = np.asarray(hour)
    frame = pd.DataFrame({
        "Hour": hour,
        "Minute": np.asarray(minute),
        "DayNum": np.asarray(day_num),
        "IsWeekend": np.asarray(is_weekend).astype(int),
        "IsRushHour": np.isin(hour, RUSH_HOURS).astype(int),
        "CarCount": car, "BikeCount": bike, "BusCount": bus, "TruckCount": truck,
        "Total": car + bike + bus + truck,
    })
    return frame[FEATURE_COLS]


def build_profile(df: pd.DataFrame, smooth_window: int = 3) -> pd.DataFrame:
    """Rata-rata volume kendaraan per (hari, jam, menit) = 7 x 96 = 672 baris."""
    prof = (df.groupby(PROFILE_KEYS, as_index=False)[VEHICLE_COLS].mean()
              .sort_values(PROFILE_KEYS).reset_index(drop=True))
    if smooth_window and smooth_window > 1:
        k = smooth_window // 2
        parts = []
        for _, g in prof.groupby("DayNum"):
            ext = pd.concat([g.tail(k), g, g.head(k)])
            sm = ext[VEHICLE_COLS].rolling(smooth_window, center=True).mean().iloc[k:-k]
            g = g.copy()
            g[VEHICLE_COLS] = sm.to_numpy()
            parts.append(g)
        prof = pd.concat(parts, ignore_index=True)
    prof[VEHICLE_COLS] = prof[VEHICLE_COLS].round(2)
    prof["Total"] = prof[VEHICLE_COLS].sum(axis=1).round(2)
    return prof


# --------------------------------------------------------------------------- #
# Model
# --------------------------------------------------------------------------- #
def make_model() -> RandomForestClassifier:
    return RandomForestClassifier(
        n_estimators=200,
        max_depth=15,
        min_samples_leaf=2,
        class_weight="balanced_subsample",
        random_state=42,
        n_jobs=-1,
    )


def save_artifacts(model, profile: pd.DataFrame, metrics: dict | None = None) -> None:
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "model": model,
            "feature_cols": FEATURE_COLS,
            "class_order": CLASS_ORDER,
            "sklearn_version": sklearn.__version__,
            "trained_at": datetime.now().isoformat(timespec="seconds"),
        },
        MODEL_PATH,
        compress=3,
    )
    profile.to_csv(PROFILE_PATH, index=False)
    if metrics is not None:
        METRICS_PATH.write_text(json.dumps(metrics, indent=2, ensure_ascii=False))


def train_from_csv(path=DATA_PATH):
    df = engineer_features(load_raw(path))
    model = make_model().fit(df[FEATURE_COLS], df[TARGET_COL])
    return model, build_profile(df)


def load_or_train() -> tuple["TrafficPredictor", str]:
    """Muat model 3-kelas dari disk; latih ulang otomatis jika beda versi / belum ada."""
    try:
        bundle = joblib.load(MODEL_PATH)
        profile = pd.read_csv(PROFILE_PATH)
        ok = (
            bundle.get("sklearn_version") == sklearn.__version__
            and list(bundle.get("feature_cols", [])) == FEATURE_COLS
            and list(bundle.get("class_order", [])) == CLASS_ORDER
            and {"Minute", *PROFILE_KEYS}.issubset(profile.columns)
        )
        if ok:
            return TrafficPredictor(bundle["model"], profile), "disk"
    except Exception:
        pass

    model, profile = train_from_csv()
    try:
        save_artifacts(model, profile)
    except OSError:
        pass
    return TrafficPredictor(model, profile), "dilatih ulang"


def load_metrics() -> dict | None:
    try:
        return json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


# --------------------------------------------------------------------------- #
# Estimasi berbasis Probabilitas & Risiko Kepadatan
# --------------------------------------------------------------------------- #
def all_day_slots() -> list[tuple[int, int]]:
    return [(h, m) for h in range(24) for m in MINUTES]


def risk_level_from_score(score: float) -> str:
    """Petakan Skor Risiko Padat (0..100) ke tingkat visual."""
    if score < 35.0:
        return "low"
    if score < 68.0:
        return "normal"
    return "padat"


def format_proba_summary(row) -> str:
    """Format ringkas probabilitas: 'Lancar 10% · Normal 62% · Padat 28%'."""
    return (
        f"Lancar {row['P_low']:.0f}% · "
        f"Normal {row['P_normal']:.0f}% · "
        f"Padat {row['P_padat']:.0f}%"
    )


class TrafficPredictor:
    def __init__(self, model, profile: pd.DataFrame):
        self.model = model
        self.profile = profile.set_index(PROFILE_KEYS)[VEHICLE_COLS]
        self._hist_totals = np.sort(self.profile.sum(axis=1).to_numpy())
        classes = list(model.classes_)
        self._order = [classes.index(c) for c in CLASS_ORDER]

    def predict(
        self,
        roads: Iterable[str],
        day_num: int,
        slots: list[tuple[int, int]],
        weather: str = "Cerah",
        holiday: bool = False,
    ) -> pd.DataFrame:
        """Hitung distribusi probabilitas 3 kelas & Skor Risiko Padat (0..100)."""
        roads = list(roads)
        profile_day = 6 if holiday else day_num
        is_weekend = holiday or day_num >= 5
        w_mult = WEATHER_OPTIONS[weather]["multiplier"]

        idx = pd.MultiIndex.from_tuples([(profile_day, h, m) for h, m in slots], names=PROFILE_KEYS)
        base = self.profile.reindex(idx)
        if base.isna().any().any():
            raise KeyError("Profil historis tidak lengkap untuk slot waktu yang diminta.")
        base = base.to_numpy()

        frames = []
        for road in roads:
            rp = ROAD_PROFILES[road]
            mult = np.array([rp.car, rp.bike, rp.bus, rp.truck]) * w_mult
            counts = np.round(base * mult).astype(int)
            hours = np.array([h for h, _ in slots])
            minutes = np.array([m for _, m in slots])
            feat = make_features(
                hours, minutes,
                np.full(len(slots), day_num),
                np.full(len(slots), is_weekend),
                counts[:, 0], counts[:, 1], counts[:, 2], counts[:, 3],
            )
            frames.append(feat.assign(Road=road))
        feats = pd.concat(frames, ignore_index=True)

        proba = self.model.predict_proba(feats[FEATURE_COLS])[:, self._order]
        pred_idx = proba.argmax(axis=1)
        sev = np.array([SEVERITY[c] for c in CLASS_ORDER])  # [1.0, 2.0, 3.0]
        index = proba @ sev  # 1.0 (lancar) .. 3.0 (padat)

        # Skor Risiko Padat (0..100) = ekspektasi probabilitas (0*P_low + 50*P_normal + 100*P_padat)
        risk_score = (index - 1.0) / 2.0 * 100.0
        risk_status = [risk_level_from_score(s) for s in risk_score]

        out = pd.DataFrame({
            "Road": feats["Road"],
            "Short": feats["Road"].map(lambda r: ROAD_PROFILES[r].short),
            "Hour": feats["Hour"],
            "Minute": feats["Minute"],
            "Time": feats["Hour"].map("{:02d}".format) + ":" + feats["Minute"].map("{:02d}".format),
            "Car": feats["CarCount"], "Bike": feats["BikeCount"],
            "Bus": feats["BusCount"], "Truck": feats["TruckCount"],
            "Total": feats["Total"],
            "DominantClass": [CLASS_ORDER[i] for i in pred_idx],
            "Status": risk_status,
            "Confidence": proba.max(axis=1) * 100.0,
            "Index": index,
            "Score": risk_score,
            "RiskScore": risk_score,
        })
        out["StatusRank"] = out["Status"].map({c: i for i, c in enumerate(CLASS_ORDER)})
        out["Load"] = (
            np.searchsorted(self._hist_totals, out["Total"].to_numpy(), side="right")
            / len(self._hist_totals) * 100.0
        )
        for j, c in enumerate(CLASS_ORDER):
            out[f"P_{c}"] = proba[:, j] * 100.0
        out["ProbaSummary"] = [
            f"Lancar {out['P_low'].iloc[k]:.0f}% · Normal {out['P_normal'].iloc[k]:.0f}% · Padat {out['P_padat'].iloc[k]:.0f}%"
            for k in range(len(out))
        ]
        out["Buffer"] = out["Status"].map(lambda s: STATUS_INFO[s].buffer)
        return out


def rank_routes(df_now: pd.DataFrame) -> pd.DataFrame:
    """Urutkan rute berdasarkan Tingkat Risiko Padat (RiskScore) terendah, lalu volume kendaraan terendah."""
    return (
        df_now.assign(_risk_round=df_now["RiskScore"].round(1))
        .sort_values(["_risk_round", "Total"])
        .drop(columns=["_risk_round"])
        .reset_index(drop=True)
    )


def best_departure(df_day: pd.DataFrame, now_hm: tuple[int, int], window_hours: float) -> pd.DataFrame:
    """Per ruas: slot dengan Tingkat Risiko Padat terendah dalam +-window_hours."""
    now_min = now_hm[0] * 60 + now_hm[1]
    t = df_day["Hour"] * 60 + df_day["Minute"]
    win = df_day[(t - now_min).abs() <= window_hours * 60].copy()
    win["delta"] = (win["Hour"] * 60 + win["Minute"]) - now_min
    rows = []
    for road, g in win.groupby("Road", sort=False):
        cur = g[g["delta"] == 0].iloc[0]
        best = (
            g.assign(_d=g["delta"].abs(), _risk_round=g["RiskScore"].round(1))
            .sort_values(["_risk_round", "Total", "_d"])
            .iloc[0]
        )
        rows.append({
            "Road": road, "Short": cur["Short"],
            "NowTime": cur["Time"], "NowScore": cur["RiskScore"], "NowStatus": cur["Status"],
            "BestTime": best["Time"], "BestScore": best["RiskScore"], "BestStatus": best["Status"],
            "NowLoad": cur["Load"], "BestLoad": best["Load"],
            "RiskDrop": cur["RiskScore"] - best["RiskScore"],
            "Gain": cur["Load"] - best["Load"],
            "ShiftMin": int(best["delta"]),
        })
    return pd.DataFrame(rows)
