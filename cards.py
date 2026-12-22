"""The Pulse Score card: headline numbers and the five-pillar chart, for a player or a team."""

import plotly.graph_objects as go
import streamlit as st

from common import (
    CHART_CONFIG,
    CHART_LAYOUT,
    GRID,
    MINT,
    PAPER,
    PILLARS,
    band,
    show_gap,
    show_score,
)


def headline(row):
    """Three tiles: this season, before the season, and the difference."""
    actual, paper = row["score"], row["score_paper"]
    tiles = st.columns(3)
    tiles[0].metric("Actual (this season)", show_score(actual), border=True)
    tiles[0].caption(band(actual)[0])
    tiles[1].metric("On paper (preseason)", show_score(paper), border=True)
    tiles[1].caption(band(paper)[0])
    tiles[2].metric("The gap", show_gap(actual, paper), border=True)
    tiles[2].caption("Actual minus on paper")


def bars(labels, actual, paper, thickness):
    """Bar = actual, colored by band. White tick = on paper."""
    names = [band(v)[0] for v in actual]
    fig = go.Figure()
    fig.add_bar(
        y=labels, x=actual, orientation="h", width=thickness, name="Actual", showlegend=False,
        marker=dict(color=[band(v)[1] for v in actual]), customdata=names,
        hovertemplate="Actual: %{x:.0f} (%{customdata})<extra></extra>",
    )
    fig.add_scatter(
        y=labels, x=paper, mode="markers", name="On paper", showlegend=False,
        marker=dict(symbol="line-ns", size=20, line=dict(color=PAPER, width=3)),
        hovertemplate="On paper: %{x:.0f}<extra></extra>",
    )
    # The grade and band name sit in their own column on the right
    for label, value, name in zip(labels, actual, names, strict=True):
        fig.add_annotation(x=1.01, xref="paper", y=label, xanchor="left", showarrow=False,
                           align="left", text=f"<b>{show_score(value)}</b>  {name}",
                           font=dict(size=13, color=PAPER))
    # Legend entries with fixed colors, since the bars change color by band
    fig.add_scatter(x=[None], y=[None], mode="markers", name="Actual",
                    marker=dict(symbol="square", size=12, color=MINT))
    fig.add_scatter(x=[None], y=[None], mode="markers", name="On paper",
                    marker=dict(symbol="line-ns", size=12, line=dict(color=PAPER, width=3)))
    fig.update_layout(**CHART_LAYOUT, height=90 + 46 * len(labels),
                      margin=dict(l=0, r=150, t=40, b=30))
    fig.update_xaxes(range=[0, 100], tickvals=[0, 25, 50, 75, 100], gridcolor=GRID,
                     zeroline=False, fixedrange=True)
    fig.update_yaxes(autorange="reversed", fixedrange=True, title=None)
    return fig


def pillar_chart(row, key):
    labels = [f"<b>{p}</b> {weight}%" for p, (weight, _) in PILLARS.items()]
    actual = [row[p] for p in PILLARS]
    paper = [row[f"{p}_paper"] for p in PILLARS]
    st.plotly_chart(bars(labels, actual, paper, 0.5), config=CHART_CONFIG, key=key)


def stat_chart(row, pillar, key):
    """Every graded stat inside one pillar. Ungraded shot zones are listed, not charted."""
    stats = PILLARS[pillar][1]
    graded = {col: name for col, name in stats.items() if row[col] == row[col]}  # skips NaN
    st.plotly_chart(bars(list(graded.values()), [row[c] for c in graded],
                         [row[f"{c}_paper"] for c in graded], 0.42),
                    config=CHART_CONFIG, key=key)
    missing = [name for col, name in stats.items() if col not in graded]
    if missing:
        st.caption(f"Too few attempts to grade: {', '.join(missing)}. "
                   "The other stats share that weight.")
