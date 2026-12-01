import json
import logging
import os
import sqlite3
import subprocess
import tempfile

import logs
from config import LATEST_DB, UPDATES_FILEPATH


def version_of(path):
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return db.execute("SELECT lastUpdate FROM version").fetchone()[0]
    finally:
        db.close()


def main():
    """Calculates diffs between two databases and saves them to a file."""
    committed = subprocess.run(["git", "show", f"HEAD:{os.path.relpath(LATEST_DB)}"], capture_output=True)
    if committed.returncode != 0:
        logging.warning(f"No committed {LATEST_DB} to compare with: nothing to add to the updates")
        return
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as file:
        file.write(committed.stdout)
        previous = file.name
    try:
        result = subprocess.run(["sqldiff", previous, LATEST_DB], capture_output=True, text=True, check=True)
    finally:
        os.remove(previous)
    diff = result.stdout.splitlines()
    last_db = version_of(LATEST_DB)

    with open(UPDATES_FILEPATH, "r", encoding="utf-8") as file:
        data = json.load(file)

    if last_db <= data[-1]["date"]:
        logging.info(f"{last_db} is already in the updates")
        return
    if len(diff) <= 1:
        logging.info(f"{last_db}: no change in the areas")
        return
    data.append({"date": last_db, "diff": diff})
    with open(UPDATES_FILEPATH, "w", encoding="utf-8") as file:
        json.dump(data, file)
    logging.info(f"{last_db}: {len(diff)} changes added to the updates")


if __name__ == "__main__":
    logs.setup()
    main()
