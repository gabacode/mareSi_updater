import sqlite3

AREA_COLUMNS = [
    "CODICE", "nome", "comune", "provincia", "siglaProvincia", "regione", "stato", "limiteEi", "limiteEc",
    "dataInizioStagioneBalneare", "dataFineStagioneBalneare", "statoDesc", "geometry", "isFuoriNorma",
    "ultimaAnalisi", "valoreEi", "valoreEc", "flagOltreLimiti", "scheda", "interdizioni", "codiceEU",
]
ANALYSIS_COLUMNS = ["CODICE", "dataAnalisi", "valoreEi", "valoreEc", "flagOltreLimiti"]

AREAS = """
    CODICE INTEGER PRIMARY KEY NOT NULL,
    nome VARCHAR(50) NOT NULL,
    comune VARCHAR(50) NOT NULL,
    provincia VARCHAR(25) NOT NULL,
    siglaProvincia VARCHAR(2) NOT NULL,
    regione INTEGER NOT NULL,
    stato INTEGER NOT NULL,
    limiteEi INTEGER NOT NULL,
    limiteEc INTEGER NOT NULL,
    dataInizioStagioneBalneare VARCHAR(10) NOT NULL,
    dataFineStagioneBalneare VARCHAR(10) NOT NULL,
    statoDesc VARCHAR(50) NOT NULL,
    geometry TEXT NOT NULL,
    isFuoriNorma VARCHAR(1),
    ultimaAnalisi VARCHAR(10),
    valoreEi INTEGER,
    valoreEc INTEGER,
    flagOltreLimiti INTEGER,
    scheda INTEGER,
    interdizioni TEXT,
    codiceEU TEXT,
    aggiornamento TEXT
"""
ANALYSES = """
    CODICE INTEGER NOT NULL,
    dataAnalisi TEXT NOT NULL,
    valoreEi INTEGER,
    valoreEc INTEGER,
    flagOltreLimiti INTEGER,
    PRIMARY KEY (CODICE, dataAnalisi)
"""


class MaresiDatabase:
    def __init__(self, path):
        self.connection = sqlite3.connect(path)
        self.connection.executescript(f"""
            CREATE TABLE IF NOT EXISTS areas ({AREAS});
            CREATE TABLE IF NOT EXISTS analyses ({ANALYSES}) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS version (lastUpdate TIMESTAMP NOT NULL);
        """)
        columns = {row[1] for row in self.connection.execute("PRAGMA table_info(areas)")}
        if "aggiornamento" not in columns:
            self.connection.execute("ALTER TABLE areas ADD COLUMN aggiornamento TEXT")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.connection.close()

    def save(self, areas, eu_codes, analyses, removed, timestamp):
        db = self.connection
        area_list = ", ".join(AREA_COLUMNS)
        analysis_list = ", ".join(ANALYSIS_COLUMNS)
        db.executescript(f"""
            DROP TABLE IF EXISTS temp.incoming_areas;
            DROP TABLE IF EXISTS temp.incoming_analyses;
            CREATE TEMP TABLE incoming_areas ({AREAS});
            CREATE TEMP TABLE incoming_analyses ({ANALYSES});
        """)
        db.executemany(
            f"INSERT OR IGNORE INTO temp.incoming_areas ({area_list}) VALUES ({', '.join('?' * len(AREA_COLUMNS))})",
            [[area.get(column) for column in AREA_COLUMNS[:-1]] + [eu_codes.get(area["CODICE"])] for area in areas],
        )
        db.execute("""
            UPDATE temp.incoming_areas SET codiceEU =
                (SELECT codiceEU FROM main.areas WHERE main.areas.CODICE = temp.incoming_areas.CODICE)
            WHERE codiceEU IS NULL
        """)
        db.executemany(
            f"INSERT OR REPLACE INTO temp.incoming_analyses ({analysis_list}) VALUES ({', '.join('?' * len(ANALYSIS_COLUMNS))})",
            analyses,
        )
        changed_areas = db.execute(
            f"SELECT {area_list} FROM temp.incoming_areas EXCEPT SELECT {area_list} FROM main.areas"
        ).fetchall()
        changed_analyses = db.execute(
            f"SELECT {analysis_list} FROM temp.incoming_analyses EXCEPT SELECT {analysis_list} FROM main.analyses"
        ).fetchall()
        gone = [code for (code,) in db.execute("SELECT CODICE FROM main.areas") if code in removed]
        if not (changed_areas or changed_analyses or gone):
            return False
        with db:
            db.executemany("DELETE FROM main.areas WHERE CODICE = ?", [(code,) for code in gone])
            db.executemany(
                f"INSERT OR REPLACE INTO main.areas ({area_list}, aggiornamento) "
                f"VALUES ({', '.join('?' * len(AREA_COLUMNS))}, ?)",
                [(*row, timestamp) for row in changed_areas],
            )
            db.executemany(
                f"INSERT OR REPLACE INTO main.analyses ({analysis_list}) VALUES ({', '.join('?' * len(ANALYSIS_COLUMNS))})",
                changed_analyses,
            )
            db.execute("DELETE FROM main.version")
            db.execute("INSERT INTO main.version (lastUpdate) VALUES (?)", [timestamp])
        return {"areas": len(changed_areas), "analyses": len(changed_analyses), "removed": len(gone)}
