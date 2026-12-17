"""Ambil jalur jalan asli dari OpenStreetMap lalu simpan ke artifacts/road_geometry.json.

    python fetch_geometry.py

Cukup dijalankan sekali (butuh internet). Setelah itu app menggambar jalur mengikuti jalan
sebenarnya, tanpa perlu internet untuk datanya lagi. (App juga mencoba mengambilnya otomatis
saat pertama dibuka kalau online.)
Data (c) OpenStreetMap contributors, lisensi ODbL.
"""
from __future__ import annotations

import sys

from config import GEOMETRY_PATH, ROAD_GEO
from geometry import fetch_overpass, load_cache, path_length_km, save_cache


def main() -> int:
    print("Mengambil jalur jalan dari OpenStreetMap (Overpass API)…")
    try:
        fresh = fetch_overpass(timeout=60)
    except OSError as exc:
        print(f"GAGAL: {exc}\nCek koneksi internet lalu coba lagi.")
        return 1
    cached = load_cache()
    cached.update(fresh)
    save_cache(cached)
    for short in ROAD_GEO:
        paths = cached.get(short, [])
        if paths:
            print(f"  ✓ {short:14s} {len(paths):3d} segmen · ±{sum(map(path_length_km, paths)):.1f} km (jumlah semua segmen)")
        else:
            print(f"  ✗ {short:14s} tidak ditemukan di OSM -> pakai garis perkiraan. "
                  f"Sesuaikan name_regex/bbox di config.py (ROAD_GEO).")
    print(f"\nTersimpan: {GEOMETRY_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
