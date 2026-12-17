"""Komponen tampilan (CSS + potongan HTML).

Menggunakan 1 tema cerah lembut (Soft Mist Slate) yang nyaman di mata
dan tidak menyilaukan, dipadukan dengan header biru-slate dan aksen merah coral.
"""
from __future__ import annotations

from html import escape

import streamlit as st

from config import STATUS_INFO

SOFT_MIST_CSS = """
<style>
.block-container {
    padding-top: 1.75rem;
    padding-bottom: 3rem;
    max-width: 1180px;
}
#MainMenu, footer {visibility: hidden;}

/* Latar utama cerah lembut (tidak putih menyilaukan) */
[data-testid="stAppViewContainer"] {
    background: linear-gradient(180deg, #dce3ec 0%, #e4e9f0 100%);
    color: #1e293b;
}
[data-testid="stHeader"] {
    background: rgba(220, 227, 236, 0.88);
    backdrop-filter: blur(8px);
}
section[data-testid="stSidebar"] {
    background-color: #cfd8e4;
    border-right: 1px solid #b4c1d2;
}
section[data-testid="stSidebar"] * {
    color: #1e293b !important;
}
/* Input di sidebar/halaman dibuat lembut agar tidak putih terang */
section[data-testid="stSidebar"] [data-baseweb="select"] > div,
section[data-testid="stSidebar"] [data-baseweb="input"] > div,
[data-baseweb="select"] > div,
[data-baseweb="input"] > div {
    background-color: #edf1f6 !important;
    border-color: #b4c1d2 !important;
}

[data-testid="stAppViewContainer"] p,
[data-testid="stAppViewContainer"] label,
[data-testid="stAppViewContainer"] h1,
[data-testid="stAppViewContainer"] h2,
[data-testid="stAppViewContainer"] h3 {
    color: #1e293b;
}

button[data-baseweb="tab"] {
    font-weight: 600 !important;
    font-size: 0.92rem !important;
    padding: 0.55rem 0.9rem !important;
}

/* Hero Banner */
.hero {
    padding: 22px 26px;
    border-radius: 16px;
    margin-bottom: 18px;
    background: linear-gradient(135deg, #1e293b 0%, #27496d 65%, #2b6cb0 100%);
    border: 1px solid #1e3a5f;
    border-left: 6px solid #ff4b4b;
    box-shadow: 0 8px 18px rgba(30, 41, 59, 0.14);
}
.hero h1 {
    margin: 0 0 6px 0;
    font-size: 1.6rem;
    font-weight: 700;
    color: #f8fafc !important;
    letter-spacing: -0.02em;
    line-height: 1.25;
}
.hero p {
    margin: 0;
    color: #dbeafe !important;
    font-size: 0.94rem;
    line-height: 1.45;
}
.hero-chips {
    margin-top: 12px;
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
}
.chip {
    display: inline-flex;
    align-items: center;
    padding: 4px 12px;
    border-radius: 999px;
    font-size: 0.76rem;
    font-weight: 600;
    color: #f1f5f9 !important;
    background: rgba(15, 23, 42, 0.42);
    border: 1px solid rgba(255, 255, 255, 0.22);
}
.chip.accent {
    color: #ffffff !important;
    background: #e11d48;
    border-color: #fb7185;
}

/* Kartu Ringkasan (KPI) — abu-biru sangat lembut, bukan putih polos */
.card {
    min-height: 126px;
    background: #edf1f6;
    border: 1px solid #bec9d8;
    border-top: 3px solid #2b6cb0;
    border-radius: 14px;
    padding: 15px 17px;
    height: 100%;
    box-shadow: 0 3px 10px rgba(30, 41, 59, 0.06);
    display: flex;
    flex-direction: column;
    justify-content: space-between;
}
.card .k {
    font-size: 0.73rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #475569 !important;
}
.card .v {
    font-size: 1.42rem;
    font-weight: 700;
    color: #0f172a !important;
    margin: 6px 0 4px 0;
    line-height: 1.2;
}
.card .v small {
    font-size: 0.92rem;
    font-weight: 600;
    color: #475569 !important;
}
.card .s {
    font-size: 0.81rem;
    color: #334155 !important;
    line-height: 1.35;
}

/* Badge Status */
.badge {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 12px;
    border-radius: 999px;
    font-weight: 700;
    font-size: 0.82rem;
    letter-spacing: 0.02em;
    border: 1px solid;
}
.badge .dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    display: inline-block;
}

/* Progress Bar */
.bar {
    height: 7px;
    border-radius: 99px;
    background: #cbd5e1;
    overflow: hidden;
    margin-top: 10px;
}
.bar > span {
    display: block;
    height: 100%;
    border-radius: 99px;
}

/* Banner Rekomendasi */
.reco {
    border-radius: 12px;
    padding: 13px 17px;
    margin: 16px 0 14px 0;
    border: 1px solid;
    border-left-width: 5px;
    font-size: 0.93rem;
    line-height: 1.5;
}
.reco.ok {
    background: #d8f3e3;
    border-color: #86efac;
    border-left-color: #16a34a;
    color: #14532d !important;
}
.reco.info {
    background: #dbeafe;
    border-color: #93c5fd;
    border-left-color: #2563eb;
    color: #1e3a8a !important;
}

/* Kartu Perbandingan Jalan */
.route {
    background: #edf1f6;
    border: 1px solid #bec9d8;
    border-radius: 14px;
    padding: 15px 18px;
    margin-bottom: 12px;
    box-shadow: 0 3px 10px rgba(30, 41, 59, 0.05);
}
.route.best {
    border: 2px solid #16a34a;
    background: linear-gradient(to right, #dcfce7 0%, #edf1f6 42%);
}
.route .top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
}
.route .name-wrap {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 6px;
}
.route .rank-pill {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 26px;
    height: 24px;
    padding: 0 7px;
    border-radius: 6px;
    font-size: 0.78rem;
    font-weight: 700;
    background: #d5deea;
    color: #1e293b !important;
}
.route.best .rank-pill {
    background: #16a34a;
    color: #ffffff !important;
}
.route .name {
    font-weight: 700;
    font-size: 1.0rem;
    color: #0f172a !important;
}
.tag {
    font-size: 0.69rem;
    font-weight: 700;
    padding: 2px 8px;
    border-radius: 6px;
    background: #dbeafe;
    color: #1e40af !important;
    border: 1px solid #93c5fd;
}
.tag.best {
    background: #bbf7d0;
    color: #14532d !important;
    border: 1px solid #4ade80;
}

/* Bar Peluang 3 Kelas */
.prob-strip {
    display: flex;
    height: 9px;
    border-radius: 99px;
    overflow: hidden;
    margin-top: 10px;
    background: #cbd5e1;
}
.prob-pills {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 8px;
    font-size: 0.78rem;
    font-weight: 600;
}
.prob-pill-item {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 2px 9px;
    border-radius: 6px;
    background: #dfe6ef;
    color: #1e293b !important;
}

.route-stats {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px;
    margin-top: 11px;
    padding-top: 10px;
    border-top: 1px dashed #b8c4d4;
}
.route-stat {
    font-size: 0.8rem;
    color: #475569 !important;
}
.route-stat b {
    display: block;
    font-size: 0.88rem;
    color: #0f172a !important;
    font-weight: 600;
    margin-top: 1px;
}

.section-title {
    font-size: 1.04rem;
    font-weight: 700;
    color: #0f172a !important;
    margin: 6px 0 10px 0;
}
.note {
    font-size: 0.82rem;
    font-weight: 400;
    color: #475569 !important;
}
.spacer-sm {height: 10px;}
.spacer-md {height: 18px;}
</style>
"""


