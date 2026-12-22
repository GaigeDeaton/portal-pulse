"""Export the dashboard's small derived tables from the local lake, then push them.

Runs on the Mac after the daily lake rebuild:

    python scripts/export_dashboard.py --lake "/path/to/lake.duckdb"           # write files only
    python scripts/export_dashboard.py --lake "/path/to/lake.duckdb" --push    # write, commit, push

What it does
1. Opens lake.duckdb read-only, so it can never change the lake.
2. Builds four small summary files (described in docs/data.md).
3. Checks them. If anything looks wrong it stops, and yesterday's files stay live.
4. With --push, commits only those files and pushes to GitHub. Streamlit then redeploys.

Raw API data and the lake itself never leave the Mac.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

import duckdb
import pandas as pd

TEAM = "Arkansas"
FIRST_SEASON = 2022  # 2021 is in the lake only as the "who was here last year" baseline
MIN_MINUTES = 100    # usage and offensive rating are too noisy below this
GROUPS = ["Returning", "Transfers", "Freshmen", "Other"]

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "data"

# Lowercase a name and drop Jr./Sr./II/III/IV, so "Nick Smith Jr." matches "Nick Smith".
# This is the same rule the lake uses for its own `pname` columns.
CLEAN_NAME = r"regexp_replace(lower(trim({})), ' (jr\.?|sr\.?|ii|iii|iv)$', '')"

# Every player-season for the team, labelled by how the player got there.
# The first matching rule wins:
#   Returning  played for this team last season
#   Transfers  has earlier Division I stats at another school, or is in the portal
#              data with this team as the destination
#   Freshmen   is in this team's most recent recruiting class
#   Other      everyone else, mostly walk-ons
# Checking earlier stats matters: some transfers are missing from the portal data.
MINUTES_SQL = rf"""
with cur as (
    select season, athleteId, name, pname, minutes
    from pstats
    where team = $team and minutes > 0
),
labelled as (
    select
        c.season, c.name, c.minutes,
        case
            when exists (
                select 1 from cur p
                where p.season = c.season - 1
                  and (p.athleteId = c.athleteId or p.pname = c.pname)
            ) then 'Returning'
            when exists (
                select 1 from pstats p
                where p.athleteId = c.athleteId and p.season < c.season and p.team <> $team
            ) or exists (
                select 1 from portal_named t
                where t.destination_name = $team
                  and t.dest_season = c.season and t.pname = c.pname
            ) then 'Transfers'
            when exists (
                select 1 from recruiting_players r
                where r.committedTo_name = $team and r.year = c.season - 1
                  and (r.athleteId = c.athleteId or {CLEAN_NAME.format("r.name")} = c.pname)
            ) then 'Freshmen'
            else 'Other'
        end as player_group
    from cur c
)
select
    season, name as player, player_group,
    100.0 * minutes / sum(minutes) over (partition by season) as minutes_pct
from labelled
where season >= $first_season
order by season, minutes_pct desc, player
"""

RECORDS_SQL = """
select season, wins, losses
from d1_team_stats
where team = $team and season >= $first_season
"""

# Every ranked recruit in Division I who played for the school they committed to
# in the season right after their class year.
FRESHMEN_SQL = rf"""
select distinct on (r.id)
    r.year + 1 as season, r.committedTo_name as team, r.name as player,
    r.stars, r.ranking, s.games, s.minutes,
    s.minutes * 1.0 / s.games as mpg,
    case when s.minutes >= $min_minutes then s.usage end as usage,
    case when s.minutes >= $min_minutes then s.offensiveRating end as ortg
from recruiting_players r
join pstats s
  on s.team = r.committedTo_name
 and s.season = r.year + 1
 and (s.athleteId = r.athleteId or s.pname = {CLEAN_NAME.format("r.name")})
