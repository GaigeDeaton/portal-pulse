"""Player Pulse Score: one player's card, then the national leaderboard."""

import streamlit as st

from cards import headline, pillar_chart, stat_chart
from common import (
    MIN_MINUTES,
    PILLARS,
    REGULAR_MINUTES,
    band,
    load_table,
    minutes_played,
    partial_season_note,
    season_label,
    season_picker,
    team_picker,
)

st.title("Player Pulse Score")
st.markdown("Every player is graded against others at the same position. The score "
            "measures production this season, not reputation or pro potential.")

first, second, third = st.columns(3)
season = season_picker(first)
players = load_table(f"players_{season}")
graded = players.dropna(subset=["score"]).reset_index(drop=True)

if graded.empty:
    st.info(f"Nobody has played the {MIN_MINUTES} minutes a grade needs in "
            f"{season_label(season)} yet.")
    st.stop()

team = team_picker(graded["team"].unique(), second, key="player_team")
roster = graded[graded["team"] == team].sort_values("score", ascending=False)
name = third.selectbox("Player", roster["player"])
row = roster[roster["player"] == name].iloc[0]

st.header(name)
st.markdown(f"{row['position']}, {team} ({row['conference']}). Graded against "
            f"{row['position'].lower()}s.")
headline(row)
if row["score_paper"] != row["score_paper"]:
    st.caption("No on-paper score: this player had no graded season last year and no "
               "recruiting star rating.")
partial_season_note(season)
if minutes_played(row) < REGULAR_MINUTES:
    st.caption(f"Small sample: about {minutes_played(row):.0f} minutes so far. Treat this score as "
               "rough.")

st.subheader("Five pillars")
pillar_chart(row, key="player_pillars")
st.subheader("Inside each pillar")
for tab, pillar in zip(st.tabs(list(PILLARS)), PILLARS, strict=True):
    with tab:
        stat_chart(row, pillar, key=f"stats_{pillar}")

st.header(f"Leaderboard, {season_label(season)}")
left, middle, right = st.columns(3)
sort_by = left.selectbox("Rank by", ["Pulse Score", "On paper", "The gap", *PILLARS])
positions = middle.multiselect("Position", ["Guard", "Forward", "Center"],
                               placeholder="All positions")
conferences = right.multiselect("Conference", sorted(graded["conference"].unique()),
                                placeholder="All conferences")
regulars = graded[minutes_played(graded) >= REGULAR_MINUTES]
board = regulars.assign(gap=regulars["score"].round() - regulars["score_paper"].round(),
                      band=regulars["score"].map(lambda v: band(v)[0]))
if positions:
    board = board[board["position"].isin(positions)]
if conferences:
    board = board[board["conference"].isin(conferences)]
column = {"Pulse Score": "score", "On paper": "score_paper", "The gap": "gap"}.get(sort_by, sort_by)
board = board.dropna(subset=[column]).sort_values(column, ascending=False)
st.dataframe(
    board[["player", "team", "position", "score", "band", "score_paper", "gap", *PILLARS]],
    hide_index=True, placeholder="n/a", height=460,
    column_config={
        "player": "Player", "team": "Team", "position": "Position",
        "score": st.column_config.ProgressColumn("Actual", format="%.0f", min_value=0,
                                                 max_value=100),
        "band": "Band",
        "score_paper": st.column_config.NumberColumn("On paper", format="%.0f"),
        "gap": st.column_config.NumberColumn("Gap", format="%+d"),
        **{p: st.column_config.NumberColumn(p, format="%.0f") for p in PILLARS},
    },
)
st.caption(f"Players with at least {REGULAR_MINUTES} minutes.")
