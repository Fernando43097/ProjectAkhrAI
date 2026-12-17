# Riwayat perubahan

## v1 → v2 (refactor & evaluasi jujur)
Struktur modular (`config/core/ui/charts`), profil historis per 15 menit, evaluasi per-hari (GroupKFold), latih ulang otomatis
bila model tidak kompatibel, UI 4 tab, test. Temuan utama: akurasi 99% hanya berlaku bila jumlah kendaraan asli diketahui;
forecast sebenarnya ±70%, setara tebakan sederhana.

## v2 → v4 (perubahan tim)
- Kelas disederhanakan 4 → 3 (`high` + `heavy` = **Padat**); `RiskScore`, `ProbaSummary`; teks UI berbahasa awam.
- Kompatibel dengan Streamlit lama & Python lama (fallback peta/dataframe, `backports.zoneinfo`).

## v4 → v5
| Bagian | Perubahan |
|---|---|
| `compat.py` (baru), `app.py` | **Perbaikan error `image()`**: `st.image(use_container_width=...)` tidak ada di Streamlit < 1.40 (`TypeError: image() got an unexpected keyword argument 'use_container_width'`). Sekarang memakai `compat.stretch_kwargs` yang mendeteksi parameter yang tersedia (`use_column_width` / `use_container_width` / `width="stretch"`). Berlaku juga untuk `altair_chart`, `dataframe`, `pydeck_chart`. Diuji di Streamlit 1.35 dan 1.68. |
| `geometry.py`, `fetch_geometry.py` (baru), `config.py` (`ROAD_GEO`) | Jalur jalan nyata dari OpenStreetMap (Overpass API) per ruas, disimpan di `artifacts/road_geometry.json`; fallback garis perkiraan bila belum ada/offline. |
| `app.py` → `render_route_map` | Peta titik diganti **jalur berwarna** sesuai status (hijau/kuning/merah), tepi putih, jalan utama lebih tebal bertepi gelap, label nama jalan, tooltip status & peluang, zoom otomatis. Lebar garis memakai `width_min_pixels` (bukan `width_units="pixels"` yang membuat garis raksasa). |
| `app.py` (tab Cara Kerja) | Teks akurasi kini menyebut pembanding: model (±72%) **belum mengalahkan** tebakan sederhana (±73%); metrik "meleset ≤1 tingkat" diberi catatan karena dengan 3 kelas hampir selalu tinggi. |
| `tests/` | + `test_geometry.py`, `test_compat.py`; test tidak mengakses internet (`TRAFFIC_OFFLINE=1`). |
| Dokumen | README & PERUBAHAN diperbarui (sebelumnya masih menyebut 4 kelas). |

## Temuan yang masih terbuka (belum diubah)
1. **Ranking berdasarkan risiko terbalik pada ±9% pasangan rute**: rute dengan kendaraan lebih sedikit kadang tampil lebih berisiko
   (mis. Jl. Panjang 64 kend. vs Sudirman 75 kend. → selisih risiko hingga ±49 poin). Penyebab: label dataset bergantung komposisi
   kendaraan, dan pengali jalan membuat kombinasi di luar data latih. Opsi perbaikan: urutkan per *status* lalu volume (seperti v2).
2. **Model ≈ baseline** (72.0% vs 73.0%). Perbaikan nyata butuh data baru (lihat saran data), bukan tuning model.
3. **Probabilitas Random Forest terlalu yakin** (sering 97–100%); pertimbangkan kalibrasi (`CalibratedClassifierCV`).
4. Pengali jalan & cuaca masih asumsi manual.
