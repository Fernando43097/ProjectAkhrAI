"""Latih & evaluasi model 3 kelas (Lancar, Normal, Padat).  Jalankan:  python train_model.py

Yang dihasilkan di folder artifacts/:
  traffic_rf_model.joblib          model final (dilatih di semua data)
  historical_traffic_profile.csv   profil rata-rata volume per hari x jam x menit
  model_metrics.json               metrik evaluasi jujur (GroupKFold per hari utuh)
  model_evaluation.png             confusion matrix 3x3 + feature importance
"""
from __future__ import annotations

import warnings
from datetime import datetime

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import GroupKFold

from config import CLASS_ORDER, EVAL_IMG_PATH, FEATURE_COLS, STATUS_INFO, VEHICLE_COLS
from core import (
    PROFILE_KEYS, TARGET_COL, build_profile, engineer_features, load_raw,
    make_features, make_model, save_artifacts,
)

warnings.filterwarnings("ignore", category=UserWarning)
RANK = {c: i for i, c in enumerate(CLASS_ORDER)}
N_SPLITS = 5
LABELS_ID = [STATUS_INFO[c].label for c in CLASS_ORDER]


def _scores(y_true, y_pred) -> dict:
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, average="macro", labels=CLASS_ORDER)), 4),
    }


def evaluate(df: pd.DataFrame, smooth_window: int = 3):
    """Cross-validation per HARI utuh (GroupKFold) untuk 3 kelas."""
    groups = df["DayIndex"]
    y_all, pa_all, pb_all, pc_all = [], [], [], []

    for tr_idx, te_idx in GroupKFold(n_splits=N_SPLITS).split(df, groups=groups):
        tr, te = df.iloc[tr_idx], df.iloc[te_idx]
        model = make_model().fit(tr[FEATURE_COLS], tr[TARGET_COL])

        # A. input = jumlah kendaraan asli
        pa = model.predict(te[FEATURE_COLS])

        # B. input = estimasi volume historis (yang dipakai aplikasi)
        prof = build_profile(tr, smooth_window).set_index(PROFILE_KEYS)[VEHICLE_COLS]
        exp = prof.reindex(pd.MultiIndex.from_frame(te[PROFILE_KEYS])).round().astype(int).to_numpy()
        feats = make_features(
            te["Hour"], te["Minute"], te["DayNum"], te["IsWeekend"],
            exp[:, 0], exp[:, 1], exp[:, 2], exp[:, 3],
        )
        pb = model.predict(feats)

        # C. baseline tebakan kelas terbanyak per (hari, jam)
        mode = tr.groupby(["DayNum", "Hour"])[TARGET_COL].agg(lambda s: s.value_counts().idxmax())
        pc = mode.reindex(pd.MultiIndex.from_frame(te[["DayNum", "Hour"]])).fillna("normal").to_numpy()

        y_all.append(te[TARGET_COL].to_numpy())
        pa_all.append(pa)
        pb_all.append(pb)
        pc_all.append(pc)

    y, pa, pb, pc = (np.concatenate(x) for x in (y_all, pa_all, pb_all, pc_all))
    within_one = float(np.mean([abs(RANK[a] - RANK[b]) <= 1 for a, b in zip(y, pb)]))
    per_class = f1_score(y, pb, average=None, labels=CLASS_ORDER)
    return {
        "classifier_on_counts": _scores(y, pa),
        "end_to_end_forecast": {**_scores(y, pb), "within_one_level": round(within_one, 4)},
        "baseline_majority_by_day_hour": _scores(y, pc),
        "per_class_f1_end_to_end": {c: round(float(v), 4) for c, v in zip(CLASS_ORDER, per_class)},
    }, (y, pa, pb)


def plot_evaluation(y, pa, pb, model, path) -> None:
    n_cls = len(CLASS_ORDER)
    fig, axes = plt.subplots(1, 3, figsize=(16.5, 5.0))
    for ax, pred, title in (
        (axes[0], pa, "A. Klasifikasi dari jumlah kendaraan asli"),
        (axes[1], pb, "B. Perkiraan end-to-end (3 kelas)"),
    ):
        cm = confusion_matrix(y, pred, labels=CLASS_ORDER)
        ax.imshow(cm, cmap="Blues")
        ax.set_xticks(range(n_cls), LABELS_ID)
        ax.set_yticks(range(n_cls), LABELS_ID)
        ax.set_xlabel("Estimasi Model")
        ax.set_ylabel("Aktual")
        ax.set_title(
            f"{title}\nacc {accuracy_score(y, pred) * 100:.1f}% (CV per-hari)",
            fontsize=10,
            fontweight="bold",
        )
        for i in range(n_cls):
            for j in range(n_cls):
                ax.text(
                    j, i, cm[i, j], ha="center", va="center",
                    color="white" if cm[i, j] > cm.max() / 2 else "#111",
                )
    imp = pd.Series(model.feature_importances_, index=FEATURE_COLS).sort_values()
    axes[2].barh(imp.index, imp.values, color="#2b6cb0")
    axes[2].set_title("Feature importance (model 3 kelas)", fontsize=10, fontweight="bold")
    axes[2].set_xlabel("Importance")
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def main() -> None:
    df = engineer_features(load_raw())
    n_days = int(df["DayIndex"].nunique())
    print(f"Dataset: {len(df)} baris, {n_days} hari utuh x 96 slot/15 menit")
    print("Distribusi 3 kelas:", df[TARGET_COL].value_counts().to_dict())

    metrics, (y, pa, pb) = evaluate(df)
    for k, v in metrics.items():
        print(f"{k:34s} {v}")

    model = make_model().fit(df[FEATURE_COLS], df[TARGET_COL])
    profile = build_profile(df)
    metrics.update({
        "trained_at": datetime.now().isoformat(timespec="seconds"),
        "sklearn_version": sklearn.__version__,
        "n_rows": int(len(df)),
        "n_days": n_days,
        "cv": f"GroupKFold({N_SPLITS}) per hari utuh",
        "class_distribution": {k: int(v) for k, v in df[TARGET_COL].value_counts().items()},
        "feature_importance": {
            k: round(float(v), 4)
            for k, v in sorted(zip(FEATURE_COLS, model.feature_importances_), key=lambda kv: -kv[1])
        },
    })
    save_artifacts(model, profile, metrics)
    plot_evaluation(y, pa, pb, model, EVAL_IMG_PATH)
    print("\nTersimpan di folder artifacts/ (model 3 kelas, profil, metrik, grafik).")


if __name__ == "__main__":
    main()
