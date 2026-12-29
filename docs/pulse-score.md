# Pulse Score method

The code is [`scripts/pulse_score.py`](../scripts/pulse_score.py). Every number below is a setting
near the top of that file.

## The steps

1. **Rates.** Season totals become per-40-minute numbers and shares of available chances.
2. **Schedule.** Each team's schedule strength is the average Elo rating of its opponents, using
   their latest rating. Opponents outside Division I count as 1000, a very weak team. A schedule
   one standard deviation tougher than normal lifts each stat by 0.30 of that stat's standard
   deviation for player scores and 0.20 for team scores, and the adjustment stops at two.
3. **Small samples.** Each stat is pulled toward the position average, as if the player had 100
   extra average minutes. Shooting percentages get 25 extra average attempts (15 for free throws).
4. **Grades.** Each stat becomes a percentile among players at the same position (guard, forward,
   center) who played 150 or more minutes from 2020-21 to 2025-26, and then a grade.
   Players with no listed position go in the group whose typical height is closest.
5. **Pillars and score.** Weighted averages, nothing else.

**Minutes.** A player gets a score at 50 minutes. Below that, scores say almost nothing about how
the player does next: their correlation with next season's score is 0.17, against about 0.4 from 50 to
150 minutes and 0.69 above 600. Scores under 150 minutes are marked as rough. They aren't used
for the yardstick, team scores or the leaderboard.

| Percentile | 1st | 8th | 17th | 30th | 50th | 75th | 90th | 97th | 99.3rd | 99.8th | 99.95th |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Grade | 50 | 60 | 65 | 70 | 75 | 80 | 85 | 90 | 94 | 97 | 99 |

## Weights

**Pillars:** Scoring 30, Playmaking 15, Rebounding 5, Defense 20, Impact 30. See
[how they were tuned](#how-the-settings-were-tuned).

| Pillar | Stats and weights |
|---|---|
| Scoring | true shooting 12, effective FG% 8, offensive rating 5, threes 15, rim 15, mid-range 5, free throw rate 10, free throw % 5, self-created shots 15, usage 5, points per 40 5 |
| Playmaking | assist rate 40, turnover rate 25, assists vs. usage 20, assists per 40 15 |
| Rebounding | defensive rebound rate 40, offensive rebound rate 35, rebounds per 40 15, tip-ins per 40 10 |
| Defense | steals and blocks per 40 (guards 20/10, forwards 15/15, centers 10/20), fouls per 40 5, defensive rating 30, defensive win shares per 40 25, team shot defense 10 |
| Impact | PORPAG 55, offensive win shares per 40 15, win shares per 40 10, net rating 5, share of minutes 7.5, share of starts 7.5 |

- **Shot zones** (threes, rim, mid-range) are half accuracy and half volume. A zone counts only
  with at least 15 attempts that make up at least 10% of the player's shots. Otherwise its weight
  is shared by the rest of the pillar.
- **Net rating and win shares** have the team's overall strength taken out, so a role player on a
  great team doesn't get credit for the team.
- **Team shot defense** is the shooting the team allows, credited by the player's share of minutes.
  No player-level version exists in the data, so it has a small weight.

## On paper

Only information from before the season is used.

- **Returners and transfers** are predicted from last season's pillars and minutes, their score
  the season before that, their recruiting rank, and the strength of their old and new
  conferences. A small sample last season counts for less.
- **Freshmen** are predicted from their recruiting stars and rank and the strength of their
  conference. Second-year players who barely played as freshmen are treated the same way.
- **Everyone else** (junior college and international newcomers, players who sat out) has no
  on-paper score.

These are linear regressions, one for each pillar and one for playing time. The overall score is
the usual weighted average of the pillars. A past season's predictions are learned from the other
finished seasons, never from itself. This season's are learned from all of them. Predictions sit
closer to average than real results do, so stars tend to beat their on-paper score and very low
scorers tend to miss it.

Year in school and height were tested and didn't help. This test on 2022-23 to 2025-26 used only
seasons before the one being predicted:

| Correlation with the actual result | Old version | Current version |
|---|---|---|
| Returners' scores | 0.71 | 0.76 |
| Transfers' scores | 0.62 | 0.68 |
| Freshmen's scores | 0.49 | 0.57 |
| Team scores vs. final SRS | 0.73 | 0.75 |

The old version kept last season's grades for returners, adjusted them for conference for
transfers, and gave freshmen the average for their star rating. It learned from every season,
including the one being predicted, so the comparison slightly favors it. A small part of the gain
(0.01 to 0.03) comes from the Impact weights changing at the same time.

## Teams

A team's score averages its players by minutes and then converts that average to the same 0-100
scale using every team-season from 2020-21 to 2025-26. For the on-paper version, playing time is
predicted along with the pillars. Minutes nobody is known
for go to a typical unrated player. The preseason average is then lined up with how past teams with
the same average turned out.

## How the settings were tuned

Every mix of pillar weights in steps of 5 (3,876 of them) was scored on 2021-22 to 2024-25, along
with different schedule adjustments. Two outside checks decided it: how high All-Americans rank,
and how well last season's player scores predict this season's team results. The choice was then
checked on 2025-26, which the search did not use.

The stat weights inside each pillar were tested next. Only the Impact pillar had a mix that
clearly beat the original, by leaning more on PORPAG. It did better in all four tuning seasons and
in 2025-26, so it was adopted. The other pillars kept their original weights.

| 2025-26 check | Before | New pillar weights | New Impact weights too |
|---|---|---|---|
| First and second team All-Americans in the top 15 players (of 11) | 5 | 6 | 7 |
| All-Americans, including honorable mentions, in the top 50 (of 25) | 20 | 22 | 22 |
| Last season's player scores vs. this season's team results | 0.749 | 0.760 | 0.765 |
| Team scores (before converting to 0-100) vs. SRS | 0.911 | 0.927 | 0.936 |

The gains are real but modest, and many nearby weights did almost as well. A bigger schedule
adjustment ranked All-Americans higher still but made scores worse at predicting team results,
so 0.30 is a compromise. Giving extra credit for playing time, or pulling small samples harder,
did not help. Neither did on-court impact (how the team does with a player on the floor, adjusted
for the other nine), measured from play-by-play: it added no more than knowing how good the team
is. All-America voters lean toward big programs, so that check isn't neutral.

## How well it works

Team ratings, awards and draft results are never inputs to a score.

- **Actual team scores** against schedule-adjusted scoring margin (SRS): correlation of 0.88 to
  0.93 in each season from 2021-22 to 2025-26.
- **On-paper scores** are tested in the [On paper](#on-paper) section.
- **NBA draft:** the typical drafted player was in the 98th percentile of that season's scores.

## Known limits

- The highest player scores since 2020-21 are in the low 90s. The top bands exist but almost
  nobody can average that high across every stat.
- Scoring efficiency has risen across the sport, and a fixed yardstick lets that show, so recent
  seasons grade slightly higher.
- Defense relies on box score and team numbers.
