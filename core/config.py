"""Opslaan en laden van alle instellingen.

Alles staat in Documenten\\Deck Studio, zodat je instellingen blijven bestaan
als je de app opnieuw bouwt of verplaatst.

Waarom niet in AppData? Programma's die gestart worden vanuit een 'verpakte'
Windows-app (zoals de Claude-app) krijgen een afgeschermde kopie van AppData.
Dan zou de app soms andere instellingen zien dan wanneer jij hem via de
snelkoppeling start. De map Documenten heeft dat probleem niet.
"""
import copy
import ctypes
import json
import os
import shutil
import sys
import threading
import uuid

APP_NAME = "DeckStudio"


def _documents_dir():
    """De echte map Documenten (ook als die bv. naar OneDrive verplaatst is)."""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0 and buf.value:  # 5 = CSIDL_PERSONAL
            return buf.value
    except Exception:
        pass
    return os.path.join(os.path.expanduser("~"), "Documents")


DATA_DIR = os.path.join(_documents_dir(), "Deck Studio")
OLD_DATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP_NAME)
ASSET_DIR = os.path.join(DATA_DIR, "assets")
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")

# Eenmalig: oude gegevens uit AppData meenemen naar de nieuwe plek
if not os.path.exists(CONFIG_PATH) and os.path.exists(os.path.join(OLD_DATA_DIR, "config.json")):
    shutil.copytree(OLD_DATA_DIR, DATA_DIR, dirs_exist_ok=True)

os.makedirs(ASSET_DIR, exist_ok=True)

_lock = threading.RLock()


def new_id():
    return uuid.uuid4().hex[:10]


def empty_button():
    return {
        "label": "",
        "show_label": True,
        "span": 1,             # hoeveel vakjes breed (bv. 3 voor de nu-aan-het-spelen-banner)
        "rows": 1,             # hoeveel vakjes hoog (bv. 2 voor een to-do-lijstje)
        "icon": None,         # {"kind": "image", "asset": "..."} of {"kind": "emoji", "value": "🎵"}
        "bg": "#1f2335",
        "fg": "#ffffff",
        "action": {"type": "none"},
        "toggle": {"enabled": False, "label": "", "icon": None, "bg": "#c0392b"},
    }


def preset_buttons():
    """Een paar voorbeeldknoppen zodat je meteen iets ziet."""
    b = [empty_button() for _ in range(24)]

    b[0].update(label="Mute", icon={"kind": "emoji", "value": "🎙️"}, bg="#5865F2",
                action={"type": "discord_mute"},
                toggle={"enabled": True, "label": "Gemute", "icon": {"kind": "emoji", "value": "🔇"}, "bg": "#c0392b"})
    b[1].update(label="Deafen", icon={"kind": "emoji", "value": "🎧"}, bg="#5865F2",
                action={"type": "discord_deafen"},
                toggle={"enabled": True, "label": "Deafened", "icon": {"kind": "emoji", "value": "🙉"}, "bg": "#c0392b"})
    b[2].update(label="Vorige", icon={"kind": "emoji", "value": "⏮️"}, bg="#1DB954",
                action={"type": "media", "key": "prev"})
    b[3].update(label="", show_label=False, bg="#121212",
                action={"type": "now_playing"})
    b[4].update(label="Volgende", icon={"kind": "emoji", "value": "⏭️"}, bg="#1DB954",
                action={"type": "media", "key": "next"})
    b[5].update(label="Stop sounds", icon={"kind": "emoji", "value": "⏹️"}, bg="#e67e22",
                action={"type": "stop_sounds"})
    return b


DEFAULT_CONFIG = {
    "version": 1,
    "settings": {
        "cols": 6,
        "rows": 4,
        "screen": "800x480",
        "background": None,            # asset id
        "background_dim": 0.25,        # 0..1 donkerder maken
        "button_opacity": 0.85,        # 0..1
        "corner_radius": 14,
        "discord_mute_keys": "ctrl+shift+f13",
        "discord_deafen_keys": "ctrl+shift+f14",
        "sound_monitor_device": None,   # jouw koptelefoon (None = standaard)
        "sound_discord_device": None,   # bv. "CABLE Input (VB-Audio Virtual Cable)"
        "sound_volume": 0.8,            # oud, alleen nog als startwaarde voor de twee hieronder
        "sound_volume_me": 0.8,         # hoe hard jij de geluiden hoort
        "sound_volume_call": 0.8,       # hoe hard de mensen in de call ze horen
        "knobs": [
            {"name": "Draaiknop 1", "type": "app_volume", "app": "Spotify.exe", "step": 4,
             "press": {"type": "media", "key": "play_pause"}},
            {"name": "Draaiknop 2", "type": "none", "app": "", "step": 4,
             "press": {"type": "none"}},
        ],
        "weather_place": None,          # {"name", "lat", "lon"}: alleen gebruikt als er een weer-widget staat
        "app_bg": None,                 # achtergrondafbeelding van het Deck Studio-venster
        "app_bg_color": "#0f111a",
        "app_bg_dim": 0.55,
        "app_accent": "#7c6cff",
        "saved_backgrounds": [],        # zelfgemaakte achtergronden (kleurverlopen)
        "shortcut_auto": True,          # snelkoppeling automatisch bijhouden
        "autostart": True,              # helper starten met Windows
        "auto_update": True,            # nieuwe versies van GitHub automatisch installeren
        "shortcut_name": "Deck Studio",
        "shortcut_icon": None,          # asset id van het logo
        "shortcut_path": None,          # waar de laatste snelkoppeling staat
    },
    "pages": [],
}


def _default():
    cfg = copy.deepcopy(DEFAULT_CONFIG)
    cfg["pages"] = [{"id": new_id(), "name": "Hoofdpagina", "buttons": preset_buttons()}]
    return cfg


def _merge_defaults(cfg):
    """Vult ontbrekende velden aan (handig na een update van de app)."""
    base = copy.deepcopy(DEFAULT_CONFIG["settings"])
    base.update(cfg.get("settings", {}))
    cfg["settings"] = base
    if not cfg.get("pages"):
        cfg["pages"] = _default()["pages"]
    size = base["cols"] * base["rows"]
    for page in cfg["pages"]:
        page.setdefault("id", new_id())
        page.setdefault("name", "Pagina")
        btns = page.setdefault("buttons", [])
        for i, btn in enumerate(btns):
            full = empty_button()
            full.update(btn)
            t = empty_button()["toggle"]
            t.update(full.get("toggle") or {})
            full["toggle"] = t
            btns[i] = full
        while len(btns) < size:
            btns.append(empty_button())
    return cfg


def load():
    with _lock:
        if os.path.exists(CONFIG_PATH):
            try:
                with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                    return _merge_defaults(json.load(f))
            except (OSError, ValueError):
                # Kapot bestand: bewaar een kopie en begin opnieuw.
                try:
                    os.replace(CONFIG_PATH, CONFIG_PATH + ".kapot")
                except OSError:
                    pass
        cfg = _default()
        save(cfg)
        return cfg


def save(cfg):
    with _lock:
        tmp = CONFIG_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
        os.replace(tmp, CONFIG_PATH)


def resource_path(*parts):
    """Pad naar meegeleverde bestanden (zoals web/), werkt ook in de .exe.
    Draait de .exe de broncode (live updates), dan komen ze uit de projectmap."""
    if os.environ.get("DECKSTUDIO_SRC"):
        return os.path.join(os.environ["DECKSTUDIO_SRC"], *parts)
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, *parts)
