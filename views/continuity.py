"""Page 1: who plays the minutes? Returners, transfers and freshmen, season by season."""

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
)

# Each group keeps the same color everywhere
GROUPS = {"Returning": MINT, "Transfers": AMBER, "Freshmen": MINT_WHITE, "Other": SLATE}

meta = load_meta()
team, current = meta["team"], meta["current_season"]
cont = load_table("continuity").sort_values("season")
players = load_table("minutes_by_player")
now = cont[cont["season"] == current].iloc[0]

st.title(f"{team} roster continuity")
st.markdown(
    f"**Returning players have played {now['returning_pct']:.0f}% of {team}'s minutes "
    f"in {season_label(current)}.** Transfers have played {now['transfers_pct']:.0f}% "
    f"and freshmen {now['freshmen_pct']:.0f}%."
)


def row_label(row):
    so_far = " so far" if row.season == current else ""
    return f"<b>{season_label(row.season)}</b><br>{row.wins}-{row.losses}{so_far}"


labels = [row_label(row) for row in cont.itertuples()]
fig = go.Figure()
for group, color in GROUPS.items():
    values = cont[f"{group.lower()}_pct"]
    fig.add_bar(
        y=labels, x=values, name=group, orientation="h", width=0.55,
        marker=dict(color=color, line=dict(color=NAVY, width=2)),
        # Only label segments wide enough to hold the text; hover and the table have the rest
        text=[f"{v:.0f}%" if v >= 9 else "" for v in values],
        textposition="inside", insidetextanchor="middle", textangle=0,
        textfont=dict(color=NAVY, size=14),
        hovertemplate=f"{group}: %{{x:.1f}}% of minutes<extra></extra>",
    )
fig.update_layout(**CHART_LAYOUT, barmode="stack", height=430,
                  margin=dict(l=0, r=8, t=40, b=30))
fig.update_xaxes(range=[0, 101], ticksuffix="%", tickvals=[0, 25, 50, 75, 100],
                 gridcolor=GRID, zeroline=False, fixedrange=True)
fig.update_yaxes(autorange="reversed", fixedrange=True)

st.subheader("Who plays the minutes")
st.plotly_chart(fig, config=CHART_CONFIG)

with st.expander("See the numbers as a table"):
    table = cont.assign(season=cont["season"].map(season_label),
                        record=cont["wins"].astype(str) + "-" + cont["losses"].astype(str))
    st.dataframe(
        table[["season", "record"] + [f"{g.lower()}_pct" for g in GROUPS]],
        hide_index=True,
        column_config={
            "season": "Season", "record": "Record",
            **{f"{g.lower()}_pct": st.column_config.NumberColumn(g, format="%.1f%%")
               for g in GROUPS},
        },
    )

st.subheader("Who is in each group")
st.caption("Each player's share of the team's total minutes that season.")
season = st.selectbox("Season", sorted(cont["season"], reverse=True), format_func=season_label)
roster = players[players["season"] == season]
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
- **Freshmen**: in {team}'s most recent recruiting class.
- **Other**: everyone else, mostly walk-ons. A player who sat out the previous season
  without playing a minute also lands here.

Each share is that group's minutes divided by all minutes {team} players have logged that
season. {season_label(current)} is still being played, so its numbers will move.
"""
    )
