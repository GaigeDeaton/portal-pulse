"""Pulse Score: grade every Division I player and team on one 0-100 scale.

The short version (docs/pulse-score.md has the full method):

1. Turn season totals into rates, so a bench player and a starter can be compared.
2. Adjust each stat for the strength of the schedule it came against.
3. Pull small samples toward average, so 160 hot minutes can't look like a full season.
4. Grade each stat 0-100 against players at the same position from 2020-21 to 2025-26.
   That yardstick is frozen: every season is graded against the same group.
5. Average the stat grades into five pillars, and the pillars into one player score.
6. Average the players by minutes into a team score.

Each score comes in two versions. "Actual" uses this season's stats. "On paper" uses only
what was known before the season. The gap is actual minus on paper.
"""

from statistics import NormalDist

import numpy as np
import pandas as pd

# ---------------------------------------------------------------- settings

YARDSTICK = (2021, 2026)  # completed seasons that every grade is measured against
MIN_MINUTES = 50          # players below this are not graded
REGULAR_MINUTES = 150     # the yardstick and team scores only use players above this
STEADY_MINUTES = 100      # how strongly small samples are pulled toward average
MIN_ZONE_ATTEMPTS = 15    # a shot zone counts only with this many attempts...
MIN_ZONE_SHARE = 0.10     # ...that also make up this share of the player's shots

# Percentile among position peers -> grade. The bands come from the school-style scale:
# 70-79 is average, 90 and up is rare, and 99 is close to unreachable.
GRADE_CURVE = [
    (0.0001, 35), (0.01, 50), (0.08, 60), (0.17, 65), (0.30, 70), (0.50, 75),
    (0.75, 80), (0.90, 85), (0.97, 90), (0.993, 94), (0.998, 97), (0.9995, 99),
]

BANDS = [(99, "GOAT"), (97, "Elite"), (94, "Dominant"), (90, "Great"), (85, "Good"),
         (80, "Above average"), (70, "Average"), (65, "Just below average"),
         (60, "Concerning"), (50, "Bad"), (0, "Awful")]

# Tuned on 2021-22 to 2024-25 and confirmed on 2025-26; see docs/pulse-score.md.
PILLAR_WEIGHTS = {"Scoring": 30, "Playmaking": 15, "Rebounding": 5, "Defense": 20, "Impact": 30}

# Weight of each stat inside its pillar. Steals and blocks depend on position (see below).
STAT_WEIGHTS = {
    "Scoring": {"ts": 12, "efg": 8, "ortg": 5, "three": 15, "rim": 15, "mid": 5,
                "ft_rate": 10, "ft_pct": 5, "self_created": 15, "usage": 5, "pts40": 5},
    "Playmaking": {"ast_pct": 40, "tov_pct": 25, "ast_usage": 20, "ast40": 15},
    "Rebounding": {"drb_pct": 40, "orb_pct": 35, "reb40": 15, "tip40": 10},
    # The 30/25/10 split of the last three is provisional.
    "Defense": {"stl40": None, "blk40": None, "pf40": 5, "drtg": 30, "dws40": 25, "team_def": 10},
    "Impact": {"porpag": 35, "ws40": 25, "net": 15, "ows40": 10, "min_share": 7.5,
               "start_rate": 7.5},
}
STEAL_BLOCK_WEIGHTS = {"Guard": (20, 10), "Forward": (15, 15), "Center": (10, 20)}

STATS = [s for stats in STAT_WEIGHTS.values() for s in stats]
ZONES = ["three", "rim", "mid"]
LOWER_IS_BETTER = {"tov_pct", "pf40", "drtg"}
# These describe role or style, not production, so a hard schedule doesn't change them.
NOT_SCHEDULE_ADJUSTED = {"min_share", "start_rate", "ft_pct", "self_created", "usage", "team_def"}
ROLE_STATS = {"min_share", "start_rate"}

