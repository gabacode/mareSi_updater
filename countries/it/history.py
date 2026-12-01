import logging
import os
import sqlite3

from config import MARESI_DB
from maresi import ANALYSIS_COLUMNS, AREA_COLUMNS, MaresiDatabase

from .config import DB_FOLDER, LATEST_DB
from .utilities import iso_date


def snapshot_analyses():
    analyses = {}
    names = sorted(name for name in os.listdir(DB_FOLDER)
                   if name.endswith(".db") and not name.startswith("latest")) if os.path.isdir(DB_FOLDER) else []
    for name in names:
        snapshot = sqlite3.connect(f"file:{os.path.join(DB_FOLDER, name)}?mode=ro", uri=True)
        query = "SELECT CODICE, ultimaAnalisi, valoreEi, valoreEc, flagOltreLimiti FROM areas WHERE ultimaAnalisi IS NOT NULL"
        for code, day, ei, ec, flag in snapshot.execute(query):
            try:
                date = iso_date(day)
            except ValueError:
                continue
            analyses[(code, date)] = (code, date, ei, ec, flag)
        snapshot.close()
    return names, list(analyses.values())


def build():
    names, analyses = snapshot_analyses()
    if not names:
        raise RuntimeError(f"No snapshots in {DB_FOLDER} to build the history from: restore data/maresi.db from git")
    latest = sqlite3.connect(f"file:{LATEST_DB}?mode=ro", uri=True)
    columns = AREA_COLUMNS[:-1]
    areas = latest.execute(f"SELECT {', '.join(columns)} FROM areas").fetchall()
    (version,) = latest.execute("SELECT lastUpdate FROM version").fetchone()
    latest.close()
    areas = [(*row, version) for row in areas]
    with MaresiDatabase(MARESI_DB) as maresi:
        db = maresi.connection
        with db:
            db.executemany(
                f"INSERT INTO areas ({', '.join(columns)}, aggiornamento) VALUES ({', '.join('?' * len(columns))}, ?)", areas
            )
            db.executemany(
                f"INSERT INTO analyses ({', '.join(ANALYSIS_COLUMNS)}) VALUES ({', '.join('?' * len(ANALYSIS_COLUMNS))})",
                analyses,
            )
            db.execute("INSERT INTO version (lastUpdate) VALUES (?)", [version])
        db.execute("VACUUM")
    logging.info(f"maresi.db built from {len(names):,} snapshots ({names[0][:10]} to {names[-1][:10]}): "
                 f"{len(areas):,} areas, {len(analyses):,} analyses")

