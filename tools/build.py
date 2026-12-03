"""Bouwt DeckStudio.exe met PyInstaller.

    python tools\\build.py                 -> dist\\DeckStudio\\DeckStudio.exe
    python tools\\build.py <map>           -> <map>\\DeckStudio\\DeckStudio.exe (bv. voor het deelpakket)

Wordt gebruikt door bouw-exe.bat en door 'Deelpakket maken' in de app.
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

HIDDEN = ["winrt.windows.media.control", "winrt.windows.storage.streams", "winrt.windows.foundation",
          "winrt.windows.foundation.collections", "runpy", "importlib.machinery",
          "pystray", "pystray._win32", "winreg",
          # stdlib-modules die eigen widgets vaak gebruiken
          "random", "statistics", "urllib.request", "csv", "calendar", "zoneinfo", "uuid"]
# agenda-widget (worden pas binnen een functie geïmporteerd, dus PyInstaller ziet ze niet vanzelf)
COLLECT = ["icalendar", "recurring_ical_events", "x_wr_timezone", "dateutil", "tzdata"]
WEB_FILES = ["index.html", "app.js", "style.css"]


def build(dist=None, quiet=False):
    dist = dist or os.path.join(ROOT, "dist")
    work = os.path.join(os.path.dirname(dist) if dist != os.path.join(ROOT, "dist") else ROOT, "build")
    if not os.path.exists(os.path.join(ROOT, "icon.ico")):
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "maak_icoon.py")], check=True)
    args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--windowed", "--name", "DeckStudio",
            "--icon", os.path.join(ROOT, "icon.ico"),
            "--distpath", dist, "--workpath", work, "--specpath", work,
            "--collect-submodules", "pycaw", "--collect-submodules", "comtypes"]
    # Alleen deze bestanden uit web/ gaan mee (geen testbestanden of andere losse spullen)
    for f in WEB_FILES:
        args += ["--add-data", f"{os.path.join(ROOT, 'web', f)};web"]
    for pkg in COLLECT:
        args += ["--collect-submodules", pkg]
    args += ["--collect-data", "tzdata", "--collect-data", "icalendar"]
    for h in HIDDEN:
        args += ["--hidden-import", h]
    args.append(os.path.join(ROOT, "main.py"))
    r = subprocess.run(args, cwd=ROOT, capture_output=quiet, text=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if quiet else 0)
    if r.returncode != 0:
        raise RuntimeError("Bouwen mislukt" + (": " + (r.stderr or "")[-800:] if quiet else ""))
    exe = os.path.join(dist, "DeckStudio", "DeckStudio.exe")
    if not os.path.exists(exe):
        raise RuntimeError("Bouwen mislukt: DeckStudio.exe niet gevonden")
    return os.path.dirname(exe)


if __name__ == "__main__":
    print("Klaar:", build(sys.argv[1] if len(sys.argv) > 1 else None))
