import compat


def _new(image, width: "Width" = "content", use_container_width=None): ...          # Streamlit baru
def _mid(image, use_container_width=False): ...                                        # Streamlit tengah
def _old(image, width: "int | None" = None, use_column_width=None): ...              # Streamlit lama (<1.40)
def _bare(image): ...


def test_stretch_kwargs_for_each_streamlit_generation():
    assert compat.stretch_kwargs(_new) == {"width": "stretch"}
    assert compat.stretch_kwargs(_mid) == {"use_container_width": True}
    assert compat.stretch_kwargs(_old) == {"use_column_width": True}   # penyebab error image() di Streamlit lama
    assert compat.stretch_kwargs(_bare) == {}


def test_installed_streamlit_widgets_accept_the_kwargs():
    import inspect
    import streamlit as st

    for fn in (st.image, st.altair_chart, st.dataframe, st.pydeck_chart):
        params = inspect.signature(fn).parameters
        assert all(k in params for k in compat.stretch_kwargs(fn))