POSITIONS = {"G": "Guard", "PG": "Guard", "SG": "Guard", "F": "Forward", "SF": "Forward",
             "PF": "Forward", "C": "Center"}


# ---------------------------------------------------------------- loading

PLAYERS_SQL = """
select p.season, p.teamId, p.team, p.conference, p.athleteId, p.name, p.position, r.height,
       p.games, p.starts, p.minutes, p.points, p.turnovers, p.fouls, p.assists, p.steals, p.blocks,
       p.offensiveRating as ortg, p.defensiveRating as drtg, p.netRating as net,
       p.PORPAG as porpag, p.usage, p.trueShootingPct * 100 as ts, p.effectiveFieldGoalPct as efg,
       p.fieldGoals_made as fgm, p.fieldGoals_attempted as fga,
       p.threePointFieldGoals_made as fg3m, p.threePointFieldGoals_attempted as fg3a,
       p.freeThrows_made as ftm, p.freeThrows_attempted as fta,
       p.rebounds_offensive as orb, p.rebounds_defensive as drb, p.rebounds_total as reb,
       p.winShares_offensive as ows, p.winShares_defensive as dws, p.winShares_totalPer40 as ws40,
       s.trackedShots as shots, s.assistedPct as assisted_pct,
       s.dunks_made + s.layups_made as rim_m, s.dunks_attempted + s.layups_attempted as rim_a,
       s.twoPointJumpers_made as mid_m, s.twoPointJumpers_attempted as mid_a,
       s.tipIns_attempted as tips, s.dunks_made + s.layups_made + s.tipIns_made
         + s.twoPointJumpers_made + s.threePointJumpers_made as tracked_makes,
       s.dunks_assisted + s.layups_assisted + s.twoPointJumpers_assisted
         + s.threePointJumpers_assisted as assisted_makes,
       t.totalMinutes as team_minutes, t.teamStats_fieldGoals_made as team_fgm,
       t.teamStats_rebounds_offensive as team_orb, t.teamStats_rebounds_defensive as team_drb,
       t.opponentStats_rebounds_offensive as opp_orb, t.opponentStats_rebounds_defensive as opp_drb,
       t.teamStats_rating - t.opponentStats_rating as team_net,
       t.opponentStats_fourFactors_effectiveFieldGoalPct as opp_efg,
       t.opponentStats_trueShooting as opp_ts
from d1_player_stats p
join d1_team_stats t on t.season = p.season and t.teamId = p.teamId
left join player_shooting s
  on s.season = p.season and s.teamId = p.teamId and s.athleteId = p.athleteId
left join (select distinct on (id, season) id, season, height from roster) r
  on r.id = p.athleteId and r.season = p.season
where p.minutes > 0
"""

# Average strength of the teams each team has played, using each opponent's latest Elo rating.
# Opponents outside Division I have no rating, so they count as a very weak team (1000).
SCHEDULE_SQL = """
with games_long as (
    select season, homeTeamId as teamId, awayTeamId as oppId from games where status = 'final'
    union all
    select season, awayTeamId, homeTeamId from games where status = 'final'
)
select g.season, g.teamId, avg(coalesce(e.elo, 1000)) as opp_elo
from games_long g
left join elo e on e.season = g.season and e.teamId = g.oppId
group by 1, 2
"""


def in_yardstick(df):
    return df["season"].between(*YARDSTICK)


def load_players(con):
    df = con.execute(PLAYERS_SQL).df()
    df = df.drop_duplicates(["season", "teamId", "athleteId"])
    schedule = con.execute(SCHEDULE_SQL).df()
    df = df.merge(schedule, on=["season", "teamId"], how="left")
    df["group"] = position_group(df)
    return df


def position_group(df):
    """Guard, Forward or Center. Players with no listed position go by the nearest height."""
    group = df["position"].map(POSITIONS)
    typical = df.assign(g=group)[in_yardstick(df)].groupby("g")["height"].median()
    distance = pd.DataFrame({g: (df["height"] - h).abs() for g, h in typical.items()})
    by_height = distance.fillna(0).idxmin(axis=1).where(df["height"].notna(), "Forward")
    return group.fillna(by_height)


