"""Snelkoppeling op je bureaublad maken, met je eigen naam en logo."""
import os
import re
import subprocess
import sys

from . import config

_PS_SCRIPT = r"""
$desktop = [Environment]::GetFolderPath('Desktop')
$lnk = Join-Path $desktop ($env:DS_NAME + '.lnk')
$old = $env:DS_OLD
if ($old -and (Test-Path -LiteralPath $old) -and ($old -ne $lnk)) { Remove-Item -LiteralPath $old -Force }
$sh = New-Object -ComObject WScript.Shell
$s = $sh.CreateShortcut($lnk)
$s.TargetPath = $env:DS_TARGET
$s.Arguments = $env:DS_ARGS
$s.WorkingDirectory = $env:DS_WORKDIR
if ($env:DS_ICON) { $s.IconLocation = $env:DS_ICON + ',0' }
$s.Description = 'Mijn zelfgemaakte stream deck'
$s.Save()
Write-Output $lnk
"""


def _target():
    """Waar de snelkoppeling naar wijst: de .exe, of Python + main.py tijdens het ontwikkelen."""
    if getattr(sys, "frozen", False):
        exe = sys.executable
        return exe, "", os.path.dirname(exe)
    main = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "main.py")
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.exists(pyw):
        pyw = sys.executable
    return pyw, f'"{main}"', os.path.dirname(main)


def clean_name(name):
    name = re.sub(r'[\\/:*?"<>|]', "", (name or "").strip())
    return name[:60] or "Deck Studio"


def create(name, icon_asset=None, old_path=None):
    """Maakt (of vervangt) de snelkoppeling. Geeft het pad van de .lnk terug."""
    target, args, workdir = _target()
    icon = None
    if icon_asset:
        icon = os.path.join(config.ASSET_DIR, os.path.basename(icon_asset))
    elif getattr(sys, "frozen", False):
        icon = sys.executable

    env = dict(os.environ,
               DS_NAME=clean_name(name), DS_TARGET=target, DS_ARGS=args,
               DS_WORKDIR=workdir, DS_ICON=icon or "", DS_OLD=old_path or "")
    result = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", _PS_SCRIPT],
        env=env, capture_output=True, text=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "Snelkoppeling maken mislukt")
    return result.stdout.strip().splitlines()[-1]
