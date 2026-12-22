# portal-pulse
Portal Pulse Sports: an open-source college basketball analytics dashboard. Roster construction, transfer portal impact, and Pulse Scores, built with Python, DuckDB and Streamlit. Data provided by CollegeBasketballData.com.

**What's live now:** two pages on Arkansas men's basketball. Pulse Scores come later.

| Page | Question it answers |
|---|---|
| Roster continuity | How much of each season's minutes went to returning players, transfers and freshmen? |
| Freshman benchmark | Is each freshman ahead of or behind past recruits with the same star rating? |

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
| `app.py` | Starts the app: page menu, logo and footer |
| `views/` | One file per page |
| `common.py` | Brand colors, chart settings and data loading |
| `scripts/export_dashboard.py` | Turns the lake into the files in `data/`, checks them, and pushes |
| `data/` | The summary files the app reads |
| `tests/` | Checks the export rules on made-up data and opens every page |

## Data files

Seasons are named by the year they end, so `2027` is 2026-27.

| File | One row per | Columns |
|---|---|---|
| `continuity.csv` | season | share of minutes by group (`returning_pct`, `transfers_pct`, `freshmen_pct`, `other_pct`), `wins`, `losses` |
| `minutes_by_player.csv` | player and season | `player_group`, `minutes_pct` (share of team minutes) |
| `team_freshmen.csv` | Arkansas freshman | `stars`, `ranking`, `games`, `minutes`, `mpg`, `usage`, `ortg` |
| `freshman_benchmark.csv` | star rating and stat | `players`, `average`, `p25`, `p75` across Division I |
| `meta.json` | | team, seasons covered, date of the latest game |

### How players are grouped

The first rule that fits wins:

1. **Returning**: played for Arkansas the season before.
2. **Transfers**: has earlier Division I stats at another school, or is in the transfer portal
   data with Arkansas as the destination.
3. **Freshmen**: in Arkansas's most recent recruiting class.
4. **Other**: everyone else, mostly walk-ons.

### Known limits

- The current season is partial, and early numbers swing a lot.
- Stats are not adjusted for strength of schedule.
- Usage rate and offensive rating need at least 100 minutes.
- The benchmark only includes recruits who played, so its averages run a little high.
- Some players are matched by name when the source has no shared ID.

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

## Daily update setup (Mac)

The export runs at the end of the morning job that already rebuilds the lake.

**1. Create a key that can only push to this repo.** Press Return at both passphrase prompts,
so the job can use the key while nobody is at the keyboard.

```bash
ssh-keygen -t ed25519 -f ~/.ssh/portal_pulse -C "portal-pulse daily export"
pbcopy < ~/.ssh/portal_pulse.pub
```

On GitHub, open the repo's **Settings > Deploy keys > Add deploy key**, paste, tick
**Allow write access**, and save. Only the `.pub` half is ever shared.

**2. Clone the repo outside iCloud.** Syncing a git folder through iCloud can corrupt it.

```bash
git clone -c core.sshCommand="ssh -i ~/.ssh/portal_pulse -o IdentitiesOnly=yes" \
  git@github.com:gaigedeaton/portal-pulse.git ~/portal-pulse
```

**3. Test it by hand**, from the lake folder with its virtual environment active:

```bash
python ~/portal-pulse/scripts/export_dashboard.py --lake lake.duckdb --push
```

**4. Add it to the end of `update_daily.py`:**

```python
# Publish the dashboard: export the summary tables and push them to GitHub
import subprocess
export = Path.home() / "portal-pulse" / "scripts" / "export_dashboard.py"
subprocess.run([sys.executable, str(export), "--lake", "lake.duckdb", "--push"], check=True)
```

Keep `~/portal-pulse` on the `main` branch. The export refuses to push from any other.

## Deploy on Streamlit Community Cloud

1. Sign in at [share.streamlit.io](https://share.streamlit.io) with GitHub.
2. Click **Create app**, then **Yup, I have an app**.
3. Repository `gaigedeaton/portal-pulse`, branch `main`, main file path `app.py`.
4. Choose an address under **App URL**.
5. Open **Advanced settings** and choose Python 3.13. Leave Secrets empty.
6. Deploy. After that, every push to `main` updates the live app.

The free tier puts an app to sleep after 12 hours without visitors, and anyone who opens it can
wake it. If the app shows an import error right after a code change, choose **Reboot app** from its
menu. Current limits are in the
[Streamlit docs](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app).
