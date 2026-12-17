"""Versi command-line (output probabilitas 3 kelas & Skor Risiko Padat).  Contoh:

    python predict_routes.py --day Senin --time 08:00 --weather Hujan
    python predict_routes.py --day Jumat --time 17:30 --roads Sudirman "S. Parman" --holiday
"""
from __future__ import annotations

import argparse

import pandas as pd

from config import DAY_OPTIONS, ROAD_PROFILES, WEATHER_OPTIONS
from core import load_or_train, rank_routes


def resolve_roads(names: list[str]) -> list[str]:
    by_short = {r.short.lower(): r.name for r in ROAD_PROFILES.values()}
    resolved = []
    for n in names:
        key = n.lower()
        if n in ROAD_PROFILES:
            resolved.append(n)
        elif key in by_short:
            resolved.append(by_short[key])
        else:
            raise SystemExit(f"Ruas tidak dikenal: {n!r}. Pilihan: {', '.join(r.short for r in ROAD_PROFILES.values())}")
    return resolved


def main() -> None:
    p = argparse.ArgumentParser(description="Perkiraan tingkat kepadatan per ruas jalan (3 kelas)")
    p.add_argument("--day", default="Senin", choices=list(DAY_OPTIONS))
    p.add_argument("--time", default="08:00", help="HH:MM (dibulatkan ke 15 menit)")
    p.add_argument("--weather", default="Cerah", choices=list(WEATHER_OPTIONS))
    p.add_argument("--holiday", action="store_true", help="anggap tanggal merah (pola hari Minggu)")
    p.add_argument("--roads", nargs="+", default=["Sudirman", "S. Parman", "Kemanggisan"])
    args = p.parse_args()

    try:
        hour, minute = (int(x) for x in args.time.split(":"))
        assert 0 <= hour < 24 and 0 <= minute < 60
    except (ValueError, AssertionError):
        raise SystemExit("Format --time harus HH:MM, mis. 08:15")
    minute = (minute // 15) * 15

    predictor, _ = load_or_train()
    _, day_num = DAY_OPTIONS[args.day]
    df = predictor.predict(resolve_roads(args.roads), day_num, [(hour, minute)], args.weather, args.holiday)
    df = rank_routes(df)
    out = pd.DataFrame({
        "Ruas jalan": df["Road"],
        "Probabilitas": df["ProbaSummary"],
        "Risiko Padat": df["RiskScore"].round(0).astype(int),
        "Kendaraan/15m": df["Total"],
        "Buffer": df["Buffer"],
    })
    print(f"\n{args.day} {hour:02d}:{minute:02d} · cuaca {args.weather}{' · libur' if args.holiday else ''}\n")
    print(out.to_string(index=False))
    print(f"\nRute risiko terendah: {df.iloc[0]['Road']}")


if __name__ == "__main__":
    main()
