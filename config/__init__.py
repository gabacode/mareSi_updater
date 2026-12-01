PORTALE_URL = "https://www.portaleacque.salute.gov.it/PortaleAcquePubblico"
HEADERS = {
    "Connection": "keep-alive",
    "sec-ch-ua": '"Not A;Brand";v="99", "Chromium";v="99", "Google Chrome";v="99"',
    "Accept": "",
    "Content-Type": "application/json",
    "sec-ch-ua-mobile": "?0",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/99.0.4844.74 Safari/537.36",
    "sec-ch-ua-platform": '"Windows"',
    "Origin": "https://www.portaleacque.salute.gov.it/",
    "Sec-Fetch-Site": "same-origin",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Dest": "empty",
    "Referer": "https://www.portaleacque.salute.gov.it/PortaleAcquePubblico/",
    "Accept-Language": "en-US,en;q=0.9,it;q=0.8",
    "Cookie": "cookies_consent=true",
}
LAYERS = {
    "Piemonte": ("001272", 1),
    "Liguria": ("010025", 7),
    "Lombardia": ("015146", 3),
    "Veneto": ("027042", 5),
    "Friuli Venezia Giulia": ("032006", 6),
    "Emilia Romagna": ("037006", 8),
    "Toscana": ("048017", 9),
    "Marche": ("042002", 11),
    "Umbria": ("054039", 10),
    "Lazio": ("058091", 12),
    "Abruzzo": ("066049", 13),
    "Molise": ("070006", 14),
    "Campania": ("063049", 15),
    "Puglia": ("072006", 16),
    "Basilicata": ("076063", 17),
    "Calabria": ("079023", 18),
    "Sicilia": ("082053", 19),
    "Sardegna": ("092009", 20),
    "Trento": ("022205", 4),
    "Bolzano": ("021008", 4),
}
MAX_WORKERS = 15
RETRY_ROUNDS = 2
RETRY_WORKERS = 3
RETRY_PAUSE_SECONDS = 10
MIN_ANSWERED_SHARE = 0.9
MAX_REMOVED_SHARE = 0.05
SIMPLIFY_INTERVAL_METRES = 50
LATEST_DB = "./data/latest.db"
LATEST_JSON = "./data/json/latest.json"
DB_FOLDER = "./data/db"
JSON_FOLDER = "./data/json"
UPDATES_FILEPATH = "./data/updates.json"
MARESI_DB = "./data/maresi.db"
MARESI_FAILED_FLAG = "./.maresi-db-failed"
MINIFIED_FILEPATH = "./data/minified.json"
AB_LAYER = "rest/layer/AB"
CERT_PATH = "./config/certs/chain.pem"
