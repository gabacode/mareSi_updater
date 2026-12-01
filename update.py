import argparse
import json
import logging
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

from tqdm import tqdm

import area_list
from config import (DB_FOLDER, EU_CODES_FILEPATH, JSON_FOLDER, LATEST_DB, LATEST_JSON, MAX_WORKERS,
                    MIN_ANSWERED_SHARE, RETRY_PAUSE_SECONDS, RETRY_ROUNDS, RETRY_WORKERS)
import logs
from portal import Portal, RequestError
from utils import DatabaseManager, convert_area, get_eu_code


class UpdateCancelled(Exception):
    pass


def fetch_area(portal, feature):
    code = area_list.code_of(feature)
    data = portal.area(code)
    area = data.get("areaBalneazioneBean")
    if area is None:
        raise ValueError("no area in the response")
    return convert_area(area, feature["geometry"]["coordinates"], data), get_eu_code(data)


def fetch_areas(portal, features, workers):
    areas, failed, errors, eu_codes = [], [], {}, {}
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(fetch_area, portal, feature): feature for feature in features}
        for future in tqdm(as_completed(futures), total=len(futures), desc="Areas", unit="area", disable=None):
            feature = futures[future]
            try:
                area, eu_code = future.result()
            except Exception as error:
                failed.append(feature)
                errors[area_list.code_of(feature)] = error
                continue
            areas.append(area)
            if eu_code:
                eu_codes[area["CODICE"]] = eu_code
    return areas, failed, errors, eu_codes


def fetch_with_retries(portal, features):
    areas, failed, errors, eu_codes = fetch_areas(portal, features, MAX_WORKERS)
    for attempt in range(1, RETRY_ROUNDS + 1):
        if not failed:
            break
        logging.info(f"Retrying {len(failed)} areas ({attempt}/{RETRY_ROUNDS})")
        time.sleep(RETRY_PAUSE_SECONDS)
        more, failed, errors, more_codes = fetch_areas(portal, failed, RETRY_WORKERS)
        areas.extend(more)
        eu_codes.update(more_codes)
    return sorted(areas, key=lambda area: area["CODICE"]), errors, eu_codes


def describe(errors):
    shown = [f"{code} ({f'HTTP {error.status_code}' if isinstance(error, RequestError) else error})"
             for code, error in sorted(errors.items())[:20]]
    return ", ".join(shown) + (", ..." if len(errors) > 20 else "")


def unchanged(areas):
    try:
        with open(LATEST_JSON, "r", encoding="utf-8") as file:
            previous = json.load(file)
    except FileNotFoundError:
        return False
    current = json.loads(json.dumps(areas))
    return {area["CODICE"]: area for area in previous} == {area["CODICE"]: area for area in current}


def save(areas, timestamp):
    """Save areas and new database."""
    with open(f"{JSON_FOLDER}/{timestamp}.json", "w", encoding="utf-8") as file:
        json.dump(areas, file)
    with open(LATEST_JSON, "w", encoding="utf-8") as file:
        json.dump(areas, file)
    shutil.copy(LATEST_DB, f"{DB_FOLDER}/{timestamp}.db")


def save_eu_codes(found, listed=None):
    try:
        with open(EU_CODES_FILEPATH, "r", encoding="utf-8") as file:
            known = {int(code): eu_code for code, eu_code in json.load(file).items()}
    except FileNotFoundError:
        known = {}
    codes = {code: eu_code for code, eu_code in known.items() if listed is None or code in listed}
    codes.update(found)
    if listed is not None:
        logging.info(f"EU codes: {len(codes):,} of {len(listed):,} areas")
    if codes == known:
        return
    with open(EU_CODES_FILEPATH, "w", encoding="utf-8") as file:
        json.dump({str(code): codes[code] for code in sorted(codes)}, file, indent=1)


def update(portal, db, features, limit=None):
    """Insert features into the database."""
    if limit:
        features = features[:limit]
    logging.info(f"Fetching {len(features):,} areas")
    areas, errors, eu_codes = fetch_with_retries(portal, features)
    if errors:
        logging.warning(f"{len(errors)} areas failed after {RETRY_ROUNDS} retries: {describe(errors)}")
    if not areas:
        raise UpdateCancelled("Nessun'area disponibile - il Portale Acque potrebbe essere offline. Aggiornamento annullato!")
    if not limit and len(areas) < MIN_ANSWERED_SHARE * len(features):
        raise UpdateCancelled(f"Solo {len(areas)} aree su {len(features)} hanno risposto. Aggiornamento annullato!")
    listed = {area_list.code_of(feature) for feature in features}
    save_eu_codes(eu_codes, None if limit else listed)
    removed = set() if limit else db.codes() - listed
    if unchanged(areas) and not removed:
        logging.info("Nessuna modifica dall'ultimo aggiornamento: nulla da salvare.")
        return
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    db.save(areas, removed, timestamp)
    save(areas, timestamp)
    logging.info(f"Saved {len(areas):,} areas as {timestamp}" + (f", {len(removed)} removed" if removed else ""))
    if removed:
        logging.debug(f"  removed: {sorted(removed)}")


def main():
    parser = argparse.ArgumentParser(description="Update areas")
    parser.add_argument("--minify", action="store_true")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    logs.setup(args.verbose)

    portal = Portal()
    db = DatabaseManager(LATEST_DB)
    try:
        features = area_list.refresh(portal, db)
        if not args.minify:
            update(portal, db, features, limit=args.limit)
    finally:
        db.close()
        portal.close()


if __name__ == "__main__":
    try:
        main()
    except UpdateCancelled as error:
        logging.error(error)
        sys.exit(1)
    except Exception as error:
        logging.exception(f"An error occurred: {error}")
        sys.exit(1)
    logging.info("Done")
