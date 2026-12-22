# Data files and definitions

Everything in [`data/`](../data) is a summary written by
[`scripts/export_dashboard.py`](../scripts/export_dashboard.py). Raw data is never published.

Seasons are named by the year they end, so `2027` is 2026-27.

| File | One row per | Columns |
|---|---|---|
| `continuity.csv` | season | share of minutes by group (`returning_pct`, `transfers_pct`, `freshmen_pct`, `other_pct`), `wins`, `losses` |
| `minutes_by_player.csv` | player and season | `player_group`, `minutes_pct` (share of team minutes) |
| `team_freshmen.csv` | Arkansas freshman | `stars`, `ranking`, `games`, `minutes`, `mpg`, `usage`, `ortg` |
| `freshman_benchmark.csv` | star rating and stat | `players`, `average`, `p25`, `p75` across Division I |
| `meta.json` | | team, seasons covered, date of the latest game |

## How players are grouped

The first rule that fits wins:

1. **Returning**: played for Arkansas the season before.
2. **Transfers**: has earlier Division I stats at another school, or is in the transfer portal
   data with Arkansas as the destination.
3. **Freshmen**: in Arkansas's most recent recruiting class.
4. **Other**: everyone else, mostly walk-ons.

## How the freshman benchmark works

It covers Division I freshmen from 2021-22 through the last completed season who played for the
school they committed to in the season right after their class year. They are grouped by star
rating, and each group gets an average and a middle-50% range. The season in progress is left out.

## Known limits

- The current season is partial, and early numbers swing a lot.
- Stats are not adjusted for strength of schedule.
- Usage rate and offensive rating need at least 100 minutes.
- The benchmark only includes recruits who played, so its averages run a little high.
- Some players are matched by name when the source has no shared ID.
