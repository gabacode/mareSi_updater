import json
import logging
import os
import subprocess

import logs
from config import DB_FOLDER, UPDATES_FILEPATH


def main():
    """Calculates diffs between two databases and saves them to a file."""
    snapshots = sorted(name for name in os.listdir(DB_FOLDER) if name.endswith(".db") and not name.startswith("latest"))
    if len(snapshots) < 2:
        logging.info("Fewer than two snapshots: nothing to compare")
        return
    previous, last = snapshots[-2:]
    result = subprocess.run(["sqldiff", os.path.join(DB_FOLDER, previous), os.path.join(DB_FOLDER, last)],
                            capture_output=True, text=True, check=True)
    diff = result.stdout.splitlines()
    last_db = last.rpartition(".db")[0]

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
