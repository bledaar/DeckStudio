"""Geïnstalleerde apps en browsers vinden, en ze openen.

Apps uit de Microsoft Store (zoals Claude en Spotify) hebben geen gewoon .exe-pad.
Die openen we via hun 'AppID', net zoals het Startmenu dat doet.
"""
import json
import os
import subprocess

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_cache = None

LOCAL = os.environ.get("LOCALAPPDATA", "")
PF = os.environ.get("ProgramFiles", r"C:\Program Files")
PF86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")

BROWSER_CANDIDATES = {
    "Opera GX": [os.path.join(LOCAL, r"Programs\Opera GX\opera.exe")],
    "Opera": [os.path.join(LOCAL, r"Programs\Opera\opera.exe")],
    "Chrome": [os.path.join(PF, r"Google\Chrome\Application\chrome.exe"),
               os.path.join(PF86, r"Google\Chrome\Application\chrome.exe")],
    "Edge": [os.path.join(PF86, r"Microsoft\Edge\Application\msedge.exe")],
    "Firefox": [os.path.join(PF, r"Mozilla Firefox\firefox.exe")],
    "Brave": [os.path.join(LOCAL, r"BraveSoftware\Brave-Browser\Application\brave.exe")],
}


def list_browsers():
    found = {}
    for name, paths in BROWSER_CANDIDATES.items():
        for p in paths:
            if os.path.exists(p):
                found[name] = p
                break
    return found


def list_start_apps(refresh=False):
    """Alle apps uit het Startmenu: [{"name": ..., "id": ...}]."""
    global _cache
    if _cache is not None and not refresh:
        return _cache
    out = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | Select-Object Name, AppID | ConvertTo-Json -Compress"],
        capture_output=True, text=True, encoding="utf-8", creationflags=_NO_WINDOW, timeout=30)
    data = json.loads(out.stdout or "[]")
    if isinstance(data, dict):
        data = [data]
    apps = [{"name": a["Name"], "id": a["AppID"]} for a in data
            if a.get("AppID") and not a["AppID"].lower().startswith(("http://", "https://"))]
    _cache = sorted(apps, key=lambda a: a["name"].lower())
    return _cache


def open_target(target, with_program=None):
    """Opent een website, bestand, programma of Startmenu-app."""
    target = os.path.expandvars((target or "").strip())   # %USERPROFILE% uit gedeelde setups
    with_program = os.path.expandvars(with_program) if with_program else with_program
    if not target:
        raise RuntimeError("Niets ingevuld om te openen")
    if with_program:
        subprocess.Popen([with_program, target], creationflags=_NO_WINDOW)
    elif target.lower().startswith("app:"):
        subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + target[4:]], creationflags=_NO_WINDOW)
    else:
        os.startfile(target)  # websites, bestanden, programma's en links als spotify:
