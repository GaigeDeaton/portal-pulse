# Data files and definitions

Everything in [`data/`](../data) is a summary written by
[`scripts/export_dashboard.py`](../scripts/export_dashboard.py). Raw data is never published.

Seasons are named by the year they end, so `2027` is 2026-27. Files are Parquet, which pandas opens
with `pd.read_parquet`.

| File | One row per | What's in it |
|---|---|---|
| `teams_<season>` | team | record, ratings, shooting and rebounding rates, Pulse Score, pillars, on-paper versions |
| `players_<season>` | player on a roster, including those who haven't played | per-game and advanced stats, Pulse Score, pillars and stat grades, on-paper versions |
| `rosters_<season>` | player | how the player got to the team, and share of team minutes |
| `continuity` | team and season | share of minutes by group |
| `freshmen` | ranked freshman | stars, national rank, minutes, usage, offensive rating |
| `freshman_benchmark` | star rating and stat | average and middle-50% range across Division I |
| `meta.json` | | current season and date of the latest game |

A column ending in `_paper` is the preseason version of that grade. Columns starting with `g_` are
the stat grades inside each pillar. The [Pulse Score method](pulse-score.md) explains them.

## Roster groups

The first rule that fits wins:

1. **Returning**: played for the team the season before.
2. **Transfers**: has earlier Division I stats at another school, or is in the transfer portal
   data with this team as the destination.
3. **New to D1**: first season on a Division I roster in the data. Mostly freshmen, plus junior
   college and international newcomers.
4. **Other**: everyone else, mostly players who sat out the season before.

## How the freshman benchmark works

It covers Division I freshmen from 2021-22 through the last completed season who played for the
school they committed to in the season right after their class year. They are grouped by star
rating, and each group gets an average and a middle-50% range. The season in progress is left out.

## Known limits

- The current season is partial, and early numbers swing a lot.
- The stats pages show unadjusted numbers. Only the Pulse Score adjusts for schedule.
- On the freshman page, usage rate and offensive rating need at least 100 minutes.
- The benchmark only includes recruits who played, so its averages run a little high.
- Some players are matched by name when the source has no shared ID.
