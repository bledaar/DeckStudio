"""Controle op persoonlijke gegevens voordat iets de pc verlaat.

Wordt gebruikt door:
- de git-hooks (pre-commit / pre-push): niets persoonlijks op GitHub;
- tools/release.py en 'Deelpakket maken': niets persoonlijks in de zip.

Wat telt als persoonlijk:
- je Windows-gebruikersnaam en paden als C:\\Users\\<naam>;
- e-mailadressen (behalve noreply-adressen);
- geheime agendalinks (Google, Outlook, iCloud) en GitHub-tokens;
- bestanden met je eigen data (config.json, bibliotheek.json, log.txt, .deckstudio, ...);
- eigen woorden in het bestand .privacy-patterns naast de code (staat zelf in .gitignore),
  één woord of regex per regel.
"""
import io
import os
import re
import subprocess
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATTERN_FILE = ".privacy-patterns"

GENERIC = [
    (r"calendar/ical/[^/\s\"']+/private-", "geheime Google Agenda-link"),
    (r"outlook\.(office365|live)\.com/owa/calendar/[0-9a-f]{16,}", "geheime Outlook-agendalink"),
    (r"p\d+-caldav\.icloud\.com", "iCloud-agendalink"),
    (r"(ghp|gho|ghu|ghs)_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}", "GitHub-token"),
    (r"[A-Za-z0-9._%+-]+@(?!users\.noreply\.github\.com|anthropic\.com|example\.)[A-Za-z0-9-]+\.[A-Za-z0-9.-]*[A-Za-z]{2,}",
     "e-mailadres"),
    (r"[A-Za-z]:\\{1,2}Users\\{1,2}(?!Public\b|Default\b|<|%|\{)[A-Za-z0-9._ -]{2,}", "pad met een gebruikersnaam"),
]
ALLOWED_EMAILS = ("noreply@", "no-reply@", "bledaar@users.noreply.github.com")

# Bestanden die alleen op deze pc horen
FORBIDDEN_NAMES = re.compile(
    r"(^|/)(config\.json|bibliotheek\.json|log\.txt|update\.json|\.privacy-patterns|\.env|"
    r"[^/]*\.deckstudio|__test[^/]*|indeling_[^/]*\.py|namen_opruimen\.py)$"
    r"|(^|/)(assets|presets|widgets|\.claude|\.venv)/", re.I)