where s.games > 0 and r.year + 1 >= $first_season
order by r.id, (s.athleteId = r.athleteId) desc nulls last
"""


def query(con, sql, **params):
    return con.execute(sql, params).df()


def build_continuity(minutes, records):
    """One row per season: the share of minutes played by each group, plus the record."""
    shares = (
        minutes.pivot_table(index="season", columns="player_group",
                            values="minutes_pct", aggfunc="sum")
        .reindex(columns=GROUPS)
        .fillna(0.0)
        .reset_index()
        .rename(columns={g: f"{g.lower()}_pct" for g in GROUPS})
    )
    return shares.merge(records, on="season", how="left")


def build_benchmark(freshmen, current_season):
    """Average and middle-50% range by star rating, using completed seasons only."""
    done = freshmen[freshmen["season"] < current_season]
    rows = []
    for stars, tier in done.groupby("stars"):
        for metric in ("mpg", "usage", "ortg"):
            values = tier[metric].dropna()
            if len(values) < 20:  # too few players to call it a benchmark
                continue
            rows.append({
                "stars": int(stars), "metric": metric, "players": len(values),
                "average": values.mean(),
                "p25": values.quantile(0.25), "p75": values.quantile(0.75),
            })
    return pd.DataFrame(rows)


def build_tables(con):
    minutes = query(con, MINUTES_SQL, team=TEAM, first_season=FIRST_SEASON)
    records = query(con, RECORDS_SQL, team=TEAM, first_season=FIRST_SEASON)
    freshmen = query(con, FRESHMEN_SQL, min_minutes=MIN_MINUTES, first_season=FIRST_SEASON)

    current_season = int(minutes["season"].max())
    team_freshmen = (
        freshmen[freshmen["team"] == TEAM]
        .drop(columns="team")
        .sort_values(["season", "ranking", "player"])
    )
    # Game times are stored in UTC. Late games need Central time to get the right date.
    last_game = query(con, "select max(startDate) as d from d1_games_final")["d"][0]
    through = pd.Timestamp(last_game).tz_convert("America/Chicago").date().isoformat()

    tables = {
        "minutes_by_player": minutes,
        "continuity": build_continuity(minutes, records),
        "team_freshmen": team_freshmen,
        "freshman_benchmark": build_benchmark(freshmen, current_season),
    }
    meta = {"team": TEAM, "first_season": FIRST_SEASON,
            "current_season": current_season, "data_through": through,
            "min_minutes": MIN_MINUTES}
    return tables, meta


def check(tables):
    """Stop before publishing if the numbers can't be right."""
    for name, df in tables.items():
        if df.empty:
            raise ValueError(f"{name} is empty")
        if len(df) > 1000:
            raise ValueError(f"{name} has {len(df)} rows; that is too big for a summary table")
    cont = tables["continuity"]
    totals = cont[[f"{g.lower()}_pct" for g in GROUPS]].sum(axis=1)
    if not totals.between(99.9, 100.1).all():
        raise ValueError("continuity shares do not add up to 100%")
    if cont[["wins", "losses"]].isna().any().any():
        raise ValueError("a season is missing its win-loss record")


def write(tables, meta, folder=DATA):
    folder.mkdir(exist_ok=True)
    paths = []
    for name, df in tables.items():
        path = folder / f"{name}.csv"
        df.round(1).to_csv(path, index=False)
        paths.append(path)
        print(f"wrote {path.name}: {len(df)} rows")
    path = folder / "meta.json"
    path.write_text(json.dumps(meta, indent=2) + "\n")
    return paths + [path]


def git(*args):
    return subprocess.run(["git", "-C", str(REPO), *args], check=True,
                          text=True, capture_output=True).stdout.strip()


def sync():
    """Get the latest main first, so the push at the end can't conflict."""
    branch = git("branch", "--show-current")
    if branch != "main":
        raise RuntimeError(f"the repo is on branch '{branch}'; switch to main first")
    git("pull", "--ff-only", "origin", "main")


def publish(paths, through):
    files = [str(p.relative_to(REPO)) for p in paths]
    git("add", "--", *files)
    if git("diff", "--cached", "--name-only", "--", *files):
        # Naming the files means nothing else in the folder can be committed by accident.
        git("commit", "-m", f"Update dashboard data through {through}", "--", *files)
    # Push even when nothing changed today, in case yesterday's push failed offline.
    git("push", "origin", "main")
    print("pushed to GitHub")


def main():
    parser = argparse.ArgumentParser(description="Export dashboard tables from the lake")
    parser.add_argument("--lake", required=True, type=Path, help="path to lake.duckdb")
    parser.add_argument("--push", action="store_true", help="commit and push the files")
    args = parser.parse_args()

    if args.push:
        sync()
    con = duckdb.connect(str(args.lake.expanduser()), read_only=True)
    try:
        tables, meta = build_tables(con)
    finally:
        con.close()
    check(tables)
    paths = write(tables, meta)
    if args.push:
        publish(paths, meta["data_through"])


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(f"EXPORT FAILED: {' '.join(error.cmd)}\n{error.stderr}")
    except Exception as error:
        sys.exit(f"EXPORT FAILED: {error}")
