import json
import re

from .province import PROVINCE_REGIONE

EU_CODE = re.compile(r"IT\d{12}")


def get_regione(provincia):
    """Get region code from provincia"""
    if provincia not in PROVINCE_REGIONE:
        raise ValueError(f"Unknown province {provincia}: add it to countries/it/province.py")
    return PROVINCE_REGIONE[provincia]


def get_analisi(data, key):
    value = None
    if data.get("analisi"):
        value = data["analisi"][0].get(key)
    elif data.get("analisiStorico"):
        value = data["analisiStorico"][0].get(key)
    return str(value) if value is not None else None


def get_eu_code(data):
    for profile in data.get("dettaglioProfiliBean") or []:
        found = EU_CODE.search(profile.get("downloadUrl") or "")
        if found:
            return found.group(0)
    return None


def iso_date(day_month_year):
    day, month, year = day_month_year.split("/")
    return f"{year}-{month}-{day}"


def get_analyses(code, data):
    rows = {}
    for item in (data.get("analisiStorico") or []) + (data.get("analisi") or []):
        if item.get("dataAnalisi"):
            rows[iso_date(item["dataAnalisi"])] = (
                code, iso_date(item["dataAnalisi"]), item.get("valoreEnterococchi"),
                item.get("valoreEscherichiaColi"), item.get("flagOltreLimiti"),
            )
    return list(rows.values())


def convert_area(area, coordinates, data):
    """Converts area"""
    dettaglioProfiliBean = data.get("dettaglioProfiliBean", [{}])
    codice = dettaglioProfiliBean[0].get("codice") if dettaglioProfiliBean else None
    interdizioni = data.get("interdizioni")
    interdizioni_str = json.dumps(interdizioni[0]) if interdizioni and interdizioni[0] else ""

    return {
        "CODICE": area.get("codice"),
        "nome": area.get("nome"),
        "comune": area.get("comune"),
        "provincia": area.get("provincia"),
        "siglaProvincia": area.get("siglaProvincia"),
        "regione": get_regione(area.get("siglaProvincia")),
        "stato": area.get("stato"),
        "limiteEi": area.get("limiteEi"),
        "limiteEc": area.get("limiteEc"),
        "dataInizioStagioneBalneare": area.get("dataInizioStagioneBalneare", ""),
        "dataFineStagioneBalneare": area.get("dataFineStagioneBalneare", ""),
        "statoDesc": area.get("statoDesc"),
        "isFuoriNorma": area.get("isFuoriNorma"),
        "geometry": str(coordinates),
        "ultimaAnalisi": get_analisi(data, "dataAnalisi"),
        "valoreEi": get_analisi(data, "valoreEnterococchi"),
        "valoreEc": get_analisi(data, "valoreEscherichiaColi"),
        "flagOltreLimiti": get_analisi(data, "flagOltreLimiti"),
        "scheda": codice,
        "interdizioni": interdizioni_str
    }
