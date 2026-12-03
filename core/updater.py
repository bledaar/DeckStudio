"""Automatische updates via GitHub Releases.

Hoe het werkt:
1. De helper vraagt (bij het opstarten en daarna elke 6 uur) aan GitHub wat de
   nieuwste release is. Dat is één klein verzoek, zonder account.
2. Is die nieuwer dan deze versie, dan downloadt hij het zip-bestand van de release
   (DeckStudio-<versie>.zip) naar een tijdelijke map.
3. Een klein PowerShell-script wacht tot Deck Studio afgesloten is, vervangt de
   bestanden van de app, en start de helper opnieuw.

Je instellingen, geluiden en widgets staan in Documenten\\Deck Studio en worden dus
nooit aangeraakt. Op de pc waar de broncode staat (ontwikkelversie) wordt niets
automatisch vervangen.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

from . import config
from .version import GITHUB_REPO, VERSION

API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
UA = {"User-Agent": "DeckStudio-updater", "Accept": "application/vnd.github+json"}
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def parse(v):
    """'v1.2.3' -> (1, 2, 3)"""
    nums = re.findall(r"\d+", str(v))[:3]
    return tuple(int(n) for n in nums + ["0"] * (3 - len(nums)))


def is_dev():
    """Ontwikkelversie: broncode naast de .exe, of gewoon met Python gestart."""
    return bool(os.environ.get("DECKSTUDIO_SRC")) or not getattr(sys, "frozen", False)


def app_dir():
    return os.path.dirname(sys.executable)


def check():
    """Vraagt GitHub naar de nieuwste release. Geeft info terug (ook als er niets nieuws is)."""
    req = urllib.request.Request(API, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            rel = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return {"current": VERSION, "latest": None, "available": False, "note": "Nog geen release gepubliceerd"}
        raise
    latest = rel.get("tag_name", "").lstrip("v")
    asset = next((a for a in rel.get("assets", []) if a["name"].lower().endswith(".zip")), None)
    return {
        "current": VERSION, "latest": latest, "notes": (rel.get("body") or "")[:2000],
        "available": bool(latest) and parse(latest) > parse(VERSION) and asset is not None,
        "url": asset["browser_download_url"] if asset else None,
        "size_mb": round(asset["size"] / 1024 / 1024, 1) if asset else None,
        "page": rel.get("html_url"),
    }


def download(info):
    """Downloadt en pakt uit naar een tijdelijke map. Geeft de map met DeckStudio.exe terug."""
    base = os.path.join(tempfile.gettempdir(), f"DeckStudio-update-{info['latest']}")
    zpath = base + ".zip"
    req = urllib.request.Request(info["url"], headers={"User-Agent": UA["User-Agent"]})
    with urllib.request.urlopen(req, timeout=120) as r, open(zpath, "wb") as f:
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
    if os.path.isdir(base):
        import shutil
        shutil.rmtree(base, ignore_errors=True)
    with zipfile.ZipFile(zpath) as z:
        for n in z.namelist():                       # veiligheid: niets buiten de map uitpakken
            if n.startswith("/") or ".." in n.replace("\\", "/").split("/"):
                raise RuntimeError("Ongeldig bestand in de update")
        z.extractall(base)
    for root, _, files in os.walk(base):
        if "DeckStudio.exe" in files:
            return root
    raise RuntimeError("DeckStudio.exe niet gevonden in de update")


REPLACER = r"""
param([string]$Src, [string]$Dest, [string]$Log)
function Write-Log($m) { Add-Content -LiteralPath $Log -Value ("[update] " + (Get-Date -Format 'HH:mm:ss') + " " + $m) }
if (-not (Test-Path -LiteralPath (Join-Path $Dest 'DeckStudio.exe'))) { Write-Log "doelmap klopt niet: $Dest"; exit 1 }
# nooit een map spiegelen waar instellingen of andere bestanden van de gebruiker in staan
foreach ($f in 'config.json', 'assets', 'presets', 'widgets', 'bibliotheek.json') {
  if (Test-Path -LiteralPath (Join-Path $Dest $f)) { Write-Log "update gestopt: $Dest bevat gebruikersbestanden ($f)"; exit 1 }
}
# even wachten tot Deck Studio uit deze map zelf afsluit (max. 8 s), daarna stoppen we hem
for ($i = 0; $i -lt 8; $i++) {
  $busy = Get-Process DeckStudio -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path.StartsWith($Dest, [StringComparison]::OrdinalIgnoreCase) }
  if (-not $busy) { break }
  Start-Sleep -Seconds 1
}
Get-Process DeckStudio -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path.StartsWith($Dest, [StringComparison]::OrdinalIgnoreCase) } | Stop-Process -Force
Start-Sleep -Milliseconds 500
# bestanden vervangen (alleen de app; je instellingen staan in Documenten\Deck Studio)
robocopy $Src $Dest /MIR /R:3 /W:1 /NFL /NDL /NJH /NJS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { Write-Log "kopiëren mislukt (robocopy $LASTEXITCODE)"; exit 1 }
Write-Log "bijgewerkt, helper wordt opnieuw gestart"
Start-Process -FilePath (Join-Path $Dest 'DeckStudio.exe') -ArgumentList '--helper'
"""


def install(src_dir, reopen_editor=False):
    """Start het vervang-script en geeft terug. De aanroeper moet Deck Studio daarna afsluiten."""
    if is_dev():
        raise RuntimeError("Dit is de ontwikkelversie: die werkt zichzelf al bij vanuit de broncode")
    dest = app_dir()
    data = os.path.normcase(os.path.abspath(config.DATA_DIR))
    d = os.path.normcase(os.path.abspath(dest))
    if d == data or data.startswith(d + os.sep) or d.startswith(data + os.sep):
        raise RuntimeError("De app staat in dezelfde map als je instellingen; verplaats hem eerst naar een eigen map")
    script = os.path.join(tempfile.gettempdir(), "DeckStudio-update.ps1")
    with open(script, "w", encoding="utf-8-sig") as f:
        f.write(REPLACER + ("\nStart-Process -FilePath (Join-Path $Dest 'DeckStudio.exe')\n" if reopen_editor else ""))
    log = os.path.join(config.DATA_DIR, "log.txt")
    args = ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-ExecutionPolicy", "Bypass",
            "-File", script, "-Src", src_dir, "-Dest", dest, "-Log", log]
    # Geen DETACHED_PROCESS: dan krijgt PowerShell geen console en doet hij stilletjes niets.
    # BREAKAWAY_FROM_JOB: het script moet blijven draaien als Deck Studio afsluit.
    base = _NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    try:
        subprocess.Popen(args, creationflags=base | 0x01000000, close_fds=True)   # CREATE_BREAKAWAY_FROM_JOB
    except OSError:
        subprocess.Popen(args, creationflags=base, close_fds=True)
    return True


def status_file():
    return os.path.join(config.DATA_DIR, "update.json")


def write_status(data):
    with open(status_file(), "w", encoding="utf-8") as f:
        json.dump(dict(data, checked=time.time()), f)


def read_status():
    try:
        with open(status_file(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None
