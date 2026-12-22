"""Player stats explorer: everyone who has played in Division I, sortable and filterable."""

import streamlit as st

from common import load_table, minutes_played, partial_season_note, season_picker

BASIC = {"mpg": "Min", "ppg": "Pts", "rpg": "Reb", "apg": "Ast", "spg": "Stl", "bpg": "Blk",
         "topg": "TO", "fg_pct": "FG%", "three_pct": "3P%", "ft_pct": "FT%"}
ADVANCED = {"usage": "Usage", "ts": "TS%", "efg": "eFG%", "ortg": "Off. rating",
            "drtg": "Def. rating", "porpag": "PORPAG", "ast_pct": "Ast%", "tov_pct": "TO%",
            "orb_pct": "Off. reb%", "drb_pct": "Def. reb%"}

LEADER_MINUTES = 100  # national lists skip tiny samples; picking a team or a name shows everyone

st.title("Player stats")
one, two, three = st.columns(3)
season = season_picker(one)
players = load_table(f"players_{season}")
players = players[players["games"] > 0]
conferences = two.multiselect("Conference", sorted(players["conference"].unique()),
                              placeholder="All conferences")
pool = players[players["conference"].isin(conferences)] if conferences else players
teams = three.multiselect("Team", sorted(pool["team"].unique()), placeholder="All teams")

four, five, six = st.columns(3)
positions = four.multiselect("Position", ["Guard", "Forward", "Center"],
                             placeholder="All positions")
search = five.text_input("Player name", placeholder="Search")
minutes = six.slider("Minimum minutes per game", 0, 35, 0)

if teams:
    pool = pool[pool["team"].isin(teams)]
if positions:
    pool = pool[pool["position"].isin(positions)]
if search:
    pool = pool[pool["player"].str.contains(search.strip(), case=False, regex=False)]
pool = pool[pool["mpg"] >= minutes]
if not teams and not search:
    pool = pool[minutes_played(pool) >= LEADER_MINUTES]

view = st.segmented_control("Stats", ["Per game", "Advanced"], default="Per game")
columns = ADVANCED if view == "Advanced" else BASIC
sort = "porpag" if view == "Advanced" else "ppg"

if pool.empty:
    st.info("No players match those filters.")
else:
    st.dataframe(
        pool.sort_values(sort, ascending=False)[
            ["player", "team", "position", "games", "score", *columns]],
        hide_index=True, placeholder="n/a", height=560,
        column_config={
            "player": st.column_config.TextColumn("Player", pinned=True), "team": "Team",
            "position": "Position", "games": "Games",
            "score": st.column_config.NumberColumn("Pulse", format="%.0f"),
            **{c: st.column_config.NumberColumn(label, format="%.1f")
               for c, label in columns.items()},
        },
    )
st.caption(f"{len(pool):,} players. Pick a team or search a name to include players under "
           f"{LEADER_MINUTES} minutes. Click a column name to sort. "
           "PORPAG is points over a replacement player per adjusted game.")
partial_season_note(season)
