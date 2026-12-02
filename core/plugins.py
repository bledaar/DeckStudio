"""Eigen widgets: één Python-bestand per widget in Documenten\\Deck Studio\\widgets.

Zo ziet een widget eruit (zie ook WIDGETS-MAKEN.md):

    WIDGET = {
        "name": "Aftellen",            # naam in de widget-galerij
        "icon": "⏳",                   # emoji voor in de galerij
        "span": 2, "rows": 1,          # standaardgrootte op het deck (vakjes)
        "refresh": 60,                 # om de hoeveel seconden data() opnieuw draait
        "settings": [                  # instellingen die je per knop invult in de app
            {"key": "titel", "label": "Waarvoor?", "type": "text", "default": "Kerstvakantie"},
        ],
        "template": "<div class='big'>{dagen}</div><div class='sub'>dagen tot {titel}</div>",
    }

    def data(settings):
        return {"dagen": 23, "titel": settings["titel"]}

In de template vervang je {naam} door een waarde uit data(). Extra's:
    {bar:naam}  -> een balkje (waarde 0-100)
    {img:naam}  -> een afbeelding (waarde = data:-URL of http(s)-link)
"""
import importlib.util
import os
import re
import subprocess
import sys
import time
import traceback

from . import config

PLUGIN_DIR = os.path.join(config.DATA_DIR, "widgets")
_cache = {}          # id -> {"mtime", "module", "error"}

SETTING_TYPES = ("text", "number", "date", "color", "select", "checkbox")


EXAMPLES = {
    "aftellen.py": '''"""Voorbeeld-widget: dagen tot een datum (vakantie, verjaardag, examens...)."""
import datetime

WIDGET = {
    "name": "Aftellen",
    "icon": "⏳",
    "span": 2, "rows": 1,
    "refresh": 600,
    "settings": [
        {"key": "titel", "label": "Waarvoor?", "type": "text", "default": "Kerstvakantie"},
        {"key": "datum", "label": "Datum", "type": "date", "default": "2026-12-19"},
    ],
    "template": """
        <div class='big'>{dagen}</div>
        <div class='sub'>{tekst}</div>
    """,
}


def data(s):
    doel = datetime.date.fromisoformat(s["datum"])
    dagen = (doel - datetime.date.today()).days
    if dagen > 1:
        tekst = f"dagen tot {s['titel']}"
    elif dagen == 1:
        tekst = f"dag tot {s['titel']}!"
    elif dagen == 0:
        tekst = f"{s['titel']} is VANDAAG 🎉"
    else:
        tekst = f"dagen geleden: {s['titel']}"
    return {"dagen": abs(dagen), "tekst": tekst}
''',
    "citaat.py": '''"""Voorbeeld-widget: elke dag een ander citaat (uit je eigen lijstje)."""
import datetime

WIDGET = {
    "name": "Citaat van de dag",
    "icon": "💬",
    "span": 3, "rows": 1,
    "refresh": 3600,
    "settings": [
        {"key": "citaten", "label": "Citaten (één per regel)", "type": "text",
         "default": "Gewoon doen.|Klein beginnen is ook beginnen.|Eerst werken, dan gamen."},
    ],
    "template": "<div class='mid'>“{citaat}”</div>",
}


def data(s):
    lijst = [c.strip() for c in s["citaten"].replace("\\n", "|").split("|") if c.strip()]
    if not lijst:
        return {"citaat": "Voeg citaten toe bij de instellingen van deze knop"}
    dag = datetime.date.today().toordinal()
    return {"citaat": lijst[dag % len(lijst)]}
''',
    "pc_aan_sinds.py": '''"""Voorbeeld-widget: hoe lang staat je pc al aan? (met een balkje tot je doel)"""
import ctypes

WIDGET = {
    "name": "Pc staat aan",
    "icon": "⏱️",
    "span": 2, "rows": 1,
    "refresh": 30,
    "settings": [
        {"key": "doel", "label": "Pauze nemen na (uur)", "type": "number", "default": 3},
    ],
    "template": """
        <div class='row'><span class='mid'>⏱️ {tijd}</span></div>
        {bar:procent}
        <div class='sub dim'>{hint}</div>
    """,
}


def data(s):
    ms = ctypes.windll.kernel32.GetTickCount64()
    minuten = ms // 60000
    uren, rest = divmod(minuten, 60)
    doel = max(0.1, float(s.get("doel") or 3))
    procent = min(100, round(minuten / (doel * 60) * 100))
    hint = "Tijd voor een pauze! ☕" if procent >= 100 else f"pauze na {doel:g} uur"
    return {"tijd": f"{uren}u {rest:02d}m", "procent": procent, "hint": hint}
''',
}

