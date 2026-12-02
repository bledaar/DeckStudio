"""Presets: je hele setup (pagina's, knoppen, uiterlijk) opslaan onder een naam.

Ze staan als losse bestanden in Documenten\\Deck Studio\\presets. Afbeeldingen en
geluiden blijven in de assets-map staan, dus een preset is maar een paar kB.
Instellingen die bij deze pc horen (snelkoppeling) worden niet mee opgeslagen.
"""
import copy
import json
import os
import re
import time

from . import config

PRESET_DIR = os.path.join(config.DATA_DIR, "presets")
os.makedirs(PRESET_DIR, exist_ok=True)
KEEP_LOCAL = ("shortcut_name", "shortcut_icon", "shortcut_path")


def _file(name):
    safe = re.sub(r'[\\/:*?"<>|]', "", name).strip()[:60]
    if not safe:
        raise ValueError("Geef de preset een naam")
    return os.path.join(PRESET_DIR, safe + ".json"), safe


def list_presets():
    out = []
    for f in os.listdir(PRESET_DIR):
        if f.endswith(".json"):
            p = os.path.join(PRESET_DIR, f)
            try:
                with open(p, encoding="utf-8") as fh:
                    meta = json.load(fh).get("meta", {})
            except (OSError, ValueError):
                meta = {}
            out.append({"name": f[:-5], "saved": meta.get("saved", os.path.getmtime(p)),
                        "pages": meta.get("pages", 0)})
    return sorted(out, key=lambda x: -x["saved"])


def save(cfg, name):
    path, safe = _file(name)
    data = copy.deepcopy(cfg)
    for k in KEEP_LOCAL:
        data["settings"].pop(k, None)
    data["meta"] = {"saved": time.time(), "pages": len(data.get("pages", []))}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    return safe


def load(cfg, name):
    """Geeft een nieuwe config terug: de preset, maar met de lokale instellingen van nu."""
    path, _ = _file(name)
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    data.pop("meta", None)
    for k in KEEP_LOCAL:
        data.setdefault("settings", {})[k] = cfg["settings"].get(k)
    return config._merge_defaults(data)


def delete(name):
    path, _ = _file(name)
    if os.path.exists(path):
        os.remove(path)
