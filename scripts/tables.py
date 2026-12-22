"""Build the summary tables the dashboard reads.

Only calculated numbers go in here: per-game averages, percentages, shares and Pulse grades.
Season totals, IDs and other raw API fields stay in the lake.
"""

import json

import pandas as pd
from pulse_score import CLEAN_NAME, PILLAR_WEIGHTS, STATS, YARDSTICK, compute

FIRST_SEASON = 2022     # 2021 is in the lake only as the "who was here last year" baseline
FRESHMAN_MINUTES = 100  # usage and offensive rating are too noisy below this
GROUPS = {"Returning": "returning_pct", "Transfers": "transfers_pct",
          "New to D1": "new_pct", "Other": "other_pct"}

# ---------------------------------------------------------------- players

PLAYER_STATS = ["mpg", "ppg", "rpg", "apg", "spg", "bpg", "topg", "fg_pct", "three_pct",
                "ft_pct_raw", "ts", "efg", "usage", "ortg", "drtg", "porpag", "orb_pct",
                "drb_pct", "ast_pct", "tov_pct"]


def player_table(result, positions):
    """One row per player and season: stats, grades, and the on-paper version of each grade.

    Includes everyone on the roster. Players who haven't appeared have 0 games and no stats.
    """
    raw = result["raw"]
    df = raw[raw["season"] >= FIRST_SEASON].copy()
    per_game = {"mpg": "minutes", "ppg": "points", "rpg": "reb", "apg": "assists",
                "spg": "steals", "bpg": "blocks", "topg": "turnovers"}
    for new, total in per_game.items():
        df[new] = df[total] / df["games"]
    df["fg_pct"] = 100 * df["fgm"] / df["fga"].where(df["fga"] > 0)
    df["three_pct"] = 100 * df["fg3m"] / df["fg3a"].where(df["fg3a"] > 0)
    df["ft_pct_raw"] = 100 * df["ftm"] / df["fta"].where(df["fta"] > 0)

    keys = ["season", "teamId", "athleteId"]
    grades = [f"g_{s}" for s in STATS]
    parts = ["score", *PILLAR_WEIGHTS]
    df = df.merge(result["players"][keys + parts + grades], on=keys, how="left")
    about = ["name", "team", "conference"]
    paper = result["paper"][[*keys, *about, "path", *parts, *grades]]
    paper = paper[paper["season"] >= FIRST_SEASON]
    paper = paper.rename(columns={c: f"{c}_paper" for c in parts + grades})
    df = df.merge(paper, on=keys, how="outer", suffixes=("", "_roster"))

    # Players on the roster who haven't played get their details from the roster instead
    for column in about:
        df[column] = df[column].fillna(df[f"{column}_roster"])
    listed = positions.drop_duplicates(["season", "athleteId"])
    df = df.merge(listed, on=["season", "athleteId"], how="left", suffixes=("", "_listed"))
    group = df["position_listed"].str.split().str[-1]  # "Point Guard" becomes "Guard"
    df["group"] = df["group"].fillna(group.where(group.isin(["Guard", "Forward", "Center"])))
    df["games"] = df["games"].fillna(0).astype(int)
    # A few players are in the source twice under two IDs. Keep the entry with the real season.
    df = df.sort_values("games", ascending=False).drop_duplicates(["season", "teamId", "name"])

    columns = ["season", "name", "team", "conference", "group", "path", "games", *PLAYER_STATS]
    for c in parts + grades:
        columns += [c, f"{c}_paper"]
    df = df[columns].rename(columns={"name": "player", "group": "position",
                                     "ft_pct_raw": "ft_pct"})
    return df.sort_values(["score", "player"], ascending=[False, True], na_position="last")


# ---------------------------------------------------------------- teams

