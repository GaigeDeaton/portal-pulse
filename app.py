"""Portal Pulse dashboard: entry point, page menu, and the footer every page shares.

Run locally with:  streamlit run app.py
"""

import streamlit as st

from common import load_meta, nice_date

st.set_page_config(page_title="Portal Pulse", page_icon="assets/icon.png", layout="centered")
st.logo("assets/logo.png", size="large", link="https://www.youtube.com/@portalpulsesports")

page = st.navigation(
    {
        "Pulse Score": [
            st.Page("views/team_pulse.py", title="Teams", default=True),
            st.Page("views/player_pulse.py", title="Players"),
            st.Page("views/method.py", title="How it works"),
        ],
        "Stats": [
            st.Page("views/team_stats.py", title="Team stats"),
            st.Page("views/player_stats.py", title="Player stats"),
        ],
        "Roster Lab": [
            st.Page("views/continuity.py", title="Roster continuity"),
            st.Page("views/freshmen.py", title="Freshman benchmark"),
        ],
    },
    position="top",
)
page.run()

st.divider()
st.caption(
    f"Games through {nice_date(load_meta()['data_through'])}. "
    "Data provided by [CollegeBasketballData.com](https://collegebasketballdata.com). "
    "Analysis by [Portal Pulse Sports](https://www.youtube.com/@portalpulsesports). "
    "[See how this was built](https://github.com/gaigedeaton/portal-pulse)."
)
