import json

import geometry
from config import ROAD_GEO


def _way(name, pts, highway="primary"):
    return {"type": "way", "tags": {"name": name, "highway": highway},
            "geometry": [{"lat": la, "lon": lo} for la, lo in pts]}


PAYLOAD = {"elements": [
    _way("Jalan Jenderal Sudirman", [(-6.1951, 106.8230), (-6.2000, 106.8215), (-6.2100, 106.8180)]),
    _way("Jalan Jenderal Sudirman", [(-6.2100, 106.8182), (-6.2000, 106.8217)]),       # jalur sebaliknya
    _way("Jalan Jenderal Sudirman", [(-7.2500, 112.7500), (-7.2600, 112.7600)]),       # Surabaya -> di luar bbox
    _way("Jalan Letjen S. Parman", [(-6.1890, 106.7975), (-6.1668, 106.7897)]),
    _way("Jalan Gatot Subroto", [(-6.2200, 106.8140), (-6.2440, 106.8420)]),
    {"type": "node", "id": 1},                                                         # bukan way -> diabaikan
]}


def test_query_covers_every_road():
    q = geometry.build_query()
    assert q.startswith("[out:json]") and q.strip().endswith("out geom;")
    assert q.count('way["highway"') == len(ROAD_GEO)


def test_parse_groups_by_name_and_bbox():
    got = geometry.parse_overpass(PAYLOAD)
    assert len(got["Sudirman"]) == 2          # Surabaya tersaring oleh bbox
    assert len(got["S. Parman"]) == 1 and len(got["Gatot Subroto"]) == 1
    assert "Daan Mogot" not in got
    lon, lat = got["Sudirman"][0][0]
    assert abs(lon - 106.8230) < 1e-6 and abs(lat + 6.1951) < 1e-6   # urutan [lon, lat]


def test_cache_roundtrip_and_fallback_when_offline(tmp_path):
    cache = tmp_path / "geo.json"
    geometry.save_cache(geometry.parse_overpass(PAYLOAD), cache)
    assert json.loads(cache.read_text())["roads"]["Sudirman"]

    res = geometry.resolve_geometry(allow_network=False, cache_path=cache)
    assert res["Sudirman"]["source"] == "osm"
    assert res["Daan Mogot"]["source"] == "perkiraan"
    assert len(res["Daan Mogot"]["paths"][0]) >= 2        # tetap berupa garis, bukan titik


def test_resolve_never_crashes_without_cache(tmp_path):
    res = geometry.resolve_geometry(allow_network=True, cache_path=tmp_path / "missing.json")  # env OFFLINE=1
    assert set(res) == set(ROAD_GEO) and all(v["source"] == "perkiraan" for v in res.values())


def test_corrupt_cache_is_ignored(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    assert geometry.load_cache(bad) == {}


def test_map_helpers():
    paths = [[[106.80, -6.20], [106.82, -6.19]]]
    lat, lon, zoom = geometry.view_for(paths)
    assert -6.21 < lat < -6.18 and 106.79 < lon < 106.83 and 9 <= zoom <= 15
    assert geometry.label_position(paths) in paths[0]
    assert geometry.path_length_km(paths[0]) > 1
