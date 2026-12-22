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
for the yardstick, team scores, on-paper scores or the leaderboard.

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
| Impact | PORPAG 35, win shares per 40 25, net rating 15, offensive win shares per 40 10, share of minutes 7.5, share of starts 7.5 |

- **Shot zones** (threes, rim, mid-range) are half accuracy and half volume. A zone counts only
  with at least 15 attempts that make up at least 10% of the player's shots. Otherwise its weight
  is shared by the rest of the pillar.
- **Net rating and win shares** have the team's overall strength taken out, so a role player on a
  great team doesn't get credit for the team.
- **Team shot defense** is the shooting the team allows, credited by the player's share of minutes.
  No player-level version exists in the data, so it has a small weight.

## On paper

Only information from before the season is used.

- **Returners** keep last season's grades.
- **Transfers** keep last season's grades, adjusted by what past moves between stronger and weaker
  conferences have usually done to a player's score.
- **Freshmen** get the average first-year grades of past recruits with the same star rating.
- **Everyone else** (junior college and international newcomers, players who sat out) has no
  on-paper score.

Returning players improve by a little over a point on average, so a gap of +1 is normal for them.
Height and class year are not used yet.

## Teams

A team's score averages its players by minutes and then converts that average to the same 0-100
scale using every team-season from 2020-21 to 2025-26. For the on-paper version, playing time is
estimated from last season's minutes, or from past recruits for freshmen. Minutes nobody is known
for go to a typical unrated player. The preseason average is then lined up with how past teams with
the same average turned out.

## How the settings were tuned

Every mix of pillar weights in steps of 5 (3,876 of them) was scored on 2021-22 to 2024-25, along
with different schedule adjustments. Two outside checks decided it: how high All-Americans rank,
and how well last season's player scores predict this season's team results. The choice was then
checked on 2025-26, which the search did not use.

| 2025-26 check | Before | After |
|---|---|---|
| First and second team All-Americans in the top 15 players (of 11) | 5 | 6 |
| All-Americans, including honorable mentions, in the top 50 (of 25) | 20 | 22 |
| Last season's player scores vs. this season's team results | 0.749 | 0.760 |
| Team scores (before converting to 0-100) vs. SRS | 0.911 | 0.927 |

The gains are real but modest, and many nearby weights did almost as well. A bigger schedule
adjustment ranked All-Americans higher still but made scores worse at predicting team results,
so 0.30 is a compromise. Giving extra credit for playing time, or pulling small samples harder,
did not help. All-America voters lean toward big programs, so that check isn't neutral.

## How well it works

Team ratings, awards and draft results are never inputs to a score.

- **Actual team scores** against schedule-adjusted scoring margin (SRS): correlation of 0.85 to
  0.92 in each season from 2021-22 to 2025-26.
- **On-paper team scores** against the final SRS: 0.65 to 0.77 in the same seasons. The conference
  adjustment and freshman averages were measured on those seasons, so a true preseason test
  would come out a little lower.
- **Players:** on-paper scores have a correlation of about 0.70 with actual scores for returners,
  0.61 for transfers, and 0.47 for freshmen.
- **NBA draft:** the typical drafted player was in the 98th percentile of that season's scores.

## Known limits

- The highest player scores since 2020-21 are in the low 90s. The top bands exist but almost
  nobody can average that high across every stat.
- Scoring efficiency has risen across the sport, and a fixed yardstick lets that show, so recent
  seasons grade slightly higher.
- Defense relies on box score and team numbers.
