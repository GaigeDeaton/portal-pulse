"""Roster Lab: are the freshmen ahead of or behind other recruits with the same star rating?"""

import plotly.graph_objects as go
import streamlit as st

from common import (
    AMBER,
    CHART_CONFIG,
    CHART_LAYOUT,
    GRID,
    MINT,
    NAVY,
    PAPER,
    RANGE,
    load_meta,
    load_table,
    season_label,
    team_picker,
)

# What the reader picks -> the column in the data, and how to talk about it
METRICS = {
    "Minutes per game": dict(column="mpg", unit="minutes per game"),
    "Usage rate": dict(column="usage", unit="usage rate"),
    "Offensive rating": dict(column="ortg", unit="offensive rating"),
}

meta = load_meta()
current, floor = meta["current_season"], meta["freshman_minutes"]
everyone = load_table("freshmen")
benchmark = load_table("freshman_benchmark")

st.title("Freshmen vs. their star rating")
st.markdown("How each ranked freshman compares with the average first-year player who had the "
            "same number of recruiting stars.")

first, left, right = st.columns(3)
team = team_picker(everyone["team"].unique(), first, key="freshman_team")
freshmen = everyone[everyone["team"] == team]
choice = left.selectbox("Stat", list(METRICS))
season = right.selectbox("Freshman season", sorted(freshmen["season"].unique(), reverse=True),
                         format_func=season_label)
column, unit = METRICS[choice]["column"], METRICS[choice]["unit"]

# Put each freshman next to the benchmark for their star rating
tier = benchmark[benchmark["metric"] == column]
rows = (
    freshmen[freshmen["season"] == season]
    .merge(tier, on="stars", how="left")
    .sort_values(["stars", "ranking"], ascending=[False, True])
)
shown = rows.dropna(subset=[column, "average"])
hidden = rows[rows[column].isna()]

if shown.empty:
    st.info(f"No {team} freshman has played the {floor} minutes this stat needs.")
else:
    ahead = int((shown[column] > shown["average"]).sum())
    st.markdown(f"**{ahead} of {len(shown)} are above the average for their star rating.**")

    labels = [f"<b>{r.player}</b><br>{r.stars}-star, No. {r.ranking}" for r in shown.itertuples()]
    fig = go.Figure()
    # Soft bar: the middle half of freshmen at that star rating
    fig.add_bar(
        y=labels, x=shown["p75"] - shown["p25"], base=shown["p25"], orientation="h",
        width=0.32, name="Middle 50% of similar recruits", marker=dict(color=RANGE),
        customdata=shown[["p25", "p75"]],
        hovertemplate="Middle 50%: %{customdata[0]:.1f} to %{customdata[1]:.1f}<extra></extra>",
    )
    fig.add_scatter(
        y=labels, x=shown["average"], mode="markers", name="Average for star rating",
        marker=dict(symbol="line-ns", size=16, line=dict(color=AMBER, width=3)),
        customdata=shown[["stars", "players"]],
        hovertemplate="%{customdata[0]}-star average: %{x:.1f}"
                      "<br>%{customdata[1]} freshmen<extra></extra>",
    )
    fig.add_scatter(
        y=labels, x=shown[column], mode="markers+text", name=f"{team} freshman",
        marker=dict(color=MINT, size=15, line=dict(color=NAVY, width=2)),
        text=[f"{v:.1f}" for v in shown[column]], textposition="top center",
        textfont=dict(color=PAPER, size=13), cliponaxis=False,
        customdata=shown["games"],
        hovertemplate=f"%{{x:.1f}} {unit}<br>%{{customdata}} games<extra></extra>",
    )
    fig.update_layout(**CHART_LAYOUT, height=110 + 66 * len(shown),
                      margin=dict(l=0, r=16, t=70, b=40))
    fig.update_xaxes(title=choice, gridcolor=GRID, zeroline=False, fixedrange=True)
    if column != "ortg":  # offensive rating has no meaningful zero to start from
        fig.update_xaxes(rangemode="tozero")
    fig.update_yaxes(autorange="reversed", fixedrange=True)
    st.plotly_chart(fig, config=CHART_CONFIG)

if not hidden.empty:
    st.caption(f"Not shown (under {floor} minutes): {', '.join(hidden['player'])}.")
if season == current:
    st.caption(
        f"{season_label(current)} is a partial season, compared here with full past seasons. "
        "Early numbers can swing a lot, and they are not adjusted for opponent strength."
    )

with st.expander("See the numbers as a table"):
    st.dataframe(
        rows[["player", "stars", "ranking", "games", column, "average", "p25", "p75"]],
        hide_index=True, placeholder="n/a",
        column_config={
            "player": "Player", "stars": "Stars", "ranking": "National rank", "games": "Games",
            column: st.column_config.NumberColumn(choice, format="%.1f"),
            "average": st.column_config.NumberColumn("Star average", format="%.1f"),
            "p25": st.column_config.NumberColumn("25th percentile", format="%.1f"),
            "p75": st.column_config.NumberColumn("75th percentile", format="%.1f"),
        },
    )

with st.expander("How this is measured"):
    first, last = season_label(meta["first_season"]), season_label(current - 1)
    st.markdown(
        f"""
- **Benchmark**: Division I freshmen from {first} through {last} who played for the school
  they committed to in the season right after their class year, grouped by star rating.
  Recruits who never played are not counted, so the averages run a little high.
- **Usage rate**: the share of a team's possessions a player finishes while on the floor.
- **Offensive rating**: points produced per 100 possessions.
- Usage rate and offensive rating only count players with at least {floor} minutes,
  both for {team} and for the benchmark.
"""
    )