TEMPLATE = '''"""{name}: mijn eigen widget.

Pas hieronder WIDGET en data() aan, sla op (Ctrl+S), en klik in Deck Studio
op 'Widgets herladen'. Uitleg: zie WIDGETS-MAKEN.md in je projectmap.
"""
import datetime

WIDGET = {{
    "name": "{name}",
    "icon": "✨",
    "span": 2, "rows": 1,          # grootte op het deck in vakjes (breed, hoog)
    "refresh": 5,                  # data() draait elke 5 seconden
    "settings": [
        # Deze velden vul je per knop in, in de app. Types: text, number, date, color, select, checkbox
        {{"key": "naam", "label": "Jouw naam", "type": "text", "default": "daar"}},
    ],
    # {{iets}} wordt vervangen door de waarde uit data(). Klassen: big, mid, sub, dim, row
    "template": """
        <div class='mid'>Hoi {{naam}} 👋</div>
        <div class='big'>{{tijd}}</div>
        <div class='sub dim'>{{dag}}</div>
    """,
}}


def data(settings):
    nu = datetime.datetime.now()
    dagen = ["maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag"]
    return {{
        "naam": settings["naam"],
        "tijd": nu.strftime("%H:%M:%S"),
        "dag": dagen[nu.weekday()],
    }}
'''


def ensure_examples():
    """Maakt de map aan en zet er de eerste keer de voorbeelden in."""
    first = not os.path.isdir(PLUGIN_DIR)
    os.makedirs(PLUGIN_DIR, exist_ok=True)
    if first:
        for name, code in EXAMPLES.items():
            with open(os.path.join(PLUGIN_DIR, name), "w", encoding="utf-8") as f:
                f.write(code)


def _load(path):
    """Laadt een widget-bestand (opnieuw als het veranderd is)."""
    wid = os.path.basename(path)
    mtime = os.path.getmtime(path)
    c = _cache.get(wid)
    if c and c["mtime"] == mtime:
        return c
    try:
        spec = importlib.util.spec_from_file_location(f"deckwidget_{re.sub(r'\\W', '_', wid)}", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        info = getattr(mod, "WIDGET", None)
        if not isinstance(info, dict) or not callable(getattr(mod, "data", None)):
            raise ValueError("Het bestand moet WIDGET = {...} en een functie data(settings) hebben")
        c = {"mtime": mtime, "module": mod, "error": None}
    except Exception as exc:
        c = {"mtime": mtime, "module": None, "error": f"{exc.__class__.__name__}: {exc}"}
    _cache[wid] = c
    return c


def list_widgets():
    ensure_examples()
    out = []
    for f in sorted(os.listdir(PLUGIN_DIR)):
        if not f.endswith(".py") or f.startswith("_"):
            continue
        c = _load(os.path.join(PLUGIN_DIR, f))
        info = getattr(c["module"], "WIDGET", {}) if c["module"] else {}
        out.append({
            "id": f, "error": c["error"],
            "name": info.get("name", f[:-3]), "icon": info.get("icon", "🧩"),
            "span": int(info.get("span", 2)), "rows": int(info.get("rows", 1)),
            "refresh": max(1, int(info.get("refresh", 30))),
            "settings": [x for x in info.get("settings", []) if x.get("type", "text") in SETTING_TYPES],
            "template": info.get("template", "{tekst}"),
        })
    return out


def run(wid, settings):
    """Voert data() van een widget uit. Fouten komen netjes terug als tekst."""
    path = os.path.join(PLUGIN_DIR, os.path.basename(wid))
    if not os.path.exists(path):
        return {"__error": "Widget-bestand niet gevonden"}
    c = _load(path)
    if c["error"]:
        return {"__error": c["error"]}
    info = c["module"].WIDGET
    s = {x["key"]: x.get("default") for x in info.get("settings", [])}
    s.update(settings or {})
    t = time.time()
    try:
        result = c["module"].data(s)
        if not isinstance(result, dict):
            raise TypeError("data() moet een dict teruggeven, bv. {'tekst': 'hoi'}")
        return {k: v for k, v in result.items()} | {"__ms": round((time.time() - t) * 1000)}
    except Exception as exc:
        tb = traceback.extract_tb(exc.__traceback__)
        line = next((fr.lineno for fr in reversed(tb) if fr.filename == path), None)
        return {"__error": f"{exc.__class__.__name__}: {exc}" + (f" (regel {line})" if line else "")}


def create(name):
    """Maakt een nieuw widget-bestand op basis van het sjabloon en geeft het pad terug."""
    ensure_examples()
    name = (name or "").strip() or "Mijn widget"
    base = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "widget"
    path = os.path.join(PLUGIN_DIR, base + ".py")
    n = 2
    while os.path.exists(path):
        path = os.path.join(PLUGIN_DIR, f"{base}_{n}.py"); n += 1
    with open(path, "w", encoding="utf-8") as f:
        f.write(TEMPLATE.format(name=name.replace('"', "'")))
    return path


def open_in_editor(path):
    """Opent het bestand in VS Code (of Kladblok). Nooit dubbelklikken: dan zou Windows
    het Python-bestand misschien uitvoeren in plaats van openen."""
    local = os.environ.get("LOCALAPPDATA", "")
    for code in (os.path.join(local, r"Programs\Microsoft VS Code\Code.exe"),
                 os.path.join(os.environ.get("ProgramFiles", ""), r"Microsoft VS Code\Code.exe")):
        if os.path.exists(code):
            subprocess.Popen([code, path], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return "VS Code"
    subprocess.Popen(["notepad.exe", path])
    return "Kladblok"


def open_folder():
    ensure_examples()
    os.startfile(PLUGIN_DIR)
