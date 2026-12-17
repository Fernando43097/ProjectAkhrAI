"""Geometri jalan untuk peta: jalur nyata dari OpenStreetMap, dengan cache & fallback.

Alur:
  1. baca cache  artifacts/road_geometry.json            (jalur asli dari OSM)
  2. kalau ada ruas yang belum ada & online -> ambil dari Overpass API, simpan ke cache
  3. ruas yang tetap tidak ada -> garis perkiraan (ROAD_GEO[...].fallback)

Hanya memakai library bawaan Python (urllib/json), tidak menambah dependensi.
Set env TRAFFIC_OFFLINE=1 untuk melarang akses jaringan (mis. saat test).
"""
from __future__ import annotations

import json
import math
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

from config import GEOMETRY_PATH, ROAD_GEO

OVERPASS_URLS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
)
HIGHWAY_TYPES = "^(trunk|primary|secondary|tertiary|unclassified|residential)(_link)?$"
USER_AGENT = "ProjekAOL-TrafficApp/1.0 (student project; route visualisation)"

Path_ = list  # satu jalur = [[lon, lat], ...]  (urutan lon,lat sesuai deck.gl)


# --------------------------------------------------------------------------- #
# Overpass
# --------------------------------------------------------------------------- #
def build_query(roads: dict = ROAD_GEO) -> str:
    stmts = []
    for geo in roads.values():
        s, w, n, e = geo.bbox
        stmts.append(
            f'  way["highway"~"{HIGHWAY_TYPES}"]["name"~"{geo.name_regex}",i]({s},{w},{n},{e});'
        )
    return "[out:json][timeout:40];\n(\n" + "\n".join(stmts) + "\n);\nout geom;"


def parse_overpass(payload: dict, roads: dict = ROAD_GEO) -> dict[str, list[Path_]]:
    """Kelompokkan way hasil Overpass ke tiap ruas (cocok nama + pusat way di dalam bbox)."""
    out: dict[str, list[Path_]] = {}
    for el in payload.get("elements", []):
        if el.get("type") != "way" or not el.get("geometry"):
            continue
        name = (el.get("tags") or {}).get("name", "")
        pts = [[round(g["lon"], 5), round(g["lat"], 5)] for g in el["geometry"]]
        if len(pts) < 2:
            continue
        clat = sum(p[1] for p in pts) / len(pts)
        clon = sum(p[0] for p in pts) / len(pts)
        for short, geo in roads.items():
            s, w, n, e = geo.bbox
            if re.search(geo.name_regex, name, re.I) and s <= clat <= n and w <= clon <= e:
                out.setdefault(short, []).append(pts)
    return out


def fetch_overpass(timeout: float = 30.0, roads: dict = ROAD_GEO) -> dict[str, list[Path_]]:
    """Ambil jalur semua ruas dalam SATU request. Raise OSError bila semua server gagal."""
    body = urllib.parse.urlencode({"data": build_query(roads)}).encode()
    last_err: Exception | None = None
    for url in OVERPASS_URLS:
        try:
            req = urllib.request.Request(url, data=body, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            return parse_overpass(payload, roads)
        except Exception as exc:  # jaringan mati, 429, 504, JSON rusak, dst.
            last_err = exc
    raise OSError(f"Overpass tidak dapat dijangkau: {last_err}")


# --------------------------------------------------------------------------- #
# Cache & fallback
# --------------------------------------------------------------------------- #
def load_cache(path: Path = GEOMETRY_PATH) -> dict[str, list[Path_]]:
    try:
        data = json.loads(Path(path).read_text())
        return {k: v for k, v in data.get("roads", {}).items() if v}
    except (OSError, ValueError, AttributeError):
        return {}


def save_cache(roads: dict[str, list[Path_]], path: Path = GEOMETRY_PATH) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "source": "OpenStreetMap contributors (ODbL) via Overpass API",
        "fetched_at": datetime.now().isoformat(timespec="seconds"),
        "roads": roads,
    }))


def fallback_path(short: str) -> Path_:
    return [[lon, lat] for lat, lon in ROAD_GEO[short].fallback]


def resolve_geometry(allow_network: bool = True, timeout: float = 30.0,
                     cache_path: Path = GEOMETRY_PATH) -> dict[str, dict]:
    """Return {short: {"paths": [...], "source": "osm" | "perkiraan"}} untuk semua ruas."""
    cached = load_cache(cache_path)
    missing = [s for s in ROAD_GEO if s not in cached]
    if missing and allow_network and os.environ.get("TRAFFIC_OFFLINE") != "1":
        try:
            fresh = fetch_overpass(timeout)
            if fresh:
                cached.update(fresh)
                save_cache(cached, cache_path)
        except OSError:
            pass  # offline -> tetap jalan dengan fallback
    return {
        short: ({"paths": cached[short], "source": "osm"} if short in cached
                else {"paths": [fallback_path(short)], "source": "perkiraan"})
        for short in ROAD_GEO
    }


# --------------------------------------------------------------------------- #
# Util peta
# --------------------------------------------------------------------------- #
def path_length_km(path: Path_) -> float:
    total = 0.0
    for (lo1, la1), (lo2, la2) in zip(path, path[1:]):
        p1, p2 = math.radians(la1), math.radians(la2)
        a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lo2 - lo1) / 2) ** 2
        total += 6371 * 2 * math.asin(math.sqrt(a))
    return total


def label_position(paths: list[Path_]) -> list[float]:
    """Titik tengah jalur terpanjang -> tempat menaruh label nama jalan."""
    longest = max(paths, key=path_length_km)
    return list(longest[len(longest) // 2])


def view_for(paths: list[Path_]) -> tuple[float, float, float]:
    """(lat, lon, zoom) yang memuat semua jalur."""
    pts = [p for path in paths for p in path]
    lons, lats = [p[0] for p in pts], [p[1] for p in pts]
    clat, clon = (min(lats) + max(lats)) / 2, (min(lons) + max(lons)) / 2
    span = max(max(lats) - min(lats), (max(lons) - min(lons)) * math.cos(math.radians(clat)), 0.005)
    return clat, clon, max(9.0, min(15.0, math.log2(130 / span)))
