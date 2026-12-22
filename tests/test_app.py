"""Open each page with the published data and make sure nothing errors."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("page", ["views/continuity.py", "views/freshmen.py"])
def test_page_runs_for_every_choice(page, monkeypatch):
    monkeypatch.chdir(ROOT)
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    app.switch_page(page).run()
    assert not app.exception
    for box in range(len(app.selectbox)):
        for i in range(len(app.selectbox[box].options)):
            app.selectbox[box].select_index(i).run()
            assert not app.exception
