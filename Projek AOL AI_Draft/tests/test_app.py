import pytest

pytest.importorskip("streamlit")
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def test_app_runs_without_exception():
    at = AppTest.from_file(APP, default_timeout=90).run()
    assert not at.exception


def test_app_with_no_alternatives_and_rain():
    at = AppTest.from_file(APP, default_timeout=90).run()
    at.multiselect[0].set_value([])
    at.radio[0].set_value("Hujan")
    at.run()
    assert not at.exception
    assert any("alternatif" in w.value for w in at.warning)
