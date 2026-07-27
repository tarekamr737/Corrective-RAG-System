from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_streamlit_app_renders_empty_workspace_without_errors(monkeypatch) -> None:
    test_data_dir = Path(__file__).resolve().parents[1] / ".tmp" / "test-smoke"
    monkeypatch.setenv("EVIDENCE_DESK_DATA_DIR", str(test_data_dir))
    app = AppTest.from_file("app.py")

    app.run(timeout=20)

    assert not app.exception
    assert any("Build your evidence base first" in element.value for element in app.markdown)
