import collections
import json
import logging
import math
import os
import statistics
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from .config import (LAYERS, MAX_REMOVED_SHARE, MINIFIED_FILEPATH, RETRY_PAUSE_SECONDS, RETRY_ROUNDS, RETRY_WORKERS,
                    SIMPLIFY_INTERVAL_METRES)
from .utilities import get_regione

REGIONS_WITH_LAYER = {region for _, region in LAYERS.values()}


def code_of(feature):
    return feature["properties"]["CODICE"]


def load():
    if not os.path.exists(MINIFIED_FILEPATH):
        return []
    with open(MINIFIED_FILEPATH, "r", encoding="utf-8") as file:
        return json.load(file)["features"]


def write(features):
    lines = ",\n".join(json.dumps(feature, separators=(",", ":")) for feature in features)
    with open(MINIFIED_FILEPATH, "w", encoding="utf-8") as file:
        file.write('{"type":"FeatureCollection", "features": [\n' + lines + "\n]}")


def simplify(features):
    for feature in features:
        feature.pop("id", None)
        feature["properties"].pop("TYPE", None)
    with tempfile.TemporaryDirectory() as folder:
        source = os.path.join(folder, "features.json")
        target = os.path.join(folder, "simplified.json")
        with open(source, "w", encoding="utf-8") as file:
            json.dump({"type": "FeatureCollection", "features": features}, file)
        result = subprocess.run(
            ["mapshaper", "-i", source, "-snap", "-simplify", "weighted", f"interval={SIMPLIFY_INTERVAL_METRES}",
             "keep-shapes", "-o", target],
            capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"mapshaper failed: {result.stderr.strip()}")
        with open(target, "r", encoding="utf-8") as file:
            return json.load(file)["features"]


def points(coordinates):
    if isinstance(coordinates[0], (int, float)):
        return [coordinates]
    return [point for part in coordinates for point in points(part)]


def centre(feature):
    found = points(feature["geometry"]["coordinates"])
    return sum(p[0] for p in found) / len(found), sum(p[1] for p in found) / len(found)


def distance_km(a, b):
    (x1, y1), (x2, y2) = a, b
    return math.hypot((x1 - x2) * 111.32 * math.cos(math.radians(y1)), (y1 - y2) * 111.32)


def fetch_places(portal, codes):
    def place(code):
        area = portal.area(code).get("areaBalneazioneBean")
        if not area:
            return code, None
        return code, ((area.get("comune"), area.get("siglaProvincia")), get_regione(area.get("siglaProvincia")))

    places, missing = {}, list(codes)
    for attempt in range(RETRY_ROUNDS + 1):
        if attempt:
            time.sleep(RETRY_PAUSE_SECONDS)
        failed = []
        with ThreadPoolExecutor(max_workers=RETRY_WORKERS) as executor:
            futures = {executor.submit(place, code): code for code in missing}
            for future in as_completed(futures):
                try:
                    code, found = future.result()
                except Exception:
                    failed.append(futures[future])
                    continue
                if found:
                    places[code] = found
        missing = failed
        if not missing:
            break
    return places


def collect_copies(layers):
    copies = collections.defaultdict(list)
    for name, features in layers.items():
        region = LAYERS[name][1]
        for feature in features:
            copies[code_of(feature)].append((region, feature))
    return copies


def candidate_shapes(copies, known):
    candidates = {}
    for code, found in copies.items():
        if code not in known:
            continue
        region = known[code][1]
        if region in REGIONS_WITH_LAYER:
            found = [(layer_region, feature) for layer_region, feature in found if layer_region == region]
        shapes = list({json.dumps(feature["geometry"], sort_keys=True): feature for _, feature in found}.values())
        if shapes:
            candidates[code] = shapes
    return candidates


def anchors_of(candidates, known):
    found = collections.defaultdict(list)
    for code, shapes in candidates.items():
        if len(shapes) == 1:
            comune = known[code][0]
            found[comune].append(centre(shapes[0]))
            found[comune[1]].append(centre(shapes[0]))
    return {place: (statistics.median(p[0] for p in centres), statistics.median(p[1] for p in centres))
            for place, centres in found.items()}


def choose(candidates, known, listed_by_code):
    anchors = anchors_of(candidates, known)
    chosen, unclear = {}, []
    for code, shapes in candidates.items():
        anchor = anchors.get(known[code][0]) or anchors.get(known[code][0][1])
        if len(shapes) == 1:
            chosen[code] = shapes[0]
        elif anchor or code in listed_by_code:
            anchor = anchor or centre(listed_by_code[code])
            chosen[code] = min(shapes, key=lambda feature: distance_km(centre(feature), anchor))
        else:
            unclear.append(code)
    return chosen, unclear


def refresh(portal, db):
    listed = load()
    logging.info(f"Downloading {len(LAYERS)} regional layers")
    layers, failed = portal.layers()
    if failed:
        logging.warning(f"Layers not downloaded ({', '.join(sorted(failed))}): keeping the current list of areas")
        return listed
    listed_by_code = {code_of(feature): feature for feature in listed}
    copies = collect_copies(layers)
    known = db.places()
    unknown = [code for code in copies if code not in known]
    if unknown:
        logging.info(f"Checking {len(unknown)} areas not in the database")
    known.update(fetch_places(portal, unknown))
    chosen, unclear = choose(candidate_shapes(copies, known), known, listed_by_code)
    if unclear:
        logging.warning(f"{len(unclear)} new areas have different shapes in different layers, not added: {sorted(unclear)}")
    removed = sorted(set(listed_by_code) - set(chosen))
    if len(removed) > MAX_REMOVED_SHARE * len(listed):
        logging.error(f"{len(removed)} areas would leave the list: keeping the current list of areas")
        return listed
    logging.info(f"Simplifying {len(chosen):,} shapes")
    simplified = {code_of(feature): feature for feature in simplify(sorted(chosen.values(), key=code_of))}
    refreshed, redrawn = [], []
    for feature in listed:
        code = code_of(feature)
        if code not in chosen:
            continue
        if simplified[code]["geometry"] == feature["geometry"]:
            refreshed.append(feature)
        else:
            refreshed.append(simplified[code])
            redrawn.append(code)
    added = sorted(set(chosen) - set(listed_by_code))
    refreshed += [simplified[code] for code in added]
    if added or removed or redrawn:
        write(refreshed)
        logging.info(f"List of areas: {len(added)} added, {len(removed)} removed, {len(redrawn)} redrawn")
        for label, codes in (("added", added), ("removed", removed), ("redrawn", sorted(redrawn))):
            if codes:
                logging.debug(f"  {label}: {codes}")
    else:
        logging.info("List of areas: no change")
    return refreshed
