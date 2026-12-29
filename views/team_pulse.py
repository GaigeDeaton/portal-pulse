"""Team Pulse Score: national rankings, then one team's card."""

import streamlit as st

from cards import headline, pillar_chart
from common import (
    MIN_MINUTES,
    REGULAR_MINUTES,
    band,
    load_table,
    partial_season_note,
    season_label,
    season_picker,
    show_gap,
    team_picker,
)

st.title("Team Pulse Score")
st.markdown("Every Division I team on one 0-100 scale. **Actual** is how the roster has played "
            "this season. **On paper** is what it looked like before the season.")

left, right = st.columns([1, 2])
season = season_picker(left)
teams = load_table(f"teams_{season}").reset_index(drop=True)
teams["rank"] = teams["score"].rank(ascending=False, method="min")
conferences = right.multiselect("Conference", sorted(teams["conference"].unique()),
                                placeholder="All conferences")
shown = teams[teams["conference"].isin(conferences)] if conferences else teams

table = shown.assign(
    record=shown["wins"].astype(str) + "-" + shown["losses"].astype(str),
    band=shown["score"].map(lambda v: band(v)[0]),
    gap=shown["score"].round() - shown["score_paper"].round(),
)
st.dataframe(
    table[["rank", "team", "conference", "record", "score", "band", "score_paper", "gap"]],
    hide_index=True, placeholder="n/a", height=420,
    column_config={
        "rank": st.column_config.NumberColumn("Rank", format="%d", width="small"),
        "team": "Team", "conference": "Conference", "record": "Record",
        "score": st.column_config.ProgressColumn("Actual", format="%.0f", min_value=0,
                                                 max_value=100),
        "band": "Band",
        "score_paper": st.column_config.NumberColumn("On paper", format="%.0f"),
        "gap": st.column_config.NumberColumn("Gap", format="%+d"),
    },
)
partial_season_note(season)

st.header("Team card")
team = team_picker(teams["team"], key="team_card")
row = teams[teams["team"] == team].iloc[0]
rank = "" if row["rank"] != row["rank"] else f", No. {row['rank']:.0f} nationally"
st.markdown(f"**{team}** ({row['conference']}), {season_label(season)}: "
            f"{row['wins']}-{row['losses']}{rank}")
headline(row)
pillar_chart(row, key="team_pillars")

st.subheader("The players behind it")
roster = load_table(f"players_{season}")
# Shorter labels so they fit the column
roster["path"] = roster["path"].replace({"No track record": "Unrated",
                                          "Recruit who barely played": "Recruit"})
roster = roster[roster["team"] == team].sort_values(["mpg", "player"], ascending=[False, True])
st.dataframe(
    roster.assign(gap=[show_gap(a, p) for a, p in zip(roster["score"], roster["score_paper"],
                                                      strict=True)])[
        ["player", "position", "path", "games", "mpg", "score", "score_paper", "gap"]],
    hide_index=True, placeholder="n/a", height="content",
    column_config={
        "player": "Player", "position": "Position", "path": "Came in as",
        "games": "Games",
        "mpg": st.column_config.NumberColumn("Min/game", format="%.1f"),
        "score": st.column_config.NumberColumn("Actual", format="%.0f"),
        "score_paper": st.column_config.NumberColumn("On paper", format="%.0f"),
        "gap": "Gap",
    },
)
st.caption("The full roster, including players who haven't appeared. Players need "
           f"{MIN_MINUTES} minutes for an actual Pulse Score, and scores under {REGULAR_MINUTES} "
           "minutes are rough. Players with no Division I history or "
           "recruiting rating have no on-paper score.")