TEAMS_SQL = """
select t.season, t.teamId, t.team, t.conference, t.wins, t.losses, t.pace,
       t.teamStats_rating as ortg, t.opponentStats_rating as drtg,
       t.teamStats_rating - t.opponentStats_rating as net,
       1.0 * t.teamStats_points_total / t.games as ppg,
       1.0 * t.opponentStats_points_total / t.games as opp_ppg,
       t.teamStats_fourFactors_effectiveFieldGoalPct as efg,
       t.opponentStats_fourFactors_effectiveFieldGoalPct as opp_efg,
       100.0 * t.teamStats_threePointFieldGoals_made
         / t.teamStats_threePointFieldGoals_attempted as three_pct,
       100.0 * t.teamStats_threePointFieldGoals_attempted
         / t.teamStats_fieldGoals_attempted as three_rate,
       100.0 * t.teamStats_freeThrows_made / t.teamStats_freeThrows_attempted as ft_pct,
       100.0 * t.teamStats_freeThrows_attempted / t.teamStats_fieldGoals_attempted as ft_rate,
       100.0 * t.teamStats_rebounds_offensive
         / (t.teamStats_rebounds_offensive + t.opponentStats_rebounds_defensive) as orb_pct,
       100.0 * t.teamStats_rebounds_defensive
         / (t.teamStats_rebounds_defensive + t.opponentStats_rebounds_offensive) as drb_pct,
       100.0 * t.teamStats_turnovers_total / t.teamStats_possessions as tov_pct,
       100.0 * t.opponentStats_turnovers_total / t.opponentStats_possessions as opp_tov_pct,
       s.rating as srs
from d1_team_stats t
left join srs s on s.season = t.season and s.teamId = t.teamId
where t.season >= $first_season
"""


def team_table(con, result):
    teams = con.execute(TEAMS_SQL, {"first_season": FIRST_SEASON}).df()
    df = teams.merge(result["teams"], on=["season", "teamId"], how="left").drop(columns="teamId")
    return df.sort_values(["score", "team"], ascending=[False, True], na_position="last")


# ---------------------------------------------------------------- Roster Lab

# Every player-season, labelled by how the player got to the team. The first match wins:
#   Returning  played for this team last season
#   Transfers  has earlier Division I stats at another school, or is in the portal
#              data with this team as the destination
#   New to D1  first season on any Division I roster in the lake: freshmen, plus
#              junior college and international newcomers
#   Other      everyone else, mostly players who sat out last season
# Checking earlier stats matters: some transfers are missing from the portal data.
ROSTER_SQL = rf"""
with cur as (
    select season, teamId, team, athleteId, name, pname, sum(minutes) as minutes
    from pstats where minutes > 0
    group by all
),
earlier as (
    select athleteId, teamId, min(season) as first_season from cur group by 1, 2
),
portal_in as (
    select distinct destination_id as teamId, dest_season as season, pname
    from portal_named where destination_id is not null
),
recruits as (
    select committedTo_id as teamId, year + 1 as season, athleteId,
           {CLEAN_NAME.format("name")} as pname
    from recruiting_players where committedTo_id is not null
),
first_listed as (
    select id as athleteId, min(season) as first_season from roster group by 1
)
select c.season, c.team, c.name as player,
    case
        when exists (select 1 from cur p where p.teamId = c.teamId and p.season = c.season - 1
                     and p.athleteId = c.athleteId)
          or exists (select 1 from cur p where p.teamId = c.teamId and p.season = c.season - 1
                     and p.pname = c.pname) then 'Returning'
        when exists (select 1 from earlier e where e.athleteId = c.athleteId
                     and e.teamId <> c.teamId and e.first_season < c.season)
          or exists (select 1 from portal_in t where t.teamId = c.teamId
                     and t.season = c.season and t.pname = c.pname) then 'Transfers'
        when exists (select 1 from recruits r where r.teamId = c.teamId and r.season = c.season
                     and r.athleteId = c.athleteId)
          or exists (select 1 from recruits r where r.teamId = c.teamId and r.season = c.season
                     and r.pname = c.pname)
          or coalesce((select first_season from first_listed f
                       where f.athleteId = c.athleteId), c.season) >= c.season
          then 'New to D1'
        else 'Other'
    end as player_group,
    100.0 * c.minutes / sum(c.minutes) over (partition by c.season, c.teamId) as minutes_pct
from cur c
where c.season >= $first_season
order by c.team, minutes_pct desc, player
"""

# Every ranked recruit who played for the school they committed to in the season right
# after their class year.
FRESHMEN_SQL = rf"""
select distinct on (r.id)
    r.year + 1 as season, s.team, r.name as player, r.stars, r.ranking, s.games,
    s.minutes * 1.0 / s.games as mpg,
    case when s.minutes >= $min_minutes then s.usage end as usage,
    case when s.minutes >= $min_minutes then s.offensiveRating end as ortg
from recruiting_players r
join pstats s
  on s.teamId = r.committedTo_id and s.season = r.year + 1
 and (s.athleteId = r.athleteId or s.pname = {CLEAN_NAME.format("r.name")})
where s.games > 0 and r.year + 1 >= $first_season
order by r.id, (s.athleteId = r.athleteId) desc nulls last
"""


