"""Shared by every page: brand colors, data loading, Pulse Score bands, and small helpers."""

import json
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

DATA = Path(__file__).parent / "data"

# Brand palette
NAVY = "#0E1A2B"
PANEL = "#16263B"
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
    hoverlabel=dict(bgcolor=PANEL, bordercolor=GRID, font=dict(color=PAPER)),
    legend=dict(orientation="h", x=0, y=1.02, xanchor="left", yanchor="bottom",
                traceorder="normal", itemclick=False, itemdoubleclick=False),
)
CHART_CONFIG = {"displayModeBar": False, "scrollZoom": False}

# Pulse Score bands: lowest score, name, color
BANDS = [
    (99, "GOAT", "#FFD56B"), (97, "Elite", "#F5B83D"), (94, "Dominant", "#E8FFF8"),
    (90, "Great", "#9BE8D2"), (85, "Good", "#2DD4A7"), (80, "Above average", "#14B8A6"),
    (70, "Average", "#00A67E"), (65, "Just below average", "#3E8F80"),
    (60, "Concerning", "#6B7A8F"), (50, "Bad", "#56647A"), (0, "Awful", "#434F63"),
]

# Pillar weights in the overall score, and the stats inside each pillar. These repeat
# scripts/pulse_score.py for display; tests/test_app.py checks that the two agree.
PILLARS = {
    "Scoring": (25, {
        "g_ts": "True shooting", "g_efg": "Effective FG%", "g_ortg": "Offensive rating",
        "g_three": "Three-point shooting", "g_rim": "Rim finishing", "g_mid": "Mid-range",
        "g_ft_rate": "Getting to the line", "g_ft_pct": "Free throw %",
        "g_self_created": "Self-created shots", "g_usage": "Usage", "g_pts40": "Points per 40"}),
    "Playmaking": (15, {
        "g_ast_pct": "Assist rate", "g_tov_pct": "Ball security",
        "g_ast_usage": "Assists vs. usage", "g_ast40": "Assists per 40"}),
    "Rebounding": (10, {
        "g_drb_pct": "Defensive rebound rate", "g_orb_pct": "Offensive rebound rate",
        "g_reb40": "Rebounds per 40", "g_tip40": "Tip-ins per 40"}),
    "Defense": (15, {
        "g_drtg": "Defensive rating", "g_dws40": "Defensive win shares per 40",
        "g_stl40": "Steals per 40", "g_blk40": "Blocks per 40",
        "g_team_def": "Team shot defense", "g_pf40": "Avoiding fouls"}),
    "Impact": (35, {
        "g_porpag": "Points over replacement", "g_ws40": "Win shares per 40",
        "g_net": "Net rating", "g_ows40": "Offensive win shares per 40",
        "g_min_share": "Share of minutes", "g_start_rate": "Starts"}),
}


# Same as MIN_MINUTES and REGULAR_MINUTES in scripts/pulse_score.py
MIN_MINUTES = 50
REGULAR_MINUTES = 150


def minutes_played(players):
    """Season minutes, worked back from the per-game average."""
    return players["mpg"] * players["games"]


# The cache keeps files in memory for 10 minutes, so new data shows up soon after a push.
@st.cache_data(ttl=600)
def load_table(name):
    return pd.read_parquet(DATA / f"{name}.parquet")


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


def season_picker(where=st, key=None):
    """Season dropdown, newest first."""
    meta = load_meta()
    seasons = range(meta["current_season"], meta["first_season"] - 1, -1)
    return where.selectbox("Season", seasons, format_func=season_label, key=key)


def team_picker(teams, where=st, key=None):
    """Team dropdown. Typing in the box searches it. It remembers the team between pages."""
    teams = sorted(teams)
    last = st.session_state.get("team", "Arkansas")
    start = teams.index(last) if last in teams else 0
    st.session_state["team"] = where.selectbox("Team", teams, index=start, key=key)
    return st.session_state["team"]


def band(score):
    """The band name and color for a score. Scores are rounded first, as they are shown."""
    if pd.isna(score):
        return "Not graded", SLATE
    return next((name, color) for low, name, color in BANDS if round(score) >= low)


def show_score(value):
    return "n/a" if pd.isna(value) else f"{value:.0f}"


def show_gap(actual, paper):
    """Rounded the same way as the two scores on screen, so the subtraction always checks out."""
    if pd.isna(actual) or pd.isna(paper):
        return "n/a"
    gap = round(actual) - round(paper)
    return f"{gap:+d}" if gap else "0"


def partial_season_note(season):
    if season == load_meta()["current_season"]:
        st.caption(f"{season_label(season)} is still being played. Early scores can swing a lot.")
