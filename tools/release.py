"""Nieuwe release publiceren op GitHub (iedereen krijgt hem daarna automatisch).

Stappen:
1. Verhoog VERSION in core/version.py (bv. 1.0.0 -> 1.0.1).
2. Commit en push je code.
3. python tools\\release.py "Wat er nieuw is"

Dit script bouwt een verse DeckStudio.exe, pakt hem in als DeckStudio-<versie>.zip
en maakt met de GitHub-tool (gh) een release met tag v<versie>.
"""
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from core import export, privacy  # noqa: E402
from core.version import GITHUB_REPO, VERSION  # noqa: E402
from tools.build import build  # noqa: E402


def gh():
    for p in (r"C:\Program Files\GitHub CLI\gh.exe", os.path.expandvars(r"%LOCALAPPDATA%\Programs\GitHub CLI\gh.exe")):
        if os.path.exists(p):
            return p
    return "gh"


def selftest(app):
    """Start de gebouwde .exe met --zelftest en controleer het resultaat in log.txt
    (zo gaat er nooit een .exe online waarin een bibliotheek ontbreekt)."""
    from core import config
    log = os.path.join(config.DATA_DIR, "log.txt")
    start = os.path.getsize(log) if os.path.exists(log) else 0
    subprocess.run([os.path.join(app, "DeckStudio.exe"), "--zelftest"], timeout=120)
    with open(log, encoding="utf-8", errors="replace") as f:
        f.seek(start)
        lines = [line for line in f if line.startswith("ZELFTEST")]
    if not lines or "'agenda': 1" not in lines[-1]:
        print("GESTOPT: zelftest mislukt:", lines[-1] if lines else "geen resultaat in log.txt")
        sys.exit(1)
    print("  ", lines[-1].strip()[:160])


def main():
    notes = sys.argv[1] if len(sys.argv) > 1 else f"Deck Studio {VERSION}"
    tmp = os.path.join(tempfile.gettempdir(), "DeckStudio-release")
    print(f"Versie {VERSION}: verse .exe bouwen…")
    app = build(os.path.join(tmp, "dist"), quiet=True)
    print("Zelftest van de nieuwe .exe…")
    selftest(app)
    zpath = os.path.join(tmp, f"DeckStudio-{VERSION}.zip")
    print("Inpakken…")
    r = export.make_share_package(zpath, src=app)
    print(f"  {r['path']} ({r['size_mb']} MB)")
    print("Privacycontrole van de zip…")
    found = privacy.scan_zip(zpath)
    found += privacy.scan_git(staged=False)
    if found:
        print("GESTOPT, er gaat niets online. Persoonlijke gegevens gevonden:")
        for f in found:
            print("  -", f)
        sys.exit(1)
    print("Release maken op GitHub…")
    subprocess.run([gh(), "release", "create", f"v{VERSION}", zpath, "--repo", GITHUB_REPO,
                    "--title", f"Deck Studio {VERSION}", "--notes", notes], check=True)
    print(f"Klaar: https://github.com/{GITHUB_REPO}/releases/tag/v{VERSION}")


if __name__ == "__main__":
    main()