# ---------------------------------------------------------------- step 1: rates

def add_rates(df):
    df = df.copy()
    per40 = 40 / df["minutes"]
    on_floor = (df["minutes"] / df["team_minutes"]).clip(upper=1)  # share of team game time

    df["pts40"] = df["points"] * per40
    df["ast40"] = df["assists"] * per40
    df["reb40"] = df["reb"] * per40
    df["stl40"] = df["steals"] * per40
    df["blk40"] = df["blocks"] * per40
    df["pf40"] = df["fouls"] * per40
    df["tip40"] = df["tips"] * per40
    df["ows40"] = df["ows"] * per40
    df["dws40"] = df["dws"] * per40

    # Share of available chances the player took while on the floor
    df["ast_pct"] = 100 * df["assists"] / (on_floor * df["team_fgm"] - df["fgm"]).clip(lower=1)
    df["orb_pct"] = 100 * df["orb"] / (on_floor * (df["team_orb"] + df["opp_drb"]))
    df["drb_pct"] = 100 * df["drb"] / (on_floor * (df["team_drb"] + df["opp_orb"]))
    used = df["fga"] + 0.44 * df["fta"] + df["turnovers"]
    df["tov_pct"] = 100 * df["turnovers"] / used.clip(lower=1)
    df["ast_usage"] = df["ast_pct"] / df["usage"].clip(lower=5)

    df["ft_rate"] = 100 * df["fta"] / df["fga"].clip(lower=1)
    makes = df["tracked_makes"].where(df["tracked_makes"] >= 5)
    df["self_created"] = 100 * (1 - df["assisted_makes"] / makes)

    df["min_share"] = 100 * on_floor
    df["start_rate"] = 100 * df["starts"] / df["games"]

    # Shot zones: accuracy (steadied for small samples) and attempts per 40 minutes
    df["three_m"], df["three_a"] = df["fg3m"], df["fg3a"]
    shots = df["shots"].where(df["shots"] > 0, df["fga"])
    for zone in ZONES:
        attempts = df[f"{zone}_a"].fillna(0)
        df[f"{zone}_acc"] = steady_pct(df, f"{zone}_m", f"{zone}_a", prior=25)
        df[f"{zone}_vol"] = attempts * per40
        df[f"{zone}_counts"] = (attempts >= MIN_ZONE_ATTEMPTS) & (
            attempts / shots.clip(lower=1) >= MIN_ZONE_SHARE)
    df["ft_pct"] = steady_pct(df, "ftm", "fta", prior=15)

    # Remove the part of net rating and win shares that comes from being on a strong team
    ref = df[in_yardstick(df) & (df["minutes"] >= REGULAR_MINUTES)]
    for stat in ("net", "ws40"):
        slope = np.polyfit(ref["team_net"], ref[stat], 1)[0]
        df[stat] = df[stat] - slope * (df["team_net"] - ref["team_net"].mean())

    # Team shooting defense, credited by how much of it the player was on the floor for
    good_defense = -(zscore(df, "opp_efg", ref) + zscore(df, "opp_ts", ref)) / 2
    df["team_def"] = good_defense * on_floor
    return df


def steady_pct(df, made, attempts, prior):
    """Shooting percentage with `prior` average attempts mixed in, so 3-for-4 isn't 75%."""
    m, a = df[made].fillna(0), df[attempts].fillna(0)
    ref = in_yardstick(df) & (df["minutes"] >= REGULAR_MINUTES)
    totals = pd.DataFrame({"m": m, "a": a, "group": df["group"]})[ref].groupby("group").sum()
    average = df["group"].map(totals["m"] / totals["a"])
    return 100 * (m + prior * average) / (a + prior)


def zscore(df, col, ref):
    return (df[col] - ref[col].mean()) / ref[col].std()