def _patterns():
    pats = [(re.compile(p, re.I), why) for p, why in GENERIC]
    user = os.environ.get("USERNAME") or ""
    if len(user) >= 3:
        pats.append((re.compile(r"\b" + re.escape(user) + r"\b", re.I), "je Windows-gebruikersnaam"))
    pf = os.path.join(ROOT, PATTERN_FILE)
    if os.path.exists(pf):
        with open(pf, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    pats.append((re.compile(line, re.I), "eigen woord uit " + PATTERN_FILE))
    return pats


def setup_patterns():
    """Voor een gedeelde setup: je knoppen mogen mee (dat is de bedoeling), maar
    geheime links, e-mailadressen en je gebruikersnaam niet."""
    return [p for p in _patterns() if not p[1].startswith("eigen woord")]


# Alleen in onze eigen code zoeken naar e-mailadressen en C:\Users-paden: bibliotheken van
# anderen (Python, numpy, ...) staan vol met e-mailadressen van hun makers.
WEAK = ("e-mailadres", "pad met een gebruikersnaam")


def _own(name):
    n = name.replace("\\", "/").lower()
    return (n.endswith(("lees mij.txt",)) or "/web/" in n or n.startswith("web/")
            or n in ("main", "core") or n.startswith("core.") or "/" not in n and n.endswith((".py", ".md", ".txt", ".json", ".bat", ".js", ".css", ".html")))


def scan_text(name, text, pats=None, own=True):
    found = []
    for rx, why in pats or _patterns():
        if not own and why in WEAK:
            continue
        for m in rx.finditer(text):
            hit = m.group(0)
            if why == "e-mailadres" and hit.lower().startswith(ALLOWED_EMAILS):
                continue
            found.append(f"{name}: {why} ({hit[:4]}…)")
            break
    return found


def scan_bytes(name, data, pats=None, own=True):
    found = []
    if FORBIDDEN_NAMES.search(name.replace("\\", "/")):
        found.append(f"{name}: dit bestand hoort alleen op deze pc")
    found += scan_text(name, data.decode("latin-1"), pats, own)
    if b"\x00" in data[:4096]:   # binair: ook UTF-16 (Windows-tekst in .exe/.dll)
        found += scan_text(name, data.decode("utf-16-le", "ignore"), pats, own)
    found += _scan_pyinstaller(name, data, pats)
    return found


def _scan_pyinstaller(name, data, pats):
    """De Python-code in DeckStudio.exe is gecomprimeerd; pak hem uit en kijk ook daarin."""
    if not name.lower().endswith(".exe") or b"MEI\x0c\x0b\x0a\x0b\x0e" not in data:
        return []
    try:
        import tempfile
        from PyInstaller.archive.readers import CArchiveReader, ZlibArchiveReader
    except ImportError:
        return []
    found = []
    with tempfile.TemporaryDirectory() as tmp:
        exe = os.path.join(tmp, "a.exe")
        with open(exe, "wb") as f:
            f.write(data)
        car = CArchiveReader(exe)
        for entry in car.toc:
            blob = car.extract(entry)
            if entry.lower().startswith("pyz"):
                pyz = os.path.join(tmp, "a.pyz")
                with open(pyz, "wb") as f:
                    f.write(blob)
                zar = ZlibArchiveReader(pyz)
                for mod in zar.toc:
                    try:
                        code = zar.extract(mod, raw=True)
                    except TypeError:
                        code = zar.extract(mod)
                        code = code if isinstance(code, bytes) else repr(code).encode()
                    if code:
                        found += [f"{name} → {mod}: " + h.split(": ", 1)[1]
                                  for h in scan_text(mod, code.decode("latin-1"), pats, _own(mod))]
            elif blob:
                found += [f"{name} → {entry}: " + h.split(": ", 1)[1]
                          for h in scan_text(entry, blob.decode("latin-1"), pats, _own(entry))]
    return found


def scan_zip(path):
    pats = _patterns()
    found = []
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            data = z.read(info)
            rel = info.filename.split("/", 1)[-1]   # zonder de hoofdmap van de zip
            found += scan_bytes(info.filename, data, pats, _own(rel))
            if info.filename.lower().endswith((".zip", ".pyz")) and data[:2] == b"PK":
                with zipfile.ZipFile(io.BytesIO(data)) as inner:
                    for n in inner.namelist():
                        found += scan_bytes(f"{info.filename} → {n}", inner.read(n), pats, False)
    return found


def _git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout


def scan_git(staged=True):
    """staged=True: wat je nu gaat committen. False: alle bestanden in de repo."""
    pats = _patterns()
    if staged:
        names = _git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z").decode().split("\0")
        read = lambda n: _git("show", ":" + n)
    else:
        names = _git("ls-files", "-z").decode().split("\0")
        read = lambda n: _git("show", "HEAD:" + n)
    found = []
    for n in filter(None, names):
        found += scan_bytes(n, read(n), pats)
    # auteur / e-mail van de commits zelf
    ident = _git("var", "GIT_AUTHOR_IDENT").decode() + _git("var", "GIT_COMMITTER_IDENT").decode()
    found += [h for h in scan_text("git-auteur", ident, pats) if "e-mailadres" in h or "gebruikersnaam" in h]
    if not staged:
        log = _git("log", "--format=%an %ae %cn %ce").decode()
        found += scan_text("git-geschiedenis (auteurs)", log, pats)
    return found
