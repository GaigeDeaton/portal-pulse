"""Export the dashboard's tables from the local lake, then push them to GitHub.

Runs on the Mac after the daily lake rebuild:

    python scripts/export_dashboard.py --lake "/path/to/lake.duckdb"           # write files only
    python scripts/export_dashboard.py --lake "/path/to/lake.duckdb" --push    # write, commit, push

What it does
1. Opens lake.duckdb read-only, so it can never change the lake.
2. Calculates Pulse Scores (pulse_score.py) and the summary tables (tables.py).
3. Checks them. If anything looks wrong it stops, and yesterday's files stay live.
4. With --push, commits only those files and pushes to GitHub. Streamlit then redeploys.

Raw API data and the lake itself never leave the Mac.
"""

import argparse
import subprocess
import sys
from pathlib import Path

import duckdb
from tables import build_tables, check, write

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "data"


def git(*args):
    return subprocess.run(["git", "-C", str(REPO), *args], check=True,
                          text=True, capture_output=True).stdout.strip()


def sync():
    """Get the latest main first, so the push at the end can't conflict."""
    branch = git("branch", "--show-current")
    if branch != "main":
        raise RuntimeError(f"the repo is on branch '{branch}'; switch to main first")
    git("pull", "--ff-only", "origin", "main")


def publish(paths, through):
    files = [str(p.relative_to(REPO)) for p in paths]
    git("add", "--", *files)
    if git("diff", "--cached", "--name-only", "--", *files):
        # Naming the files means nothing else in the folder can be committed by accident.
        git("commit", "-m", f"Update dashboard data through {through}", "--", *files)
    # Push even when nothing changed today, in case yesterday's push failed offline.
    git("push", "origin", "main")
    print("pushed to GitHub")


def main():
    parser = argparse.ArgumentParser(description="Export dashboard tables from the lake")
    parser.add_argument("--lake", required=True, type=Path, help="path to lake.duckdb")
    parser.add_argument("--push", action="store_true", help="commit and push the files")
    args = parser.parse_args()

    if args.push:
        sync()
    con = duckdb.connect(str(args.lake.expanduser()), read_only=True)
    try:
        tables, meta = build_tables(con)
    finally:
        con.close()
    check(tables, meta)
    paths = write(tables, meta, DATA)
    if args.push:
        publish(paths, meta["data_through"])


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(f"EXPORT FAILED: {' '.join(error.cmd)}\n{error.stderr}")
    except Exception as error:
        sys.exit(f"EXPORT FAILED: {error}")