def inject_css() -> None:
    st.markdown(SOFT_MIST_CSS, unsafe_allow_html=True)


def hero(title: str, subtitle: str, chips: list[str]) -> None:
    chips_html = "".join(
        f'<span class="chip{" accent" if i == len(chips) - 1 else ""}">{escape(c)}</span>'
        for i, c in enumerate(chips)
    )
    st.markdown(
        f'<div class="hero"><h1>{escape(title)}</h1><p>{escape(subtitle)}</p>'
        f'<div class="hero-chips">{chips_html}</div></div>',
        unsafe_allow_html=True,
    )


def badge(status: str) -> str:
    s = STATUS_INFO[status]
    return (
        f'<span class="badge" style="background:{s.badge_bg};color:{s.badge_text};border-color:{s.badge_border};">'
        f'<span class="dot" style="background:{s.color};"></span>{escape(s.short)}</span>'
    )


def _score_bar(score: float, status: str) -> str:
    color = STATUS_INFO[status].color
    return f'<div class="bar"><span style="width:{max(3, min(100, score)):.0f}%;background:{color}"></span></div>'


def kpi_card(title: str, value_html: str, sub: str = "", bar: tuple[float, str] | None = None) -> str:
    bar_html = _score_bar(*bar) if bar else ""
    return (
        f'<div class="card">'
        f'<div><div class="k">{escape(title)}</div><div class="v">{value_html}</div></div>'
        f'<div><div class="s">{escape(sub)}</div>{bar_html}</div>'
        f'</div>'
    )


def reco_banner(kind: str, html: str) -> None:
    st.markdown(f'<div class="reco {kind}">{html}</div>', unsafe_allow_html=True)


def proba_strip(row) -> str:
    p_low = max(0.0, float(row["P_low"]))
    p_norm = max(0.0, float(row["P_normal"]))
    p_padat = max(0.0, float(row["P_padat"]))
    return (
        f'<div class="prob-strip" title="{escape(row["ProbaSummary"])}">'
        f'<span style="width:{p_low:.1f}%;background:#16a34a;"></span>'
        f'<span style="width:{p_norm:.1f}%;background:#d97706;"></span>'
        f'<span style="width:{p_padat:.1f}%;background:#dc2626;"></span>'
        f'</div>'
        f'<div class="prob-pills">'
        f'<span class="prob-pill-item"><span style="color:#16a34a;">●</span> Lancar <b>{p_low:.0f}%</b></span>'
        f'<span class="prob-pill-item"><span style="color:#d97706;">●</span> Normal <b>{p_norm:.0f}%</b></span>'
        f'<span class="prob-pill-item"><span style="color:#dc2626;">●</span> Padat <b>{p_padat:.0f}%</b></span>'
        f'</div>'
    )


def route_card(rank: int, row, is_best: bool, is_main: bool) -> str:
    tags = ""
    if is_best:
        tags += '<span class="tag best">PALING LANCAR</span>'
    if is_main:
        tags += '<span class="tag">JALAN UTAMA</span>'
    return (
        f'<div class="route{" best" if is_best else ""}">'
        f'<div class="top">'
        f'<div class="name-wrap"><span class="rank-pill">#{rank}</span>'
        f'<span class="name">{escape(row["Road"])}</span>{tags}</div>'
        f'<div>{badge(row["Status"])}</div>'
        f'</div>'
        f'{proba_strip(row)}'
        f'<div class="route-stats">'
        f'<div class="route-stat">Risiko macet<b>{row["RiskScore"]:.0f} / 100</b></div>'
        f'<div class="route-stat">Perkiraan kendaraan<b>±{int(row["Total"])} kend./15 mnt</b></div>'
        f'<div class="route-stat">Cadangan waktu<b>{escape(row["Buffer"])}</b></div>'
        f'</div></div>'
    )
