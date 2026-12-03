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


def main():
    notes = sys.argv[1] if len(sys.argv) > 1 else f"Deck Studio {VERSION}"
    tmp = os.path.join(tempfile.gettempdir(), "DeckStudio-release")
    print(f"Versie {VERSION}: verse .exe bouwen…")
    app = build(os.path.join(tmp, "dist"), quiet=True)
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
