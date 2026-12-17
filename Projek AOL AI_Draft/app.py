"""Aplikasi web (Streamlit) — Perkiraan Kepadatan Lalu Lintas & Pilihan Rute.
Jalankan:  streamlit run app.py
"""
from __future__ import annotations

import inspect
from datetime import datetime
try:
    from zoneinfo import ZoneInfo
except ImportError:
    from backports.zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

import charts
import compat
import geometry
import ui
from config import (
    DAY_LABELS, DAY_OPTIONS, EVAL_IMG_PATH, ROAD_PROFILES,
    STATUS_INFO, TIMEZONE, WEATHER_OPTIONS,
)
from core import all_day_slots, best_departure, load_metrics, load_or_train, rank_routes

st.set_page_config(page_title="Perkiraan Kepadatan Lalu Lintas & Pilihan Rute", page_icon="🚦", layout="wide")
ui.inject_css()


# --------------------------------------------------------------------------- #
# Helper kompatibilitas lintas versi Streamlit (termasuk Python 3.7)
# --------------------------------------------------------------------------- #
def _hex_to_rgb(hex_color: str) -> list[int]:
    h = hex_color.lstrip("#")
    return [int(h[i : i + 2], 16) for i in (0, 2, 4)]


def render_route_map(df_now: pd.DataFrame, geometry_data: dict, main_road: str) -> None:
    """Gambar jalur tiap ruas berwarna sesuai status (seperti traffic layer Google Maps)."""
    rows, labels, all_paths = [], [], []
    for _, r in df_now.iterrows():
        short = ROAD_PROFILES[r["Road"]].short
        geo = geometry_data[short]
        is_main = r["Road"] == main_road
        info = STATUS_INFO[r["Status"]]
        for path in geo["paths"]:
            all_paths.append(path)
            rows.append({
                "road": short + (" (jalan utama)" if is_main else ""),
                "status": info.label,
                "proba": r["ProbaSummary"],
                "path": path,
                "color": _hex_to_rgb(info.color),
                "halo": [30, 41, 59] if is_main else [255, 255, 255],
                "is_main": is_main,
            })
        labels.append({"road": short, "pos": geometry.label_position(geo["paths"])})

    path_df = pd.DataFrame(rows)
    label_df = pd.DataFrame(labels)
    lat, lon, zoom = geometry.view_for(all_paths)

    try:
        import pydeck as pdk

        def path_layer(df: pd.DataFrame, color_col: str, px: int, pickable: bool = False):
            # Lebar garis diatur lewat width_min_pixels (stabil di semua versi deck.gl).
            # CATATAN: jangan pakai width_units="pixels" -> di Streamlit/pydeck tertentu garis jadi raksasa.
            return pdk.Layer(
                "PathLayer", data=df, get_path="path", get_color=color_col, get_width=1,
                width_min_pixels=px, cap_rounded=True, joint_rounded=True,
                pickable=pickable, auto_highlight=pickable,
            )

        others = path_df[~path_df["is_main"]]
        main = path_df[path_df["is_main"]]
        layers = []
        if len(others):
            layers.append(path_layer(others, "halo", 10))                  # tepi putih: jalur terbaca di atas peta
        if len(main):
            layers.append(path_layer(main, "halo", 15))                    # tepi gelap: penanda jalan utama
        if len(others):
            layers.append(path_layer(others, "color", 6, pickable=True))   # warna = status kepadatan
        if len(main):
            layers.append(path_layer(main, "color", 9, pickable=True))
        layers.append(pdk.Layer(
            "TextLayer", data=label_df, get_position="pos", get_text="road",
            get_size=14, get_color=[15, 23, 42], get_pixel_offset=[16, 0],
            get_text_anchor="'start'", get_alignment_baseline="'center'",
        ))

        deck = pdk.Deck(
            layers=layers,
            initial_view_state=pdk.ViewState(latitude=lat, longitude=lon, zoom=zoom, pitch=0),
            map_style="light",
            tooltip={"text": "{road}\n{status} · {proba}"},
        )
        compat.pydeck_chart(deck)
    except Exception:
        # Fallback terakhir (pydeck bermasalah): titik di tengah tiap ruas.
        dots = pd.DataFrame({
            "lat": [ROAD_PROFILES[r].lat for r in df_now["Road"]],
            "lon": [ROAD_PROFILES[r].lon for r in df_now["Road"]],
        })
        st.map(dots)


