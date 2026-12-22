"""Roster Lab: who plays the minutes? Returners, transfers and newcomers, season by season."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from common import (
    AMBER,
    CHART_CONFIG,
    CHART_LAYOUT,
    GRID,
    MINT,
    MINT_WHITE,
    NAVY,
    SLATE,
    load_meta,
    load_table,
    season_label,
    team_picker,
)

# Each group keeps the same color everywhere
GROUPS = {"Returning": ("returning_pct", MINT), "Transfers": ("transfers_pct", AMBER),
          "New to D1": ("new_pct", MINT_WHITE), "Other": ("other_pct", SLATE)}

st.title("Roster continuity")
st.markdown("How much of each season's minutes went to players who were already there, "
            "transfers, and newcomers to Division I.")

current = load_meta()["current_season"]
everyone = load_table("continuity")
team = team_picker(everyone["team"].unique(), key="continuity_team")
cont = everyone[everyone["team"] == team].sort_values("season")
records = pd.concat([load_table(f"teams_{s}") for s in cont["season"]])
cont = cont.merge(records[["season", "team", "wins", "losses"]], on=["season", "team"], how="left")
now = cont.iloc[-1]
st.markdown(
    f"**Returning players account for {now['returning_pct']:.0f}% of {team}'s minutes in "
    f"{season_label(now['season'])}.** Transfers have {now['transfers_pct']:.0f}% and players "
    f"new to Division I {now['new_pct']:.0f}%."
)


def row_label(row):
    so_far = " so far" if row.season == current else ""
    return f"<b>{season_label(row.season)}</b><br>{row.wins}-{row.losses}{so_far}"


labels = [row_label(row) for row in cont.itertuples()]
fig = go.Figure()
for group, (column, color) in GROUPS.items():
    values = cont[column]
    fig.add_bar(
        y=labels, x=values, name=group, orientation="h", width=0.55,
        marker=dict(color=color, line=dict(color=NAVY, width=2)),
        # Only label segments wide enough to hold the text; hover and the table have the rest
        text=[f"{v:.0f}%" if v >= 9 else "" for v in values],
        textposition="inside", insidetextanchor="middle", textangle=0,
        textfont=dict(color=NAVY, size=14),
        hovertemplate=f"{group}: %{{x:.1f}}% of minutes<extra></extra>",
    )
fig.update_layout(**CHART_LAYOUT, barmode="stack", height=100 + 55 * len(cont),
                  margin=dict(l=0, r=8, t=40, b=30))
fig.update_xaxes(range=[0, 106], ticksuffix="%", tickvals=[0, 25, 50, 75, 100],
                 gridcolor=GRID, zeroline=False, fixedrange=True)
fig.update_yaxes(autorange="reversed", fixedrange=True)

st.subheader("Who plays the minutes")
st.plotly_chart(fig, config=CHART_CONFIG)

with st.expander("See the numbers as a table"):
    table = cont.assign(season=cont["season"].map(season_label),
                        record=cont["wins"].astype(str) + "-" + cont["losses"].astype(str))
    st.dataframe(
        table[["season", "record", *(c for c, _ in GROUPS.values())]],
        hide_index=True,
        column_config={
            "season": "Season", "record": "Record",
            **{c: st.column_config.NumberColumn(g, format="%.1f%%")
               for g, (c, _) in GROUPS.items()},
        },
    )

st.subheader("Who is in each group")
st.caption("Each player's share of the team's total minutes that season.")
season = st.selectbox("Season", sorted(cont["season"], reverse=True), format_func=season_label)
roster = load_table(f"rosters_{season}")
roster = roster[roster["team"] == team]
st.dataframe(
    roster[["player", "player_group", "minutes_pct"]],
    hide_index=True,
    column_config={
        "player": "Player", "player_group": "Group",
        "minutes_pct": st.column_config.ProgressColumn(
            "Minutes", format="%.0f%%", width="small", min_value=0, max_value=20),
    },
)

with st.expander("How this is measured"):
    st.markdown(
        f"""
- **Returning**: played for {team} the season before.
- **Transfers**: first season at {team}, with earlier Division I stats at another school or
  a transfer portal entry naming {team} as the destination.
- **New to D1**: first season on a Division I roster. Mostly freshmen, plus junior college and
  international newcomers.
- **Other**: everyone else, mostly players who sat out the previous season.

Each share is that group's minutes divided by all minutes {team} players logged that season.
{season_label(current)} is still being played, so its numbers will move.
"""
    )
