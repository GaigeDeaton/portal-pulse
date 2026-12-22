"""Check the Pulse Score rules on made-up players. No real data is used here."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import pulse_score as ps  # noqa: E402


def test_grades_follow_the_curve():
    assert ps.percentile_to_grade(0.5) == pytest.approx(75, abs=0.1)
    assert ps.percentile_to_grade(0.97) == pytest.approx(90, abs=0.1)
    assert ps.percentile_to_grade(1.0) == 99
    grades = ps.percentile_to_grade(np.linspace(0, 1, 500))
    assert (np.diff(grades) >= 0).all()


def test_weights_add_up():
    assert sum(ps.PILLAR_WEIGHTS.values()) == 100
    for pillar in ps.PILLAR_WEIGHTS:
        for group in ("Guard", "Forward", "Center"):
            assert sum(ps.stat_weights(pillar, group).values()) == 100


def players(n=200, seed=1):
    """Made-up graded stats for guards from the yardstick seasons."""
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({f"g_{s}": rng.uniform(50, 95, n) for s in ps.STATS})
    return df.assign(group="Guard", season=2024)


def test_unused_shot_zone_hands_its_weight_to_the_rest():
    df = players(1)
    df[[f"g_{s}" for s in ps.STATS]] = 80.0
    df["g_mid"] = np.nan
    scored = ps.add_scores(df)
    assert scored["Scoring"].item() == pytest.approx(80)
    assert scored["score"].item() == pytest.approx(80)


def test_yardstick_does_not_move_when_the_new_season_changes():
    rng = np.random.default_rng(2)
    df = pd.DataFrame({"season": [2024] * 300 + [2027] * 50, "group": "Guard", "schedule": 0.0,
                       "minutes": 500, "pts40": rng.normal(15, 4, 350)})
    before = ps.grade_stat(df, "pts40")
    df.loc[df["season"] == 2027, "pts40"] += 20
    after = ps.grade_stat(df, "pts40")
    old = df["season"] == 2024
    pd.testing.assert_series_equal(before[old], after[old])


def test_harder_schedule_and_fewer_fouls_grade_higher():
    df = pd.DataFrame({"season": 2024, "group": "Guard", "minutes": 500,
                       "schedule": [0.0] * 100 + [2.0], "pts40": [*range(100), 50],
                       "pf40": [*range(100), 50]})
    points, fouls = ps.grade_stat(df, "pts40"), ps.grade_stat(df, "pf40")
    assert points[100] > points[50]
    assert fouls[100] > fouls[50]
    assert fouls[0] > fouls[99]


def test_small_samples_are_pulled_toward_average():
    df = pd.DataFrame({"season": 2024, "group": "Guard", "schedule": 0.0,
                       "minutes": [1000] * 100 + [160], "pts40": [*range(100), 99]})
    grades = ps.grade_stat(df, "pts40")
    assert grades[100] < grades[99]


def test_unlisted_position_goes_by_height():
    df = pd.DataFrame({"season": 2024, "position": ["G", "F", "C", None, "ATH", None],
                       "height": [74, 79, 83, 73, 84, None]})
    assert ps.position_group(df).tolist() == [
        "Guard", "Forward", "Center", "Guard", "Center", "Forward"]


def test_part_timers_do_not_move_anyone_elses_grade():
    regulars = pd.DataFrame({"season": 2024, "group": "Guard", "schedule": 0.0,
                             "minutes": 500, "pts40": range(100)})
    part_timers = regulars.assign(minutes=60, pts40=50)
    alone = ps.grade_stat(regulars, "pts40")
    mixed = ps.grade_stat(pd.concat([regulars, part_timers], ignore_index=True), "pts40")
    assert mixed[:100].tolist() == alone.tolist()


def test_a_season_never_trains_its_own_forecast():
    assert 2024 not in ps.other_seasons(2024)
    # A season still being played learns from every finished season
    assert ps.other_seasons(2027) == list(range(ps.YARDSTICK[0] + 1, ps.YARDSTICK[1] + 1))


def test_predict_recovers_a_simple_pattern():
    rng = np.random.default_rng(1)
    past = pd.DataFrame({"last": rng.normal(75, 5, 500), "flat": 1.0})
    past["now"] = 10 + 0.8 * past["last"]
    rows = pd.DataFrame({"last": [70.0, 80.0], "flat": 1.0})
    guess = ps.predict(past, rows, ["last", "flat"], ["now"])[:, 0]
    assert guess == pytest.approx([66, 74], abs=0.2)
