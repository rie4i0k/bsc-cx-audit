"""Smoke tests: the Streamlit app starts and renders every tab without errors."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def test_app_runs_with_sample_data():
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    assert [t.label for t in at.tabs] == [
        "Overview", "Where customers drop off", "Review explorer", "Test orders", "Export"]
    assert any("SYNTHETIC SAMPLE DATA" in m.value for m in at.markdown)


def test_filters_change_results():
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.sidebar.multiselect[1].set_value(["Trimmer"]).run()  # product category
    assert not at.exception


def test_upload_mode_without_file_shows_prompt():
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.sidebar.radio[0].set_value("Upload my CSVs").run()
    assert not at.exception
    assert any("Upload a reviews CSV" in m.value for m in at.markdown)