# ---------------------------------------------------------------- steps 2 to 4: grades

# How much one step (standard deviation) of schedule strength is worth, as a fraction of a
# stat's own standard deviation. Player rankings came out best with a bigger adjustment than
# team scores did, so each has its own. See the docs.
PLAYER_SCHEDULE = 0.30
TEAM_SCHEDULE = 0.20


def percentile_to_grade(pct):
    """Turn a percentile (0-1) into a grade by reading between the points of GRADE_CURVE."""
    return np.interp(pct, FINE_PCT, FINE_GRADE)


def _fine_curve():
    """Fill in GRADE_CURVE along a bell curve, so grades move smoothly between its points."""
    bell = NormalDist()
    curve_z = [bell.inv_cdf(p) for p, _ in GRADE_CURVE]
    z = np.linspace(curve_z[0], curve_z[-1], 2001)
    return [bell.cdf(v) for v in z], np.interp(z, curve_z, [g for _, g in GRADE_CURVE])


FINE_PCT, FINE_GRADE = _fine_curve()


def percentile_against(values, reference):
    """Where each value falls among the sorted reference values, from 0 to 1."""
    reference = np.sort(np.asarray(reference, dtype=float))
    below = np.searchsorted(reference, values, side="left")
    at_or_below = np.searchsorted(reference, values, side="right")
    return ((below + at_or_below) / 2 + 0.5) / (len(reference) + 1)


def grade_stat(df, stat, effect=PLAYER_SCHEDULE):
    """Grade one stat 0-100 against the yardstick, separately for each position group."""
    sign = -1 if stat in LOWER_IS_BETTER else 1
    base = stat.split("_acc")[0].split("_vol")[0]
    out = pd.Series(np.nan, index=df.index)
    for _, g in df.groupby("group"):
        ref = g[in_yardstick(g) & (g["minutes"] >= REGULAR_MINUTES)]
        value = sign * g[stat].astype(float)
        mean, spread = value[ref.index].mean(), value[ref.index].std()
        if stat not in NOT_SCHEDULE_ADJUSTED:
            value = value + effect * spread * g["schedule"]
        if stat not in ROLE_STATS and base not in ZONES:
            value = mean + (value - mean) * g["minutes"] / (g["minutes"] + STEADY_MINUTES)
        known = value.notna()
        pct = percentile_against(value[known], value[ref.index].dropna())
        out[value.index[known]] = percentile_to_grade(pct)
    return out


def stat_weights(pillar, group):
    weights = dict(STAT_WEIGHTS[pillar])
    if pillar == "Defense":
        weights["stl40"], weights["blk40"] = STEAL_BLOCK_WEIGHTS[group]
    return weights


def grade_players(df, effect=PLAYER_SCHEDULE):
    """Add a grade for every stat, every pillar, and the overall score."""
    df = df[df["minutes"] >= MIN_MINUTES].copy()
    ref = df[in_yardstick(df) & (df["minutes"] >= REGULAR_MINUTES)]
    df["schedule"] = zscore(df, "opp_elo", ref).clip(-2, 2)

    for stat in STATS:
        if stat in ZONES:  # half accuracy, half volume, and only if the zone counts
            both = (grade_stat(df, f"{stat}_acc", effect) + grade_stat(df, f"{stat}_vol", effect))
            df[f"g_{stat}"] = (both / 2).where(df[f"{stat}_counts"])
        else:
            df[f"g_{stat}"] = grade_stat(df, stat, effect)
    return add_scores(df)


def add_scores(df):
    """Weighted averages. A stat with no grade hands its weight to the rest of its pillar."""
    df = df.copy()
    for pillar in PILLAR_WEIGHTS:
        df[pillar] = np.nan
        for group, g in df.groupby("group"):
            weights = pd.Series(stat_weights(pillar, group), dtype=float)
            grades = g[[f"g_{s}" for s in weights.index]].to_numpy(float)
            present = ~np.isnan(grades)
            total = np.where(present, grades, 0) @ weights.to_numpy()
            df.loc[g.index, pillar] = total / (present @ weights.to_numpy())
    weights = pd.Series(PILLAR_WEIGHTS)
    df["score"] = df[list(PILLAR_WEIGHTS)] @ weights / weights.sum()
    return df


