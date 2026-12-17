"""Grafik Altair untuk peluang kondisi jalan & skor risiko macet."""
from __future__ import annotations

import altair as alt
import pandas as pd

from config import CLASS_ORDER, STATUS_INFO

SCORE_SCALE = alt.Scale(
    domain=[0, 50, 100],
    range=["#16a34a", "#d97706", "#dc2626"],
)
STATUS_LABELS = [STATUS_INFO[c].label for c in CLASS_ORDER]
STATUS_SCALE = alt.Scale(
    domain=STATUS_LABELS,
    range=[STATUS_INFO[c].color for c in CLASS_ORDER],
)
VEHICLE_SCALE = alt.Scale(
    domain=["Mobil", "Motor", "Bus", "Truk"],
    range=["#2563eb", "#0d9488", "#d97706", "#64748b"],
)
ROUTE_PALETTE = ["#2563eb", "#16a34a", "#ea580c", "#7c3aed"]


def _cfg(chart: alt.Chart) -> alt.Chart:
    return (
        chart.configure(background="transparent")
        .configure_view(strokeWidth=0)
        .configure_axis(
            labelFontSize=12,
            titleFontSize=12,
            labelColor="#1e293b",
            titleColor="#0f172a",
            gridColor="#c2cddb",
            domainColor="#94a3b8",
        )
        .configure_legend(
            labelFontSize=12,
            titleFontSize=12,
            labelColor="#1e293b",
            titleColor="#0f172a",
        )
    )


def heatmap(df_day: pd.DataFrame, selected_hour: int, route_order: list[str]) -> alt.Chart:
    hourly = df_day.groupby(["Short", "Hour"], as_index=False)["RiskScore"].mean()
    base = alt.Chart(hourly).encode(
        x=alt.X("Hour:O", title="Jam (WIB)", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("Short:N", title=None, sort=route_order),
    )
    cells = base.mark_rect(stroke="#dce3ec", strokeWidth=1.5, cornerRadius=3).encode(
        color=alt.Color("RiskScore:Q", scale=SCORE_SCALE, legend=alt.Legend(title="Risiko Macet")),
        tooltip=[
            alt.Tooltip("Short:N", title="Jalan"),
            alt.Tooltip("Hour:O", title="Jam"),
            alt.Tooltip("RiskScore:Q", title="Risiko Macet", format=".0f"),
        ],
    )
    marker = (
        alt.Chart(pd.DataFrame({"Hour": [selected_hour]}))
        .mark_rule(color="#e11d48", strokeWidth=3)
        .encode(x="Hour:O")
    )
    return _cfg((cells + marker).properties(height=max(130, 48 * len(route_order))))


def timeline(df_day: pd.DataFrame, selected_x: float) -> alt.Chart:
    d = df_day.assign(X=df_day["Hour"] + df_day["Minute"] / 60)
    line = alt.Chart(d).mark_line(interpolate="monotone", strokeWidth=2.5).encode(
        x=alt.X(
            "X:Q",
            title="Jam (WIB)",
            scale=alt.Scale(domain=[0, 24]),
            axis=alt.Axis(values=list(range(0, 25, 3))),
        ),
        y=alt.Y("RiskScore:Q", title="Risiko macet (0–100)", scale=alt.Scale(domain=[0, 100])),
        color=alt.Color("Short:N", title="Jalan", scale=alt.Scale(range=ROUTE_PALETTE)),
        tooltip=[
            alt.Tooltip("Short:N", title="Jalan"),
            alt.Tooltip("Time:N", title="Jam"),
            alt.Tooltip("RiskScore:Q", title="Risiko Macet", format=".0f"),
            alt.Tooltip("ProbaSummary:N", title="Peluang Kondisi"),
        ],
    )
    now = (
        alt.Chart(pd.DataFrame({"X": [selected_x]}))
        .mark_rule(color="#e11d48", strokeDash=[6, 4], strokeWidth=2)
        .encode(x="X:Q")
    )
    return _cfg((line + now).properties(height=300))


def composition(df_now: pd.DataFrame) -> alt.Chart:
    long = df_now.rename(columns={"Car": "Mobil", "Bike": "Motor", "Bus": "Bus", "Truck": "Truk"}).melt(
        id_vars=["Short"],
        value_vars=["Mobil", "Motor", "Bus", "Truk"],
        var_name="Jenis",
        value_name="Jumlah",
    )
    return _cfg(
        alt.Chart(long)
        .mark_bar(cornerRadiusEnd=3)
        .encode(
            y=alt.Y("Short:N", title=None, sort=list(df_now["Short"])),
            x=alt.X("Jumlah:Q", title="Kendaraan per 15 menit", stack="zero"),
            color=alt.Color("Jenis:N", scale=VEHICLE_SCALE, title="Jenis"),
            tooltip=["Short", "Jenis", "Jumlah"],
        )
        .properties(height=max(130, 52 * len(df_now)))
    )


def probabilities(df_now: pd.DataFrame) -> alt.Chart:
    cols = {f"P_{c}": STATUS_INFO[c].label for c in CLASS_ORDER}
    long = df_now.melt(id_vars=["Short"], value_vars=list(cols), var_name="Kelas", value_name="Prob")
    long["Kelas"] = long["Kelas"].map(cols)
    return _cfg(
        alt.Chart(long)
        .mark_bar(cornerRadiusEnd=2)
        .encode(
            y=alt.Y("Short:N", title=None, sort=list(df_now["Short"])),
            x=alt.X("Prob:Q", title="Peluang (%)", stack="normalize", axis=alt.Axis(format="%")),
            color=alt.Color("Kelas:N", scale=STATUS_SCALE, sort=STATUS_LABELS, title="Kondisi"),
            order=alt.Order("Kelas:N", sort="ascending"),
            tooltip=["Short", "Kelas", alt.Tooltip("Prob:Q", format=".1f")],
        )
        .properties(height=max(130, 52 * len(df_now)))
    )
