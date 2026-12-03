"""Delen met vrienden.

1. Deelpakket: de app zelf als .zip (zonder jouw instellingen). Je vriend pakt hem uit
   en start DeckStudio.exe; die maakt zelf een snelkoppeling op zijn bureaublad.
2. Setup-bestand (.deckstudio): jouw knoppen, pagina's, achtergronden, geluiden en
   eigen widgets in één bestand. Importeren zet hem bij de presets (er wordt niets
   overschreven).
"""
import copy
import json
import os
import shutil
import sys
import zipfile

from . import config, plugins, presets, privacy

SETUP_EXT = ".deckstudio"
# Dingen die alleen bij jouw pc horen of persoonlijk zijn, gaan niet mee
PERSONAL = ("shortcut_name", "shortcut_icon", "shortcut_path", "weather_place",
            "sound_monitor_device", "sound_discord_device")

FRIEND_README = """DECK STUDIO - zelfgemaakte stream deck software
================================================

Starten
-------
1. Pak deze zip uit naar een vaste plek, bv. C:\\Users\\<jij>\\Deck Studio app
   (niet starten vanuit de zip zelf, en niet in de map Documenten\\Deck Studio:
   daar komen je instellingen).
2. Dubbelklik op DeckStudio.exe.
3. Windows kan "Windows heeft uw pc beveiligd" tonen, omdat de app niet uit de
   Microsoft Store komt. Klik op "Meer informatie" en dan "Toch uitvoeren".
4. Er komt vanzelf een snelkoppeling "Deck Studio" op je bureaublad.

Je instellingen, geluiden en eigen widgets komen in Documenten\\Deck Studio.

Updates
-------
Deck Studio zoekt zelf naar nieuwe versies (GitHub: bledaar/DeckStudio) en
installeert ze automatisch zodra de editor dicht is. Je instellingen blijven bewaard.
Uitzetten kan bij Instellingen -> Opstarten.

Een setup van een vriend gebruiken
----------------------------------
Instellingen -> Presets -> Setup importeren -> kies het .deckstudio-bestand.
Laad hem daarna bij "Opgeslagen presets".

Nodig: Windows 10 of 11.
"""


def _hide_profile(value):
    """C:\\Users\\<naam>\\... -> %USERPROFILE%\\... (zo staat je Windows-naam niet in een export,
    en werkt het pad ook op de pc van je vriend)."""
    home = os.path.expanduser("~")
    if isinstance(value, str) and home and home.lower() in value.lower():
        i = value.lower().index(home.lower())
        return value[:i] + "%USERPROFILE%" + value[i + len(home):]
    return value


def strip_private_links(cfg):
    """Persoonlijke dingen gaan nooit mee in een export:
    agendalinks (geheime links naar iemands agenda), to-do-items, je woonplaats bij
    weer-widgets en je Windows-gebruikersnaam in paden."""
    actions = []
    for page in cfg.get("pages", []):
        for b in page.get("buttons", []):
            actions += [b.get("action") or {}, (b.get("action") or {}).get("press") or {}]
    for k in cfg.get("settings", {}).get("knobs", []) or []:
        actions += [k, k.get("press") or {}]
    for a in actions:
        if a.get("type") == "calendar":
            a["urls"] = []
        if a.get("type") == "todo":
            a["items"] = []
        if a.get("type") == "weather":
            a.pop("place", None)
        for k in ("target", "with"):
            if k in a:
                a[k] = _hide_profile(a[k])
    return cfg


def _referenced(cfg):
    """Welke afbeeldingen, geluiden en eigen widgets gebruikt deze setup?"""
    assets_used, widgets_used = set(), set()
    s = cfg["settings"]
    for key in ("background", "app_bg"):
        if s.get(key):
            assets_used.add(s[key])
    for page in cfg["pages"]:
        for b in page["buttons"]:
            for icon in (b.get("icon"), (b.get("toggle") or {}).get("icon")):
                if icon and icon.get("kind") == "image":
                    assets_used.add(icon["asset"])
            for a in (b.get("action") or {}, (b.get("action") or {}).get("press") or {}):
                if a.get("type") == "sound" and a.get("asset"):
                    assets_used.add(a["asset"])
                if a.get("type") == "custom" and a.get("widget"):
                    widgets_used.add(a["widget"])
    return assets_used, widgets_used


def export_setup(cfg, dest):
    data = copy.deepcopy(cfg)
    for k in PERSONAL:
        data["settings"].pop(k, None)
    strip_private_links(data)
    text = json.dumps(data, indent=1, ensure_ascii=False)
    found = privacy.scan_text("setup", text, privacy.setup_patterns())
    if found:
        raise RuntimeError("Niet geëxporteerd: er zit iets persoonlijks in je setup ("
                           + "; ".join(f.split(": ", 1)[1] for f in found)
                           + "). Haal het uit je knoppen en probeer opnieuw.")
    assets_used, widgets_used = _referenced(data)
    if not dest.lower().endswith(SETUP_EXT):
        dest += SETUP_EXT
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("setup.json", text)
        for a in assets_used:
            p = os.path.join(config.ASSET_DIR, os.path.basename(a))
            if os.path.exists(p):
                z.write(p, "assets/" + os.path.basename(a))
        for w in widgets_used:
            p = os.path.join(plugins.PLUGIN_DIR, os.path.basename(w))
            if os.path.exists(p):
                z.write(p, "widgets/" + os.path.basename(w))
    return {"path": dest, "assets": len(assets_used), "widgets": len(widgets_used),
            "size_kb": round(os.path.getsize(dest) / 1024)}


