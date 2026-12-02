# Deck Studio

Software voor een zelfgemaakte stream deck: een 7"-touchscreen (ESP32-S3) met knoppen,
widgets en draaiknoppen, en een Windows-app om alles in te stellen.

## Wat het kan
- Knoppen voor Discord (mute/deafen), media (Spotify, YouTube), sneltoetsen, apps openen, tekst typen
- Soundboard dat ook in Discord te horen is (via een virtuele microfoon)
- Widgets: klok, nu aan het spelen (met albumhoes), weer, CPU/GPU/RAM, temperaturen, to-do-lijst
- Eigen widgets maken met één Python-bestand (zie [WIDGETS-MAKEN.md](WIDGETS-MAKEN.md))
- Thema's (ook kleurverlopen), presets voor setups, pagina's en knoppen
- Een lichte helper op de achtergrond (icoontje rechtsonder) en een editor om aan te passen
- **Automatische updates** via GitHub Releases

## Installeren (voor gebruikers)
1. Download de nieuwste `DeckStudio-x.y.z.zip` bij [Releases](https://github.com/bledaar/DeckStudio/releases).
2. Pak hem uit naar een eigen map, bv. `C:\Users\<jij>\Deck Studio app`
   (niet in `Documenten\Deck Studio`: daar komen je instellingen).
3. Start `DeckStudio.exe`. Windows kan waarschuwen omdat de app niet uit de Store komt:
   kies *Meer informatie → Toch uitvoeren*.

Nieuwe versies worden daarna automatisch geïnstalleerd zodra de editor dicht is
(uit te zetten bij *Instellingen → Opstarten & updates*). Je instellingen blijven bewaard.

## Ontwikkelen
```
start.bat            # maakt .venv, installeert alles en start de app vanuit de broncode
bouw-exe.bat         # bouwt dist\DeckStudio\DeckStudio.exe
```
Draait de .exe naast deze broncode, dan gebruikt hij de broncode zelf en werkt hij zichzelf
live bij (interface herladen, Python-wijzigingen herstarten de app).

## Nieuwe versie uitbrengen
1. Verhoog `VERSION` in `core/version.py` (bv. `1.0.0` → `1.0.1`).
2. Commit en push.
3. `.venv\Scripts\python.exe tools\release.py "Wat er nieuw is"`
   (bouwt de .exe, maakt `DeckStudio-1.0.1.zip` en publiceert release `v1.0.1` met de GitHub CLI).

Alle gebruikers krijgen de update daarna binnen ongeveer 6 uur, of meteen bij het opstarten.

## Mappen
| Map / bestand | Wat |
|---|---|
| `main.py` | Start de app (editor, of `--helper` voor de achtergrond-helper) |
| `core/` | Alles achter de schermen: acties, audio, widgets, updater, … |
| `web/` | De interface van de editor (HTML/CSS/JS) |
| `tools/` | Bouwen, release maken, icoon |

Gegevens van gebruikers staan in `Documenten\Deck Studio` (instellingen, geluiden, widgets, presets).