def continuity_table(rosters):
    """One row per team and season: the share of minutes played by each group."""
    return (
        rosters.pivot_table(index=["season", "team"], columns="player_group",
                            values="minutes_pct", aggfunc="sum")
        .reindex(columns=list(GROUPS)).fillna(0.0).reset_index()
        .rename(columns=GROUPS)
    )


def benchmark_table(freshmen, current_season):
    """Average and middle-50% range by star rating, using completed seasons only."""
    done = freshmen[freshmen["season"] < current_season]
    rows = []
    for stars, tier in done.groupby("stars"):
        for metric in ("mpg", "usage", "ortg"):
            values = tier[metric].dropna()
            if len(values) < 20:  # too few players to call it a benchmark
                continue
            rows.append({"stars": int(stars), "metric": metric, "players": len(values),
                         "average": values.mean(), "p25": values.quantile(0.25),
                         "p75": values.quantile(0.75)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- all together

def build_tables(con):
    """Return ({file name: table}, facts about the export)."""
    params = {"first_season": FIRST_SEASON}
    result = compute(con)
    positions = con.execute(
        "select season, id as athleteId, position from d1_roster where position is not null").df()
    players, teams = player_table(result, positions), team_table(con, result)
    rosters = con.execute(ROSTER_SQL, params).df()
    freshmen = (con.execute(FRESHMEN_SQL, {**params, "min_minutes": FRESHMAN_MINUTES}).df()
                .sort_values(["season", "ranking", "player"]))
    current = int(teams["season"].max())

    # One file per season. Past seasons don't change, so the daily commit stays small.
    tables = {}
    by_season = {"players": players, "teams": teams, "rosters": rosters}
    for name, df in by_season.items():
        for season, part in df.groupby("season"):
            tables[f"{name}_{season}"] = part.reset_index(drop=True)
    tables["continuity"] = continuity_table(rosters)
    tables["freshmen"] = freshmen.reset_index(drop=True)
    tables["freshman_benchmark"] = benchmark_table(freshmen, current)

    # Game times are stored in UTC. Late games need Central time to get the right date.
    last_game = con.execute("select max(startDate) from d1_games_final").fetchall()[0][0]
    through = pd.Timestamp(last_game).tz_convert("America/Chicago").date().isoformat()
    meta = {"first_season": FIRST_SEASON, "current_season": current, "data_through": through,
            "yardstick": list(YARDSTICK), "freshman_minutes": FRESHMAN_MINUTES}
    return tables, meta


def check(tables, meta):
    """Stop before publishing if the numbers can't be right."""
    for name, df in tables.items():
        if df.empty:
            raise ValueError(f"{name} is empty")
        if any(c == "id" or c.endswith("Id") for c in df.columns):
            raise ValueError(f"{name} contains a raw ID column")
    totals = tables["continuity"][list(GROUPS.values())].sum(axis=1)
    if not totals.between(99.9, 100.1).all():
        raise ValueError("continuity shares do not add up to 100%")
    for name, df in tables.items():
        if name.startswith(("players_", "teams_")):
            scores = df["score"].dropna()
            if not scores.between(0, 99).all():
                raise ValueError(f"{name} has a Pulse Score outside 0-99")
        if name.startswith("teams_") and df["team"].duplicated().any():
            raise ValueError(f"{name} lists a team twice")
    last_full = tables[f"players_{meta['current_season'] - 1}"]
    if last_full["score"].notna().sum() < 100:
        raise ValueError("almost no players were graded last season")


def write(tables, meta, folder):
    folder.mkdir(exist_ok=True)
    paths = []
    for name, df in tables.items():
        path = folder / f"{name}.parquet"
        numbers = df.select_dtypes("float").columns
        df.astype({c: "float32" for c in numbers}).round({c: 1 for c in numbers}).to_parquet(
            path, index=False, compression="zstd")
        paths.append(path)
    print(f"wrote {len(paths)} tables, {sum(p.stat().st_size for p in paths) / 1e6:.1f} MB")
    path = folder / "meta.json"
    path.write_text(json.dumps(meta, indent=2) + "\n")
    return paths + [path]
