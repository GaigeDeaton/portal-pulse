"""Team stats explorer: every Division I team, sortable and filterable."""

import streamlit as st

from common import load_table, partial_season_note, season_picker

COLUMNS = {
    "team": "Team", "conference": "Conference", "wins": "W", "losses": "L", "score": "Pulse",
    "net": "Net rating", "ortg": "Off. rating", "drtg": "Def. rating", "srs": "SRS",
    "pace": "Pace", "ppg": "Points", "opp_ppg": "Opp. points", "efg": "eFG%",
    "opp_efg": "Opp. eFG%", "three_pct": "3P%", "three_rate": "3PA rate", "ft_pct": "FT%",
    "ft_rate": "FT rate", "orb_pct": "Off. reb%", "drb_pct": "Def. reb%",
    "tov_pct": "Turnover%", "opp_tov_pct": "Forced TO%",
}

st.title("Team stats")
left, middle, right = st.columns([1, 2, 2])
season = season_picker(left)
teams = load_table(f"teams_{season}")
conferences = middle.multiselect("Conference", sorted(teams["conference"].unique()),
                                 placeholder="All conferences")
picked = right.multiselect("Compare teams", sorted(teams["team"]), placeholder="All teams")
if conferences:
    teams = teams[teams["conference"].isin(conferences)]
if picked:
    teams = teams[teams["team"].isin(picked)]

if teams.empty:
    st.info("No teams match those filters.")
else:
    st.dataframe(
        teams[list(COLUMNS)].sort_values("net", ascending=False),
        hide_index=True, placeholder="n/a", height=620,
        column_config={
            "team": st.column_config.TextColumn("Team", pinned=True), "conference": "Conference",
            "wins": "W", "losses": "L",
            "score": st.column_config.NumberColumn("Pulse", format="%.0f"),
            **{c: st.column_config.NumberColumn(label, format="%.1f")
               for c, label in COLUMNS.items()
               if c not in ("team", "conference", "wins", "losses", "score")},
        },
    )
st.caption(f"{len(teams)} teams. Click a column name to sort. Ratings are points per 100 "
           "possessions. SRS is scoring margin adjusted for schedule. FT rate is free throws "
           "attempted per 100 field goal attempts.")
partial_season_note(season)
