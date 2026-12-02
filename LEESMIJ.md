# Deck Studio

De app voor je zelfgemaakte stream deck (ESP32-S3 met touchscreen + 2 draaiknoppen).
Tot het scherm binnen is kun je alles testen met het nep-deck in de app.

## Starten
1. Dubbelklik **`start.bat`**. De eerste keer installeert hij alles (duurt 1–2 minuten).
2. Klaar om er een echte app van te maken? Dubbelklik **`bouw-exe.bat`**.
   Dan krijg je `dist\DeckStudio\DeckStudio.exe` en een **snelkoppeling op je bureaublad**.
3. Naam en logo van de snelkoppeling veranderen: in de app → ⚙️ **Instellingen → Snelkoppeling**.

Fouten zoeken: `start.bat --debug` laat een zwart venster met meldingen zien, en de
interface krijgt ontwikkelaarstools (F12).

## Waar staat wat?
| Bestand / map | Wat |
|---|---|
| `main.py` | Start de app, en de functies die de interface kan aanroepen (`Api`) |
| `core/actions.py` | Wat elke knop en draaiknop doet |
| `core/audio.py` | Soundboard + volume per programma |
| `core/media.py` | "Nu aan het spelen" + albumhoes |
| `core/winput.py` | Toetsen versturen naar Windows |
| `core/shortcut.py` | Snelkoppeling op het bureaublad |
| `web/` | De interface (HTML, CSS, JavaScript) |

Je instellingen, plaatjes, geluiden en presets staan in **Documenten\Deck Studio**.
Die blijven bewaard als je de app opnieuw bouwt. (Bewust niet in AppData: programma's
die vanuit de Claude-app gestart worden, krijgen daar een afgeschermde kopie van.)

## Nog te doen
- [ ] Firmware voor de ESP32-S3 (zodra het scherm binnen is)
- [ ] USB-verbinding tussen app en scherm
- [ ] Taak voor draaiknop 2 bedenken