# ---------------------------------------------------------------- on paper

GRADES = [f"g_{s}" for s in STATS] + list(PILLAR_WEIGHTS) + ["score"]
CLEAN_NAME = r"regexp_replace(lower(trim({})), ' (jr\.?|sr\.?|ii|iii|iv)$', '')"

# Each season's roster, with the player's recruiting stars if they are in that team's classes
# from the last two years. Preseason information only.
ROSTER_SQL = rf"""
with ros as (
    select distinct on (id, season) season, teamId, team, conference, id as athleteId, name
    from d1_roster
    union
    select distinct on (athleteId, season) season, teamId, team, conference, athleteId, name
    from d1_player_stats p
    where not exists (select 1 from d1_roster r where r.id = p.athleteId and r.season = p.season)
)
select ros.*, c.stars, c.class_rank, c.season - 1 - c.year as years_since_class
from (select *, {CLEAN_NAME.format("name")} as pname from ros) ros
left join lateral (
    select stars, ranking as class_rank, year, ros.season as season from recruiting_players k
    where k.committedTo_id = ros.teamId and k.year between ros.season - 2 and ros.season - 1
      and (k.athleteId = ros.athleteId or {CLEAN_NAME.format("k.name")} = ros.pname)
    order by k.year desc limit 1
) c on true
"""


def conference_strength(con):
    """How strong each conference's current members were the season before, by average Elo."""
    return con.execute("""
        select t.season, t.conference, avg(e.elo) as conf_elo
        from d1_team_stats t join elo e on e.teamId = t.teamId and e.season = t.season - 1
        group by 1, 2
    """).df()


# Each player's national recruiting rank, best one if they are listed twice
RECRUITS_SQL = """
select athleteId, min(ranking) as recruit_rank from recruiting_players
where athleteId is not null group by 1
"""

# What the preseason models look at. Each one earned its place by improving predictions of
# later seasons; year in school and height were tested too and added nothing.
BEFORE_SEASON = [*PILLAR_WEIGHTS, "noise", "score_noise", "min_share", "start_rate",
                 "two_ago", "has_two_ago", "moved", "conf_change", "conf_elo", "rank_log"]
BEFORE_COLLEGE = ["stars", "rank_log", "conf_elo"]


