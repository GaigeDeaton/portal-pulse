"""Open each page with the published data and make sure nothing errors."""

import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
PAGES = sorted(p.stem for p in (ROOT / "views").glob("*.py"))


@pytest.fixture
def open_page(monkeypatch):
    monkeypatch.chdir(ROOT)

    def start(page):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
        app.switch_page(f"views/{page}.py").run()
        assert not app.exception
        return app
    return start


@pytest.mark.parametrize("page", PAGES)
def test_page_runs_for_first_and_last_choice(page, open_page):
    app = open_page(page)
    for box in range(len(app.selectbox)):
        for i in {0, len(app.selectbox[box].options) - 1}:
            app.selectbox[box].select_index(i).run()
            assert not app.exception


def test_player_search(open_page):
    app = open_page("player_stats")
    app.text_input[0].set_value("no such player").run()
    assert not app.exception
    assert app.info


def test_app_and_pipeline_agree_on_weights_and_bands():
    import pulse_score

    import common
    assert {p: w for p, (w, _) in common.PILLARS.items()} == pulse_score.PILLAR_WEIGHTS
    assert common.MIN_MINUTES == pulse_score.MIN_MINUTES
    assert common.REGULAR_MINUTES == pulse_score.REGULAR_MINUTES
    assert [(low, name) for low, name, _ in common.BANDS] == pulse_score.BANDS
    for pillar, (_, stats) in common.PILLARS.items():
        assert set(stats) == {f"g_{s}" for s in pulse_score.STAT_WEIGHTS[pillar]}