def render_dataframe(df: pd.DataFrame, with_progress: bool = False) -> None:
    df_params = inspect.signature(st.dataframe).parameters
    kwargs: dict = dict(compat.stretch_kwargs(st.dataframe))
    if "hide_index" in df_params:
        kwargs["hide_index"] = True

    if with_progress and "column_config" in df_params and hasattr(st, "column_config"):
        kwargs["column_config"] = {
            "Risiko Macet": st.column_config.ProgressColumn(
                "Risiko Macet (0–100)", min_value=0, max_value=100, format="%d"
            ),
        }
        st.dataframe(df, **kwargs)
    else:
        shown = df.copy()
        if "Risiko Macet" in shown.columns:
            shown["Risiko Macet"] = shown["Risiko Macet"].map(lambda v: f"{v:.0f} / 100")
        st.dataframe(shown, **kwargs)


# --------------------------------------------------------------------------- #
# Aset (di-cache) & estimasi
# --------------------------------------------------------------------------- #
@st.cache_resource(show_spinner="Menyiapkan data & model…")
def get_predictor():
    return load_or_train()


@st.cache_resource(show_spinner="Menyiapkan jalur jalan di peta (sekali saja)…")
def get_geometry():
    return geometry.resolve_geometry()


@st.cache_data(show_spinner=False)
def run_prediction(roads: tuple[str, ...], day_num: int, weather: str, holiday: bool) -> pd.DataFrame:
    predictor, _ = get_predictor()
    return predictor.predict(roads, day_num, all_day_slots(), weather, holiday)


predictor, model_source = get_predictor()
geometry_data = get_geometry()
metrics = load_metrics()

