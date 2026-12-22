# Setup guide

How to deploy the app and keep its data fresh. To just run it on your own computer, see the
[README](../README.md#run-it-yourself).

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
