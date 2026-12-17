"""Helper kompatibilitas lintas versi Streamlit (dari 1.18 sampai terbaru).

Masalah yang diselesaikan: parameter untuk 'melebarkan' widget berubah-ubah antar versi.

    Streamlit lama   (<1.40) : st.image(use_column_width=True)       <- use_container_width -> TypeError!
    Streamlit tengah (1.40+) : use_container_width=True
    Streamlit baru   (1.50+) : width="stretch"  (use_container_width dihapus bertahap)

Kita mendeteksi kemampuan fungsinya lewat inspect.signature (bukan menebak nomor versi),
jadi tetap benar di versi mana pun.
"""
from __future__ import annotations

import inspect

import streamlit as st


def stretch_kwargs(fn) -> dict:
    """Kwargs yang tepat agar widget `fn` melebar penuh di versi Streamlit yang terpasang."""
    try:
        params = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return {}
    width = params.get("width")
    # Streamlit baru: width bertipe 'Width' (menerima "stretch"); lama: int | None.
    if width is not None and "Width" in str(width.annotation):
        return {"width": "stretch"}
    if "use_container_width" in params:
        return {"use_container_width": True}
    if "use_column_width" in params:
        return {"use_column_width": True}
    return {}


def image(path, **kwargs) -> None:
    st.image(path, **{**stretch_kwargs(st.image), **kwargs})


def altair_chart(chart, **kwargs) -> None:
    st.altair_chart(chart, **{**stretch_kwargs(st.altair_chart), **kwargs})


def pydeck_chart(deck, **kwargs) -> None:
    st.pydeck_chart(deck, **{**stretch_kwargs(st.pydeck_chart), **kwargs})
