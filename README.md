# Portal Pulse

[![Tests](https://github.com/GaigeDeaton/portal-pulse/actions/workflows/tests.yml/badge.svg)](https://github.com/GaigeDeaton/portal-pulse/actions/workflows/tests.yml)

College basketball roster building, the transfer portal and recruiting, explained through the
data. This is the code behind the dashboard for
[Portal Pulse Sports](https://www.youtube.com/@portalpulsesports), built with Python, DuckDB and
Streamlit.

![Player Pulse Score page](docs/images/player-pulse.png)

## What it shows

Every Division I men's basketball team and player, from 2021-22 to today.

| Section | Pages |
|---|---|
| Pulse Score | Every team and player on one 0-100 scale: how they look on paper before the season, how they have actually played, and the gap |
| Stats | Sortable team and player stats with season, conference, position and minutes filters |
| Roster Lab | How any roster was built (returning players, transfers, newcomers), and how its freshmen compare with past recruits |

The [Pulse Score method](docs/pulse-score.md) covers every stat, weight and test. The pillar
weights are provisional. [Data files and definitions](docs/data.md) covers everything else.

## How it works

```
CollegeBasketballData.com API
        |   7:00 AM Central, every day (on my Mac)
        v
Local data lake (DuckDB)            private, never uploaded
        |   scripts/export_dashboard.py
        v
Small summary files in data/        committed and pushed to this repo
        |   Streamlit Community Cloud watches the repo
        v
Live dashboard
```

The dashboard never calls the API and never sees the lake. It only reads the small files in
`data/`, so it stays fast, needs no API key, and publishes analysis instead of raw data.

If the export finds a problem, such as a score outside the scale, it stops
before publishing and the last good version stays live.

## What's in the repo

| Path | What it does |
|---|---|
| [`app.py`](app.py) | Starts the app: page menu, logo and footer |
| [`views/`](views) | One file per page |
| [`cards.py`](cards.py) | The Pulse Score card, shared by the team and player pages |
| [`common.py`](common.py) | Brand colors, chart settings and data loading |
| [`scripts/export_dashboard.py`](scripts/export_dashboard.py) | The daily job: builds the tables, checks them, and pushes |
| [`scripts/pulse_score.py`](scripts/pulse_score.py) | Calculates the Pulse Scores |
| [`scripts/tables.py`](scripts/tables.py) | Builds the summary tables |
| [`data/`](data) | The summary files the app reads |
| [`tests/`](tests) | Checks the export rules on made-up data and opens every page |
| [`docs/`](docs) | Method, data definitions, and the [setup guide](docs/setup.md) for deploying and daily updates |

## Run it yourself

Needs Python 3.11 or newer.

```bash
git clone https://github.com/gaigedeaton/portal-pulse.git
cd portal-pulse
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

To run the tests: `pip install -r requirements-dev.txt`, then `python -m pytest`.

## Credits

Data provided by [CollegeBasketballData.com](https://collegebasketballdata.com). Analysis and
charts by Portal Pulse Sports.