def inspect_setup(src):
    """Wat zit erin? (voordat je importeert)"""
    with zipfile.ZipFile(src) as z:
        names = z.namelist()
        data = json.loads(z.read("setup.json").decode("utf-8"))
    return {"pages": [p.get("name", "?") for p in data.get("pages", [])],
            "widgets": [n[8:] for n in names if n.startswith("widgets/") and n.endswith(".py")],
            "assets": sum(1 for n in names if n.startswith("assets/"))}


def import_setup(src, current_cfg, name, allow_widgets):
    """Zet de setup bij de presets. Eigen widgets (= code) alleen als allow_widgets."""
    with zipfile.ZipFile(src) as z:
        data = json.loads(z.read("setup.json").decode("utf-8"))
        for n in z.namelist():
            base = os.path.basename(n)
            if not base or ".." in n:
                continue
            if n.startswith("assets/"):
                target = os.path.join(config.ASSET_DIR, base)
                if not os.path.exists(target):
                    with open(target, "wb") as f:
                        f.write(z.read(n))
            elif n.startswith("widgets/") and base.endswith(".py") and allow_widgets:
                plugins.ensure_examples()
                target = os.path.join(plugins.PLUGIN_DIR, base)
                content = z.read(n)
                if os.path.exists(target):
                    with open(target, "rb") as f:
                        same = f.read() == content
                    if same:
                        continue
                    target = os.path.join(plugins.PLUGIN_DIR, base[:-3] + "_geimporteerd.py")
                    _rename_widget(data, base, os.path.basename(target))
                with open(target, "wb") as f:
                    f.write(content)
    # lokale instellingen van deze pc behouden
    for k in PERSONAL:
        data.setdefault("settings", {})[k] = current_cfg["settings"].get(k)
    data = config._merge_defaults(data)
    return presets.save(data, name)


def _rename_widget(cfg, old, new):
    for page in cfg.get("pages", []):
        for b in page.get("buttons", []):
            a = b.get("action") or {}
            if a.get("type") == "custom" and a.get("widget") == old:
                a["widget"] = new


def app_folder():
    """Map met DeckStudio.exe (in de .exe zelf, of dist\\DeckStudio tijdens het ontwikkelen)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    d = os.path.join(here, "dist", "DeckStudio")
    if not os.path.exists(os.path.join(d, "DeckStudio.exe")):
        raise RuntimeError("Bouw eerst de .exe (bouw-exe.bat), dan kan ik hem inpakken")
    return d


def _source_root():
    """Projectmap met de broncode, als we die hebben (dan bouwen we een verse .exe)."""
    if os.environ.get("DECKSTUDIO_SRC"):
        return os.environ["DECKSTUDIO_SRC"]
    if not getattr(sys, "frozen", False):
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return None


def fresh_build():
    """Bouwt een verse .exe met de nieuwste code in een aparte map
    (de .exe die nu draait kan niet vervangen worden terwijl hij open staat)."""
    import subprocess
    import tempfile
    root = _source_root()
    py = os.path.join(root or "", ".venv", "Scripts", "python.exe")
    if not root or not os.path.exists(py):
        return None
    dist = os.path.join(tempfile.gettempdir(), "DeckStudio-deelpakket", "dist")
    r = subprocess.run([py, os.path.join(root, "tools", "build.py"), dist], cwd=root, capture_output=True,
                       text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode != 0:
        raise RuntimeError("Verse .exe bouwen mislukt: " + (r.stdout + r.stderr)[-600:])
    return os.path.join(dist, "DeckStudio")


ZIP_ROOT = "Deck Studio app"   # niet 'Deck Studio': zo heet de map met je instellingen al


def make_share_package(dest, src=None):
    """Pakt de app (zonder jouw instellingen) in één zip voor vrienden (en voor releases).
    Op de pc met de broncode wordt eerst een verse .exe gebouwd, zodat je vrienden
    ook je nieuwste aanpassingen krijgen."""
    src = src or fresh_build() or app_folder()
    if not dest.lower().endswith(".zip"):
        dest += ".zip"
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.writestr(f"{ZIP_ROOT}/LEES MIJ.txt", FRIEND_README)
        for root, _, files in os.walk(src):
            for f in files:
                full = os.path.join(root, f)
                z.write(full, os.path.join(ZIP_ROOT, os.path.relpath(full, src)))
    found = privacy.scan_zip(dest)
    if found:
        os.remove(dest)
        raise RuntimeError("Deelpakket niet gemaakt: er zat iets persoonlijks in ("
                           + "; ".join(found[:3]) + ")")
    return {"path": dest, "size_mb": round(os.path.getsize(dest) / 1024 / 1024, 1)}