def on_paper(con, graded, raw, seasons_for=None):
    """What each player's grades should look like, using only what was known before the season.

    Returners and transfers  predicted from last season's pillars and minutes, the season before
                             that, recruiting rank, and the strength of the old and new conference
    Freshmen                 predicted from recruiting stars and rank, and conference strength
                             (also used for second-year recruits who barely played as freshmen)

    The predictions for a past season are learned from the other seasons, never from itself.
    `seasons_for(season)` can change which seasons are used.
    """
    seasons_for = seasons_for or other_seasons
    roster = con.execute(ROSTER_SQL).df().drop_duplicates(["season", "athleteId"])
    strength = conference_strength(con)
    roster = roster.merge(strength, on=["season", "conference"], how="left")
    roster = roster.merge(con.execute(RECRUITS_SQL).df(), on="athleteId", how="left")

    # Last season's grades, from the school where the player logged the most minutes
    last = (graded.sort_values("minutes").drop_duplicates(["season", "athleteId"], keep="last")
            [["season", "athleteId", "teamId", "team", "conference", "minutes", "min_share",
              "start_rate", *GRADES]])
    two_ago = last[["season", "athleteId", "score"]].rename(columns={"score": "two_ago"})
    two_ago["season"] += 2
    old_conf = strength.rename(columns={"conf_elo": "old_elo"}).assign(
        season=lambda d: d["season"] - 1)
    last = last.merge(old_conf, on=["season", "conference"], how="left")
    last = last.assign(season=last["season"] + 1).drop(columns="conference")
    paper = roster.merge(last, on=["season", "athleteId"], how="left", suffixes=("", "_old"))
    paper = paper.merge(two_ago, on=["season", "athleteId"], how="left")

    has_last = paper["score"].notna()
    moved = has_last & (paper["teamId"] != paper["teamId_old"])
    fresh = ~has_last & paper["stars"].notna()
    first_year = fresh & (paper["years_since_class"] == 0)
    paper["path"] = np.select(
        [has_last & ~moved, moved, first_year, fresh],
        ["Returner", "Transfer", "Freshman", "Recruit who barely played"], "No track record")

    average_conf = strength["conf_elo"].mean()
    paper["conf_change"] = (paper["conf_elo"] - paper["old_elo"]).where(moved, 0).fillna(0)
    paper["conf_elo"] = paper["conf_elo"].fillna(average_conf)
    paper["moved"] = moved.astype(float)
    paper["noise"] = 100 / (paper["minutes"] + 100)  # bigger for smaller samples
    paper["score_noise"] = paper["score"] * paper["noise"]
    paper["has_two_ago"] = paper["two_ago"].notna().astype(float)
    paper["two_ago"] = paper["two_ago"].fillna(paper["score"])
    rank = paper["class_rank"].fillna(paper["recruit_rank"])
    paper["rank_log"] = np.log(rank.clip(1, 1000)).fillna(np.log(1000))

    # What actually happened, for the models to learn from
    keys = ["season", "athleteId", "teamId"]
    pillars = list(PILLAR_WEIGHTS)
    now = regulars(graded)[[*keys, *GRADES]].rename(columns={g: f"{g}_now" for g in GRADES})
    played = raw[[*keys, "min_share"]].rename(columns={"min_share": "min_share_now"})
    paper = paper.merge(now, on=keys, how="left").merge(played, on=keys, how="left")
    paper["min_share_now"] = paper["min_share_now"].fillna(0)  # on the roster but never played

    result = paper.copy()
    for season in paper["season"].unique():
        this, past = paper["season"] == season, paper["season"].isin(seasons_for(season))
        for group, learn_from, inputs in ((has_last, has_last, BEFORE_SEASON),
                                          (fresh, first_year, BEFORE_COLLEGE)):
            rows, known = this & group, past & learn_from
            graded_now = known & paper["score_now"].notna()
            if not rows.any() or graded_now.sum() < 50:
                continue
            guess = predict(paper[graded_now], paper[rows], inputs, [f"{p}_now" for p in pillars])
            minutes = predict(paper[known], paper[rows], inputs, ["min_share_now"])
            result.loc[rows, "min_share"] = minutes[:, 0].clip(0, 100)
            for i, pillar in enumerate(pillars):
                result.loc[rows, pillar] = guess[:, i].clip(0, 99)
                # Each stat starts from last season's grade, or from the average freshman with
                # as many stars, and moves by as much as its pillar did
                for grade in (f"g_{s}" for s in STAT_WEIGHTS[pillar]):
                    if group is fresh:
                        typical = paper[graded_now].groupby("stars")[[f"{grade}_now",
                                                                      f"{pillar}_now"]].mean()
                        start = paper.loc[rows, "stars"].map(typical[f"{grade}_now"])
                        before = paper.loc[rows, "stars"].map(typical[f"{pillar}_now"])
                    else:
                        start, before = paper.loc[rows, grade], paper.loc[rows, pillar]
                    result.loc[rows, grade] = (start + guess[:, i] - before).clip(0, 99)
    has_guess = result["path"] != "No track record"
    weights = pd.Series(PILLAR_WEIGHTS)
    result.loc[has_guess, "score"] = (result.loc[has_guess, pillars] @ weights) / weights.sum()
    return result.drop(columns=[c for c in result if c.endswith("_now")])


