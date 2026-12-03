"""Controleert of er niets persoonlijks mee gaat (zie core/privacy.py).

    python tools\\privacy_check.py --staged      wat je nu gaat committen (pre-commit hook)
    python tools\\privacy_check.py --repo        alles wat op GitHub staat (pre-push hook)
    python tools\\privacy_check.py <bestand.zip> een release- of deelpakket-zip
    python tools\\privacy_check.py --install     zet de git-hooks klaar (één keer per pc)

Stopt met foutcode 1 als er iets gevonden is.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from core import privacy  # noqa: E402

HOOK = """#!/bin/sh
# Deck Studio: blokkeert commits/pushes met persoonlijke gegevens (tools/privacy_check.py)
exec "./.venv/Scripts/python.exe" tools/privacy_check.py {arg}
"""


def install():
    hooks = os.path.join(ROOT, ".git", "hooks")
    for name, arg in (("pre-commit", "--staged"), ("pre-push", "--repo")):
        with open(os.path.join(hooks, name), "w", newline="\n") as f:
            f.write(HOOK.format(arg=arg))
    print("Git-hooks geïnstalleerd (pre-commit en pre-push).")


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else "--repo"
    if arg == "--install":
        return install()
    if arg == "--staged":
        found = privacy.scan_git(staged=True)
    elif arg == "--repo":
        found = privacy.scan_git(staged=False)
    else:
        found = privacy.scan_zip(arg)
    if found:
        print("GESTOPT: persoonlijke gegevens gevonden:")
        for f in found:
            print("  -", f)
        sys.exit(1)
    print("Privacycontrole OK: niets persoonlijks gevonden.")


if __name__ == "__main__":
    main()
