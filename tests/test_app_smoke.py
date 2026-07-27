from __future__ import annotations

from streamlit.testing.v1 import AppTest


def test_streamlit_app_renders_empty_workspace_without_errors() -> None:
    app = AppTest.from_file("app.py")

    app.run(timeout=20)

    assert not app.exception
    assert any("Build your evidence base first" in element.value for element in app.markdown)