# --------------------------------------------------------------------------- #
# Sidebar (input perjalanan)
# --------------------------------------------------------------------------- #
now = datetime.now(ZoneInfo(TIMEZONE))
default_time = now.replace(minute=(now.minute // 15) * 15, second=0, microsecond=0).time()
default_day = DAY_LABELS[now.weekday()]
all_roads = list(ROAD_PROFILES)

with st.sidebar:
    st.header("⚙️ Atur Perjalanan")
    day_label = st.selectbox("Hari Berangkat", DAY_LABELS, index=DAY_LABELS.index(default_day))
    depart = st.time_input("Jam Berangkat (WIB)", value=default_time, step=15 * 60)
    holiday = st.checkbox(
        "Hari libur / tanggal merah",
        help="Kalau dicentang, pola lalu lintas disamakan dengan hari Minggu.",
    )
    weather = st.radio(
        "Cuaca",
        list(WEATHER_OPTIONS),
        horizontal=True,
        format_func=lambda w: f"{WEATHER_OPTIONS[w]['icon']} {w}",
    )

    st.divider()
    main_road = st.selectbox(
        "Jalan Utama",
        all_roads,
        format_func=lambda r: ROAD_PROFILES[r].short + " — " + r.split("(")[-1].rstrip(")"),
    )
    alt_pool = [r for r in all_roads if r != main_road]
    alt_default = [r for r in (all_roads[1], all_roads[4]) if r != main_road][:2]
    alt_roads = st.multiselect(
        "Jalan Alternatif (maks. 3)",
        alt_pool,
        default=alt_default,
        max_selections=3,
        format_func=lambda r: ROAD_PROFILES[r].short,
    )
    window_h = st.slider(
        "Batas geser jam berangkat (± jam)",
        0.5,
        4.0,
        2.0,
        0.5,
        help="Contoh: pilih ±2 jam dari jam 08:00, sistem akan cari jam paling lancar antara 06:00–10:00.",
    )

    st.divider()
    st.caption(
        "Perkiraan ini dihitung dari pola data historis & simulasi cuaca/jalan. "
        "Cek detailnya di tab **Cara Kerja & Batasan**."
    )

# --------------------------------------------------------------------------- #
# Hitung
# --------------------------------------------------------------------------- #
minute = (depart.minute // 15) * 15
hour = depart.hour
day_eng, day_num = DAY_OPTIONS[day_label]
routes = tuple([main_road] + list(alt_roads))

df_day = run_prediction(routes, day_num, weather, holiday)
df_now = rank_routes(df_day[(df_day["Hour"] == hour) & (df_day["Minute"] == minute)])
best = df_now.iloc[0]
main = df_now[df_now["Road"] == main_road].iloc[0]
time_label = f"{hour:02d}:{minute:02d}"
day_text = f"{day_label}{' (Libur)' if holiday else ''}"

# --------------------------------------------------------------------------- #
# Header + Ringkasan Utama
# --------------------------------------------------------------------------- #
ui.hero(
    "🚦 Perkiraan Kepadatan Lalu Lintas & Pilihan Rute",
    "Cek peluang kondisi jalan (Lancar, Normal, atau Padat) sebelum berangkat berdasarkan pola data 62 hari.",
    [
        "SDG #11 · Kota Berkelanjutan",
        "Random Forest · 3 Kelas",
        f"{WEATHER_OPTIONS[weather]['icon']} {day_text} · {time_label} WIB · {weather}",
    ],
)

if not alt_roads:
    st.warning("Pilih minimal 1 jalan alternatif di menu kiri untuk membandingkan rute.")

c1, c2, c3, c4 = st.columns(4)
c1.markdown(
    ui.kpi_card(
        "Kondisi Jalan Utama",
        ui.badge(main["Status"]),
        main["ProbaSummary"],
    ),
    unsafe_allow_html=True,
)
c2.markdown(
    ui.kpi_card(
        "Tingkat Risiko Macet",
        f"{main['RiskScore']:.0f}<small> / 100</small>",
        f"lebih ramai dari {main['Load']:.0f}% jam biasanya",
        bar=(main["RiskScore"], main["Status"]),
    ),
    unsafe_allow_html=True,
)
c3.markdown(
    ui.kpi_card(
        "Cadangan Waktu",
        main["Buffer"],
        f"±{int(main['Total'])} kendaraan / 15 menit",
    ),
    unsafe_allow_html=True,
)
c4.markdown(
    ui.kpi_card(
        "Rute Paling Lancar",
        best["Short"],
        f"Risiko {best['RiskScore']:.0f}/100 · {best['ProbaSummary']}",
    ),
    unsafe_allow_html=True,
)

if best["Road"] != main_road:
    risk_diff = main["RiskScore"] - best["RiskScore"]
    if risk_diff >= 2.0:
        why = f"risiko macetnya lebih rendah ({best['RiskScore']:.0f}/100 vs {main['RiskScore']:.0f}/100)"
    else:
        why = f"jumlah kendaraannya lebih sedikit (±{int(main['Total'] - best['Total'])} kendaraan/15 menit lebih lengang)"
    ui.reco_banner(
        "ok",
        f"💡 <b>Saran Rute:</b> Sebaiknya lewat <b>{best['Road']}</b> "
        f"(<b>{best['ProbaSummary']}</b>) karena {why}. Siapkan cadangan waktu {best['Buffer']}.",
    )
else:
    ui.reco_banner(
        "info",
        f"✅ <b>Jalan Utama Sudah Paling Lancar:</b> <b>{main_road}</b> punya risiko macet paling rendah "
        f"(<b>{main['ProbaSummary']}</b>) dibanding pilihan lain pada jam {time_label} WIB.",
    )

st.markdown('<div class="spacer-sm"></div>', unsafe_allow_html=True)

# --------------------------------------------------------------------------- #
# Tab
# --------------------------------------------------------------------------- #
tab_route, tab_time, tab_vehicle, tab_about = st.tabs(
    [
        "🧭 Pilihan Rute",
        "🕒 Jam Berangkat Terbaik",
        "🚗 Detail Kendaraan & Grafik",
        "ℹ️ Cara Kerja & Batasan",
    ]
)

with tab_route:
    left, right = st.columns([5, 4], gap="large")
    with left:
        st.markdown(
            '<div class="section-title">Urutan Jalan dari Paling Lancar</div>',
            unsafe_allow_html=True,
        )
        for rank, (_, row) in enumerate(df_now.iterrows(), start=1):
            st.markdown(
                ui.route_card(
                    rank,
                    row,
                    is_best=rank == 1,
                    is_main=row["Road"] == main_road,
                ),
                unsafe_allow_html=True,
            )
    with right:
        approx = any(g["source"] != "osm" for g in geometry_data.values())
        st.markdown(
            '<div class="section-title">Peta Jalur Jalan '
            f'<span class="note">({"jalur perkiraan" if approx else "mengikuti jalan sebenarnya"})</span></div>',
            unsafe_allow_html=True,
        )
        render_route_map(df_now, geometry_data, main_road)
        st.caption("Warna jalur: 🟢 Lancar · 🟡 Normal · 🔴 Padat · garis tepi gelap = jalan utama")
        if approx:
            st.caption(
                "ℹ️ Sebagian jalur masih garis perkiraan. Jalankan `python fetch_geometry.py` sekali "
                "(butuh internet) agar jalur mengikuti jalan asli dari OpenStreetMap."
            )
        else:
            st.caption("Data jalur © OpenStreetMap contributors.")

    st.markdown('<div class="spacer-md"></div>', unsafe_allow_html=True)
    st.markdown('<div class="section-title">📋 Ringkasan Perbandingan Jalan</div>', unsafe_allow_html=True)
    shown = pd.DataFrame({
        "Nama Jalan": df_now["Road"],
        "Peluang Kondisi (Lancar / Normal / Padat)": df_now["ProbaSummary"],
        "Risiko Macet": df_now["RiskScore"].round(0),
        "Perkiraan Kendaraan/15m": df_now["Total"],
        "Cadangan Waktu": df_now["Buffer"],
    })
    render_dataframe(shown, with_progress=True)
    st.download_button(
        "⬇️ Simpan Tabel (CSV)",
        shown.to_csv(index=False).encode("utf-8"),
        file_name=f"estimasi_{day_label.lower()}_{hour:02d}{minute:02d}.csv",
        mime="text/csv",
    )

with tab_time:
    dep = best_departure(df_day, (hour, minute), window_h)
    order = list(df_now["Short"])
    st.markdown(
        f'<div class="section-title">Kapan waktu berangkat paling lancar? '
        f'<span class="note">(dicari dalam ±{window_h:g} jam dari {time_label} WIB)</span></div>',
        unsafe_allow_html=True,
    )
    cols = st.columns(min(len(dep), 4))
    for col, (_, r) in zip(cols, dep.iterrows()):
        if r["ShiftMin"] == 0:
            sub = f"Sudah jam paling lancar · risiko {r['NowScore']:.0f}/100"
            val = r["NowTime"]
        else:
            direction = "lebih awal" if r["ShiftMin"] < 0 else "lebih lambat"
            sub = (
                f"{abs(r['ShiftMin'])} mnt {direction} · risiko turun "
                f"{r['NowScore']:.0f} → {r['BestScore']:.0f}/100"
            )
            val = r["BestTime"]
        col.markdown(
            ui.kpi_card(r["Short"], val, sub, bar=(r["BestScore"], r["BestStatus"])),
            unsafe_allow_html=True,
        )

    st.markdown('<div class="spacer-md"></div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="section-title">Peta Kepadatan Sepanjang Hari '
        '<span class="note">(garis merah = jam pilihanmu)</span></div>',
        unsafe_allow_html=True,
    )
    compat.altair_chart(charts.heatmap(df_day, hour, order))

    st.markdown('<div class="spacer-sm"></div>', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Grafik Risiko Macet Tiap 15 Menit</div>', unsafe_allow_html=True)
    compat.altair_chart(charts.timeline(df_day, hour + minute / 60))

with tab_vehicle:
    a, b = st.columns(2, gap="large")
    with a:
        st.markdown('<div class="section-title">Jumlah Kendaraan per 15 Menit</div>', unsafe_allow_html=True)
        compat.altair_chart(charts.composition(df_now))
    with b:
        st.markdown('<div class="section-title">Peluang Kondisi Jalan (Lancar / Normal / Padat)</div>', unsafe_allow_html=True)
        compat.altair_chart(charts.probabilities(df_now))
    st.caption(
        "Kalau batang terbagi cukup rata, artinya kondisi jalan sedang di perbatasan "
        "(misalnya antara Normal dan Padat)."
    )

    st.markdown('<div class="spacer-sm"></div>', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Rincian Jumlah Kendaraan per Jenis</div>', unsafe_allow_html=True)
    veh_tbl = df_now[["Road", "Car", "Bike", "Bus", "Truck", "Total"]].rename(columns={
        "Road": "Nama Jalan",
        "Car": "Mobil",
        "Bike": "Motor",
        "Bus": "Bus",
        "Truck": "Truk",
        "Total": "Total / 15m",
    })
    render_dataframe(veh_tbl)

with tab_about:
    st.markdown("### Cara Kerja Aplikasi")
    st.markdown(
        "1. **Pola data historis** – menghitung rata-rata jumlah mobil, motor, bus, dan truk tiap hari, jam, "
        "dan kelipatan 15 menit dari data latih 62 hari.\n"
        "2. **Simulasi jalan & cuaca** – rata-rata kendaraan dikalikan faktor jalan (arteri utama vs jalan alternatif) "
        "dan cuaca.\n"
        "3. **Hitung peluang 3 kondisi** – kategori `high` dan `heavy` digabung menjadi **Padat** supaya lebih jelas "
        "(**Lancar**, **Normal**, **Padat**). Model Random Forest menghitung peluang ketiganya lalu merangkumnya menjadi "
        "**Risiko Macet (0–100)**.\n"
        "4. **Urutkan rute terbaik** – jalan diurutkan dari risiko macet terendah, lalu jumlah kendaraan paling sedikit."
    )
    st.markdown("### Hasil Uji Model (Diuji per Hari Utuh)")
    if metrics:
        m_a, m_b, m_c = (
            metrics["classifier_on_counts"],
            metrics["end_to_end_forecast"],
            metrics["baseline_majority_by_day_hour"],
        )
        k1, k2, k3 = st.columns(3)
        k1.metric(
            "Akurasi perkiraan (3 kelas)",
            f"{m_b['accuracy']*100:.1f}%",
            help="Diuji pada hari utuh yang belum pernah dilihat model saat latihan (5-fold GroupKFold).",
        )
        k2.metric("Pembanding tebakan terbanyak", f"{m_c['accuracy']*100:.1f}%")
        k3.metric(
            "Meleset maksimal 1 tingkat", f"{m_b['within_one_level']*100:.1f}%",
            help="Dengan hanya 3 kelas, angka ini hampir selalu tinggi (hanya salah tebak Lancar↔Padat yang dihitung "
                 "meleset 2 tingkat), jadi jangan dipakai sebagai ukuran utama.",
        )
        beats = m_b["accuracy"] > m_c["accuracy"]
        verdict = (
            "Angka ini sedikit **di atas** tebakan sederhana."
            if beats else
            f"Sebagai pembanding, tebakan sederhana \"kondisi terbanyak pada hari & jam yang sama\" mencapai "
            f"**{m_c['accuracy']*100:.1f}%** — jadi model ini **belum mengalahkan** baseline tersebut. Nilai tambahnya ada di "
            "peluang tiap kondisi, penyesuaian cuaca/jalan, dan perbandingan antar rute."
        )
        st.info(
            f"Dengan 3 kondisi (*Lancar*, *Normal*, *Padat*), akurasi perkiraan pada hari yang belum pernah dilihat model "
            f"adalah **{m_b['accuracy']*100:.1f}%** (macro F1 **{m_b['macro_f1']:.2f}**; F1 kondisi Padat "
            f"**{metrics['per_class_f1_end_to_end']['padat']:.2f}**, kondisi Lancar hanya "
            f"**{metrics['per_class_f1_end_to_end']['low']:.2f}**). {verdict} "
            f"Angka **{m_a['accuracy']*100:.1f}%** hanya muncul kalau jumlah kendaraan saat itu sudah diketahui lebih dulu."
        )
        st.caption(
            f"Dataset: {metrics['n_rows']:,} baris ({metrics['n_days']} hari) · {metrics['cv']} · "
            f"dilatih {metrics['trained_at']} · scikit-learn {metrics['sklearn_version']}"
        )
        if EVAL_IMG_PATH.exists():
            compat.image(str(EVAL_IMG_PATH))
    else:
        st.info("Data evaluasi belum tersedia. Jalankan `python train_model.py` untuk membuatnya.")
    if model_source == "dilatih ulang":
        st.caption("ℹ️ Model dilatih ulang otomatis agar cocok dengan versi library di komputermu.")

    st.markdown("### Catatan & Batasan Data")
    st.warning(
        "1. **Cakupan data:** Dataset berisi 5.952 baris (62 hari × 96 slot 15 menit) yang bersifat umum "
        "(bukan sensor langsung ruas jalan Jakarta), dengan pola antar-hari yang cukup mirip dan label yang "
        "diturunkan dari jumlah kendaraan.\n"
        "2. **Faktor jalan & cuaca adalah simulasi:** Angka pengali di bawah ini dipakai untuk membedakan karakter "
        "jalan besar vs jalur alternatif, bukan hasil pengukuran langsung di lapangan."
    )
    road_tbl = pd.DataFrame([{
        "Nama Jalan": r.name, "Mobil": r.car, "Motor": r.bike, "Bus": r.bus, "Truk": r.truck,
    } for r in ROAD_PROFILES.values()])
    render_dataframe(road_tbl)
    render_dataframe(
        pd.DataFrame([
            {"Cuaca": f"{v['icon']} {k}", "Pengali kendaraan": v["multiplier"]}
            for k, v in WEATHER_OPTIONS.items()
        ])
    )

st.caption("Proyek AOL · Perkiraan Kepadatan Lalu Lintas dengan Machine Learning · SDG #11")
