"""Check the export rules on a tiny made-up lake. No real data is used here."""

import sys
from pathlib import Path

import duckdb
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import export_dashboard as export  # noqa: E402


@pytest.fixture
def lake():
    con = duckdb.connect()
    con.execute("""
        create table pstats (season int, team varchar, athleteId int, name varchar, pname varchar,
                             games int, minutes int, usage double, offensiveRating double);
        insert into pstats values
            (2021, 'Arkansas', 1, 'Al Back',        'al back',    10, 300, 20, 100),
            (2021, 'Elsewhere', 2, 'Bo Grad',       'bo grad',    10, 300, 20, 100),
            (2022, 'Arkansas', 1, 'Al Back',        'al back',    10, 400, 20, 100),
            (2022, 'Arkansas', 2, 'Bo Grad',        'bo grad',    10, 200, 20, 100),
            (2022, 'Arkansas', 3, 'Cy Portal',      'cy portal',  10, 200, 20, 100),
            (2022, 'Arkansas', 4, 'Di Fresh Jr.',   'di fresh',   10, 150, 25, 110),
            (2022, 'Arkansas', 5, 'Ed Walkon',      'ed walkon',   5,  50, 10,  90);
        create table portal_named (destination_name varchar, dest_season int, pname varchar);
        insert into portal_named values ('Arkansas', 2022, 'cy portal');
        create table recruiting_players (id int, year int, name varchar, athleteId int,
                                         committedTo_name varchar, stars int, ranking int);
        insert into recruiting_players values (9, 2021, 'Di Fresh', null, 'Arkansas', 5, 1);
        create table d1_team_stats (season int, team varchar, wins int, losses int);
        insert into d1_team_stats values (2022, 'Arkansas', 7, 3);
        create table d1_games_final (startDate varchar);
        insert into d1_games_final values ('2022-03-02T03:00:00.000Z');
    """)
    return con


def test_players_land_in_the_right_group(lake):
    tables, _ = export.build_tables(lake)
    groups = tables["minutes_by_player"].set_index("player")["player_group"].to_dict()
    assert groups == {
        "Al Back": "Returning",
        "Bo Grad": "Transfers",    # missing from the portal data, caught by earlier stats
        "Cy Portal": "Transfers",  # no earlier stats, caught by the portal data
        "Di Fresh Jr.": "Freshmen",
        "Ed Walkon": "Other",
    }


def test_shares_and_dates(lake):
    tables, meta = export.build_tables(lake)
    season = tables["continuity"].iloc[0]
    assert season[["returning_pct", "transfers_pct", "freshmen_pct", "other_pct"]].tolist() == [
        40, 40, 15, 5]
    assert meta["data_through"] == "2022-03-01"  # 3:00 UTC is still the night before in Arkansas


def test_benchmark_leaves_out_the_current_season():
    freshmen = pd.DataFrame({
        "season": [2022] * 20 + [2023], "stars": 5,
        "mpg": [10.0] * 20 + [40.0], "usage": 20.0, "ortg": 100.0,
    })
    result = export.build_benchmark(freshmen, current_season=2023)
    assert result.loc[result["metric"] == "mpg", "average"].item() == 10


def test_check_stops_bad_shares():
    good = pd.DataFrame({"returning_pct": [50.0], "transfers_pct": [50.0], "freshmen_pct": [0.0],
                         "other_pct": [0.0], "wins": [1], "losses": [1]})
    export.check({"continuity": good})
    with pytest.raises(ValueError):
        export.check({"continuity": good.assign(other_pct=20.0)})
