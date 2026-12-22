"""Check the Roster Lab rules on a tiny made-up lake. No real data is used here."""

import sys
from pathlib import Path

import duckdb
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import tables  # noqa: E402


@pytest.fixture
def lake():
    con = duckdb.connect()
    con.execute("""
        create table pstats (season int, teamId int, team varchar, athleteId int, name varchar,
                             pname varchar, minutes int);
        insert into pstats values
            (2021, 1, 'Home', 1, 'Al Back', 'al back', 300),
            (2021, 2, 'Away', 2, 'Bo Grad', 'bo grad', 300),
            (2022, 1, 'Home', 1, 'Al Back', 'al back', 400),
            (2022, 1, 'Home', 2, 'Bo Grad', 'bo grad', 200),
            (2022, 1, 'Home', 3, 'Cy Portal', 'cy portal', 200),
            (2022, 1, 'Home', 4, 'Di Fresh Jr.', 'di fresh', 150),
            (2022, 1, 'Home', 5, 'Ed Satout', 'ed satout', 50);
        create table portal_named (destination_id int, dest_season int, pname varchar);
        insert into portal_named values (1, 2022, 'cy portal');
        create table recruiting_players (year int, name varchar, athleteId int,
                                         committedTo_id int);
        insert into recruiting_players values (2021, 'Di Fresh', null, 1);
        create table roster (id int, season int);
        insert into roster values (1, 2021), (1, 2022), (2, 2021), (2, 2022), (3, 2022),
                                  (4, 2022), (5, 2021), (5, 2022);
    """)
    return con


def test_players_land_in_the_right_group(lake):
    rosters = lake.execute(tables.ROSTER_SQL, {"first_season": 2022}).df()
    assert rosters.set_index("player")["player_group"].to_dict() == {
        "Al Back": "Returning",
        "Bo Grad": "Transfers",    # missing from the portal data, caught by earlier stats
        "Cy Portal": "Transfers",  # no earlier stats, caught by the portal data
        "Di Fresh Jr.": "New to D1",
        "Ed Satout": "Other",      # on last year's roster but never played
    }
    shares = tables.continuity_table(rosters).iloc[0]
    assert shares[list(tables.GROUPS.values())].tolist() == [40, 40, 15, 5]


def test_benchmark_leaves_out_the_current_season():
    freshmen = pd.DataFrame({
        "season": [2022] * 20 + [2023], "stars": 5,
        "mpg": [10.0] * 20 + [40.0], "usage": 20.0, "ortg": 100.0,
    })
    result = tables.benchmark_table(freshmen, current_season=2023)
    assert result.loc[result["metric"] == "mpg", "average"].item() == 10


def test_check_blocks_raw_ids():
    with pytest.raises(ValueError, match="raw ID"):
        tables.check({"players_2026": pd.DataFrame({"athleteId": [1]})}, {})