def other_seasons(season):
    """Every season in the yardstick with a season before it, except the one being predicted."""
    return [s for s in range(YARDSTICK[0] + 1, YARDSTICK[1] + 1) if s != season]


def predict(past, rows, inputs, targets):
    """Linear regression with a light penalty, so inputs that barely matter stay near zero."""
    x, new = past[inputs].to_numpy(float), rows[inputs].to_numpy(float)
    center, spread = x.mean(axis=0), x.std(axis=0)
    spread[spread == 0] = 1
    x, new = (x - center) / spread, (new - center) / spread
    y = past[targets].to_numpy(float)
    slopes = np.linalg.solve(x.T @ x + 5 * np.eye(len(inputs)), x.T @ (y - y.mean(axis=0)))
    return y.mean(axis=0) + new @ slopes


# ---------------------------------------------------------------- teams

PARTS = [*PILLAR_WEIGHTS, "score"]


def roll_up(players, weight):
    """Weighted average of player scores and pillars for each team and season."""
    w = players[weight]
    sums = players[PARTS].mul(w, axis=0).groupby([players["season"], players["teamId"]]).sum()
    return sums.div(w.groupby([players["season"], players["teamId"]]).sum(), axis=0)


def paper_roll_up(paper, fill):
    """Preseason roll-up, weighted by expected playing time.

    A team has 500% of minutes to hand out (five spots). If known players don't cover it, the
    rest goes to `fill`, the typical grades of players nobody had a read on. If they cover more,
    everyone is scaled back.
    """
    known = paper.dropna(subset=["score", "min_share"])
    keys = [known["season"], known["teamId"]]
    share = known["min_share"].groupby(keys).sum()
    sums = known[PARTS].mul(known["min_share"], axis=0).groupby(keys).sum()
    short = (500 - share).clip(lower=0)
    filled = sums + pd.DataFrame({p: short * fill[p] for p in PARTS})
    return filled.div(share + short, axis=0)


def score_teams(graded, paper):
    actual = roll_up(graded, "minutes")
    unknown = paper.loc[paper["path"] == "No track record", ["season", "athleteId"]]
    fill = unknown.merge(graded[in_yardstick(graded)], on=["season", "athleteId"])[PARTS].mean()
    before = paper_roll_up(paper, fill)

    # A preseason average runs flatter than a real one, so line it up with how past teams
    # with the same preseason average turned out. Then both versions use the same yardstick.
    past = actual.join(before, rsuffix="_paper").dropna()
    past = past[past.index.get_level_values("season") <= YARDSTICK[1]]
    out = pd.DataFrame(index=actual.index.union(before.index))
    for part in PARTS:
        reference = actual.loc[actual.index.get_level_values("season") <= YARDSTICK[1], part]
        fit = np.polyfit(past[f"{part}_paper"], past[part], 1) if len(past) > 50 else (1.0, 0.0)
        lined_up = np.polyval(fit, before[part])
        for name, index, values in ((part, actual.index, actual[part]),
                                    (f"{part}_paper", before.index, lined_up)):
            grades = percentile_to_grade(percentile_against(values, reference))
            out[name] = pd.Series(grades, index=index)
    return out.reset_index()


# ---------------------------------------------------------------- all together

def compute(con):
    """Everything the export needs: player grades (actual and on paper) and team scores."""
    raw = add_rates(load_players(con))
    graded = grade_players(raw)
    paper = on_paper(con, graded, raw)
    # Part-timers get grades of their own, but those are too noisy to build team scores on
    for_teams = grade_players(raw, TEAM_SCHEDULE)
    teams = score_teams(regulars(for_teams), on_paper(con, for_teams, raw))
    return {"raw": raw, "players": graded, "paper": paper, "teams": teams}


def regulars(graded):
    return graded[graded["minutes"] >= REGULAR_MINUTES]
