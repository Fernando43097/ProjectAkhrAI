"""Konfigurasi terpusat (3 kelas: Lancar, Normal, Padat).

Semua konstanta (path, profil ruas jalan, cuaca, status kepadatan, fitur model)
ada di SINI saja.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

# --------------------------------------------------------------------------- #
# Path
# --------------------------------------------------------------------------- #
BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "TrafficTwoMonth.csv"
ARTIFACT_DIR = BASE_DIR / "artifacts"
MODEL_PATH = ARTIFACT_DIR / "traffic_rf_model.joblib"
PROFILE_PATH = ARTIFACT_DIR / "historical_traffic_profile.csv"
METRICS_PATH = ARTIFACT_DIR / "model_metrics.json"
EVAL_IMG_PATH = ARTIFACT_DIR / "model_evaluation.png"

TIMEZONE = "Asia/Jakarta"

# --------------------------------------------------------------------------- #
# 3 Kelas Kepadatan (high + heavy digabung -> padat)
# --------------------------------------------------------------------------- #
CLASS_ORDER = ["low", "normal", "padat"]
RAW_LABEL_MAP = {
    "low": "low",
    "normal": "normal",
    "high": "padat",
    "heavy": "padat",
}
SEVERITY = {"low": 1.0, "normal": 2.0, "padat": 3.0}


@dataclass(frozen=True)
class StatusInfo:
    label: str
    short: str
    buffer: str
    color: str
    emoji: str
    badge_bg: str
    badge_text: str
    badge_border: str


STATUS_INFO: dict[str, StatusInfo] = {
    "low": StatusInfo(
        "Lancar", "LANCAR", "+0–5 menit", "#16a34a", "🟢",
        "#d1fae5", "#065f46", "#6ee7b7",
    ),
    "normal": StatusInfo(
        "Normal", "NORMAL", "+5–15 menit", "#d97706", "🟡",
        "#fef3c7", "#92400e", "#fcd34d",
    ),
    "padat": StatusInfo(
        "Padat", "PADAT", "+20–40 menit", "#dc2626", "🔴",
        "#fee2e2", "#991b1b", "#fca5a5",
    ),
}

# --------------------------------------------------------------------------- #
# Hari & jam
# --------------------------------------------------------------------------- #
DAY_OPTIONS = {
    "Senin": ("Monday", 0),
    "Selasa": ("Tuesday", 1),
    "Rabu": ("Wednesday", 2),
    "Kamis": ("Thursday", 3),
    "Jumat": ("Friday", 4),
    "Sabtu": ("Saturday", 5),
    "Minggu": ("Sunday", 6),
}
DAY_TO_NUM = {eng: num for eng, num in DAY_OPTIONS.values()}
DAY_LABELS = list(DAY_OPTIONS.keys())

RUSH_HOURS = (7, 8, 9, 16, 17, 18, 19)
MINUTES = (0, 15, 30, 45)

# --------------------------------------------------------------------------- #
# Cuaca (asumsi pengali jumlah kendaraan)
# --------------------------------------------------------------------------- #
WEATHER_OPTIONS = {
    "Cerah": {"icon": "☀️", "multiplier": 1.00},
    "Mendung": {"icon": "⛅", "multiplier": 1.08},
    "Hujan": {"icon": "🌧️", "multiplier": 1.25},
}


# --------------------------------------------------------------------------- #
# Ruas jalan (pengali = asumsi simulasi, koordinat = perkiraan untuk peta)
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class RoadProfile:
    name: str
    short: str
    car: float
    bike: float
    bus: float
    truck: float
    lat: float
    lon: float


_ROADS = [
    RoadProfile("Jl. Jenderal Sudirman (Arteri Utama)", "Sudirman",
                1.25, 1.15, 1.30, 0.80, -6.2080, 106.8200),
    RoadProfile("Jl. Letjen S. Parman (Grogol - Slipi)", "S. Parman",
                1.20, 1.25, 1.20, 1.10, -6.1790, 106.7930),
    RoadProfile("Jl. Daan Mogot (Koridor Komuter & Logistik)", "Daan Mogot",
                1.15, 1.30, 1.10, 1.40, -6.1530, 106.7350),
    RoadProfile("Jl. Gatot Subroto (Kuningan - Semanggi)", "Gatot Subroto",
                1.22, 1.18, 1.25, 0.90, -6.2300, 106.8260),
    RoadProfile("Jl. Kemanggisan Raya (Jalur Alternatif Lokal)", "Kemanggisan",
                0.85, 1.10, 0.70, 0.60, -6.1990, 106.7830),
    RoadProfile("Jl. Panjang / Arteri Kelapa Dua (Alternatif Barat)", "Jl. Panjang",
                0.95, 1.15, 0.85, 0.85, -6.1870, 106.7690),
]
ROAD_PROFILES: dict[str, RoadProfile] = {r.name: r for r in _ROADS}

# --------------------------------------------------------------------------- #
# Fitur model
# --------------------------------------------------------------------------- #
VEHICLE_COLS = ["CarCount", "BikeCount", "BusCount", "TruckCount"]
FEATURE_COLS = [
    "Hour", "Minute", "DayNum", "IsWeekend", "IsRushHour",
    *VEHICLE_COLS, "Total",
]


# --------------------------------------------------------------------------- #
# Geometri jalan untuk peta (jalur seperti traffic layer Google Maps)
# --------------------------------------------------------------------------- #
GEOMETRY_PATH = ARTIFACT_DIR / "road_geometry.json"


@dataclass(frozen=True)
class RoadGeo:
    name_regex: str        # dicocokkan dengan tag 'name' jalan di OpenStreetMap
    bbox: tuple            # (selatan, barat, utara, timur) agar tidak tertukar dgn jalan sejenama di kota lain
    fallback: tuple        # ((lat, lon), ...) garis perkiraan bila data OSM belum diambil / offline


# Kunci = RoadProfile.short. Fallback hanya PERKIRAAN kasar; jalur asli diambil dari OSM
# lewat `python fetch_geometry.py` (atau otomatis saat app pertama kali dibuka & online).
ROAD_GEO: dict[str, RoadGeo] = {
    "Sudirman": RoadGeo("Sudirman", (-6.2300, 106.7990, -6.1900, 106.8260),
                        ((-6.1951, 106.8230), (-6.2205, 106.8135), (-6.2262, 106.8010))),
    "S. Parman": RoadGeo("Parman", (-6.1950, 106.7830, -6.1600, 106.8050),
                         ((-6.1890, 106.7975), (-6.1668, 106.7897))),
    "Daan Mogot": RoadGeo("Daan Mogot", (-6.1800, 106.6900, -6.1350, 106.7900),
                          ((-6.1660, 106.7880), (-6.1550, 106.7400), (-6.1540, 106.7050))),
    "Gatot Subroto": RoadGeo("Gatot Subroto", (-6.2500, 106.8100, -6.2150, 106.8480),
                             ((-6.2200, 106.8140), (-6.2330, 106.8240), (-6.2440, 106.8420))),
    "Kemanggisan": RoadGeo("Kemanggisan", (-6.2100, 106.7720, -6.1880, 106.7900),
                           ((-6.1960, 106.7830), (-6.2050, 106.7800))),
    "Jl. Panjang": RoadGeo("^Jalan Panjang", (-6.2050, 106.7450, -6.1750, 106.7800),
                           ((-6.1900, 106.7600), (-6.1850, 106.7800))),
}
