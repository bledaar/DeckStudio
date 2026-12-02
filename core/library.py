"""Je bibliotheek: opgeslagen knoppen, pagina's en kleurthema's.

Staat los van je instellingen (Documenten\\Deck Studio\\bibliotheek.json), zodat
je opgeslagen knoppen niet verdwijnen als je een volledige setup-preset laadt.
"""
import copy
import json
import os
import threading
import time

from . import config

LIB_PATH = os.path.join(config.DATA_DIR, "bibliotheek.json")
KINDS = ("buttons", "pages", "themes")
_lock = threading.Lock()


def get():
    with _lock:
        try:
            with open(LIB_PATH, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            data = {}
    for k in KINDS:
        data.setdefault(k, [])
    return data


def _write(data):
    tmp = LIB_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    os.replace(tmp, LIB_PATH)


def add(kind, item):
    """Voegt iets toe (of vervangt het als de naam al bestaat). Geeft de hele bibliotheek terug."""
    if kind not in KINDS:
        raise ValueError(f"Onbekende soort: {kind}")
    name = (item.get("name") or "").strip()[:60]
    if not name:
        raise ValueError("Geef het een naam")
    data = get()
    item = copy.deepcopy(item)
    item["name"] = name
    item["saved"] = time.time()
    existing = next((x for x in data[kind] if x["name"].lower() == name.lower()), None)
    item["id"] = existing["id"] if existing else config.new_id()
    data[kind] = [x for x in data[kind] if x is not existing] + [item]
    with _lock:
        _write(data)
    return data


def remove(kind, item_id):
    data = get()
    data[kind] = [x for x in data.get(kind, []) if x.get("id") != item_id]
    with _lock:
        _write(data)
    return data
