"""Shared by every page: brand colors, data loading, and small text helpers."""

import json
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

DATA = Path(__file__).parent / "data"

# Brand palette
NAVY = "#0E1A2B"
MINT = "#2DD4A7"
MINT_WHITE = "#E8FFF8"
AMBER = "#F5B83D"
SLATE = "#8A98AB"
PAPER = "#F5F7FA"
GRID = "#24364D"
RANGE = "#3A506D"

# Settings every Plotly chart uses
CHART_LAYOUT = dict(
    paper_bgcolor=NAVY,
    plot_bgcolor=NAVY,
    font=dict(family="Inter, sans-serif", color=PAPER, size=14),
    hoverlabel=dict(bgcolor="#16263B", bordercolor=GRID, font=dict(color=PAPER)),
    legend=dict(orientation="h", x=0, y=1.02, xanchor="left", yanchor="bottom",
                traceorder="normal", itemclick=False, itemdoubleclick=False),
)
CHART_CONFIG = {"displayModeBar": False, "scrollZoom": False}


# The cache keeps files in memory for 10 minutes, so new data shows up soon after a push.
@st.cache_data(ttl=600)
def load_table(name):
    return pd.read_csv(DATA / f"{name}.csv")


@st.cache_data(ttl=600)
def load_meta():
    return json.loads((DATA / "meta.json").read_text())


def season_label(season):
    """2027 -> '2026-27'. The data names a season by the year it ends."""
    return f"{season - 1}-{season % 100:02d}"


def nice_date(iso):
    """'2026-12-20' -> 'December 20, 2026'."""
    day = date.fromisoformat(iso)
    return f"{day:%B} {day.day}, {day.year}"
