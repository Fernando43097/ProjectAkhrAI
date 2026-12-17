# Perkiraan Kepadatan Lalu Lintas & Pilihan Rute (Proyek AOL – AI)

Aplikasi Streamlit yang memperkirakan peluang kondisi jalan (**Lancar / Normal / Padat**) per ruas jalan pada hari & jam
tertentu, membandingkan jalan utama dengan alternatif (peta jalur berwarna ala traffic layer Google Maps), dan
mencari jam berangkat yang paling lancar.

## Menjalankan
```bash
pip install -r requirements.txt
python fetch_geometry.py     # sekali saja, butuh internet: ambil jalur jalan asli dari OpenStreetMap (opsional)
python train_model.py        # opsional: latih ulang + buat metrik & grafik evaluasi
streamlit run app.py         # buka aplikasi web
python predict_routes.py --day Senin --time 08:00 --weather Hujan   # versi CLI
pytest -q                    # jalankan test
```
- Jika `artifacts/` kosong / model dibuat dengan versi scikit-learn lain, app melatih ulang otomatis.
- Jika `artifacts/road_geometry.json` belum ada, app mencoba mengambilnya sendiri saat pertama dibuka (kalau online);
  kalau gagal, peta memakai garis perkiraan. `TRAFFIC_OFFLINE=1` melarang akses jaringan.
- Berjalan di Streamlit lama (≥1.18) maupun baru; perbedaan API ditangani di `compat.py`.

## Struktur
| File | Fungsi |
|---|---|
| `config.py` | Semua konstanta: path, 3 kelas, ruas jalan, cuaca, geometri (`ROAD_GEO`), fitur model |
| `core.py` | Logika inti: fitur, profil historis, model, prediksi (dipakai app, CLI, test) |
| `train_model.py` | Latih model + evaluasi (cross-validation per hari) |
| `app.py` | Antarmuka web |
| `ui.py`, `charts.py` | Komponen tampilan & grafik |
| `compat.py` | Helper kompatibilitas lintas versi Streamlit |
| `geometry.py`, `fetch_geometry.py` | Jalur jalan untuk peta: ambil dari OpenStreetMap, cache, fallback |
| `predict_routes.py` | Versi command-line |
| `tests/` | 19 test (inti, geometri, kompatibilitas, smoke test app) |
| `data/` | Dataset (`TrafficTwoMonth.csv` dipakai; `Traffic.csv` adalah subset-nya) |
| `artifacts/` | Model, profil historis, metrik, grafik evaluasi, cache geometri |

Lihat **PERUBAHAN.md** untuk riwayat perubahan dan temuan yang masih terbuka.
Data peta © OpenStreetMap contributors (ODbL).
