# Portal Pulse

[![Tests](https://github.com/GaigeDeaton/portal-pulse/actions/workflows/tests.yml/badge.svg)](https://github.com/GaigeDeaton/portal-pulse/actions/workflows/tests.yml)

College basketball roster building, the transfer portal and recruiting, explained through the
data. This is the code behind the dashboard for
[Portal Pulse Sports](https://www.youtube.com/@portalpulsesports), built with Python, DuckDB and
Streamlit.

![Arkansas roster continuity page](docs/images/continuity.png)

## What it shows

The first version covers Arkansas men's basketball. Pulse Scores come later.

| Page | Question it answers |
|---|---|
| Roster continuity | How much of each season's minutes went to returning players, transfers and freshmen? |
| Freshman benchmark | Is each freshman ahead of or behind past recruits with the same star rating? |

[Data files and definitions](docs/data.md) explains how players are grouped, how the benchmark
works, and the known limits.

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

If the export finds a problem, such as minute shares that don't add up to 100%, it stops
before publishing and the last good version stays live.

## What's in the repo

| Path | What it does |
|---|---|
| [`app.py`](app.py) | Starts the app: page menu, logo and footer |
| [`views/`](views) | One file per page |
| [`common.py`](common.py) | Brand colors, chart settings and data loading |
| [`scripts/export_dashboard.py`](scripts/export_dashboard.py) | Turns the lake into the files in `data/`, checks them, and pushes |
| [`data/`](data) | The summary files the app reads |
| [`tests/`](tests) | Checks the export rules on made-up data and opens every page |
| [`docs/`](docs) | Data definitions, and the [setup guide](docs/setup.md) for deploying and daily updates |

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
