"""How the Pulse Score works, in plain language. The full method is in docs/pulse-score.md."""

import pandas as pd
import streamlit as st

from common import BANDS, PILLARS, load_meta, season_label

first, last = load_meta()["yardstick"]

st.title("How the Pulse Score works")
st.markdown(f"""
**One scale for everyone.** Every player is graded 0 to 100 against others at the same position,
and every team against every other team. The yardstick is all of Division I from
{season_label(first)} through {season_label(last)}, and it never moves. An 85 this season means
the same thing as an 85 in 2022.

**Two versions of each score.**
- **Actual** is how the player or team has performed this season.
- **On paper** uses only what was known before the season. For returners and transfers, that's
  their last two seasons, recruiting rank and any change in conference. For freshmen, it's their
  recruiting stars and rank and the conference they joined.
- **The gap** is actual minus on paper.
""")

st.subheader("What goes into a player's score")
st.table(pd.DataFrame([{"Pillar": p, "Weight": f"{w}%", "Stats": ", ".join(stats.values())}
                       for p, (w, stats) in PILLARS.items()]).set_index("Pillar"))
st.markdown("""
The pillar weights were tuned on past seasons, using All-America teams and team results. Stats are
adjusted for strength of schedule, and small samples are pulled toward average. A shot zone counts
only if the player uses it, so a center who never shoots threes isn't marked down for it.

**Teams** are the average of their players, weighted by minutes, then placed on the same scale
using every team since 2020-21.
""")

st.subheader("What the numbers mean")
tops = [100] + [low for low, _, _ in BANDS]
st.dataframe(
    pd.DataFrame([{"Score": "99" if low == 99 else f"{low} to {top - 1}", "Band": name}
                  for (low, name, _), top in zip(BANDS, tops, strict=False)]),
    hide_index=True, width=360, height=425,
)
st.markdown("""
A player's score averages many grades, so it is hard to be great at everything. In the seasons
since 2020-21, only a handful of players have reached 90.

**Known limits.** The score doesn't use play-by-play, so defense leans on box score and team
numbers. Injuries, matchups and coaching are not in the score. Early-season
scores move quickly.

[Read the full method and the code](https://github.com/gaigedeaton/portal-pulse/blob/main/docs/pulse-score.md)
""")
