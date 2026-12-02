# Zelf widgets maken voor Deck Studio

Een eigen widget is **één Python-bestand** in `Documenten\Deck Studio\widgets`.
Deck Studio vindt het vanzelf: het verschijnt in de widget-galerij (rechts naast je deck),
en je sleept het op je deck zoals de andere widgets.

## Snelste manier
1. Klik in Deck Studio op **🧩 Widgets** → **➕ Eigen widget maken** en geef een naam.
2. Het bestand opent in **VS Code**, met een werkend voorbeeld.
3. Pas het aan, sla op (**Ctrl+S**) en klik op **🔄 Herladen** in Deck Studio.

Er staan al 3 voorbeelden in de map: `aftellen.py`, `citaat.py` en `pc_aan_sinds.py`.

## Hoe een widget-bestand eruitziet

```python
import datetime

WIDGET = {
    "name": "Aftellen",          # naam in de galerij
    "icon": "⏳",                 # emoji in de galerij
    "span": 2, "rows": 1,        # grootte op het deck (breed x hoog, in vakjes)
    "refresh": 600,              # om de hoeveel seconden data() opnieuw draait
    "settings": [                # velden die je per knop invult in de app
        {"key": "titel", "label": "Waarvoor?", "type": "text", "default": "Kerstvakantie"},
        {"key": "datum", "label": "Datum", "type": "date", "default": "2026-12-19"},
    ],
    "template": """
        <div class='big'>{dagen}</div>
        <div class='sub'>dagen tot {titel}</div>
    """,
}

def data(settings):
    doel = datetime.date.fromisoformat(settings["datum"])
    return {"dagen": (doel - datetime.date.today()).days, "titel": settings["titel"]}
```

### `data(settings)`
- Krijgt de instellingen van die knop (een dict met de `key`'s uit `settings`).
- Geeft een **dict** terug; elke waarde kun je in de template gebruiken.
- Gaat er iets mis, dan toont de tegel de fout met het **regelnummer**.

### De template
| Schrijf je | Dan zie je |
|---|---|
| `{naam}` | de waarde `naam` uit `data()` (veilig als tekst) |
| `{bar:procent}` | een balkje van 0 tot 100 (groen, oranje of rood) |
| `{img:plaatje}` | een afbeelding (waarde = `data:image/...` of een `https://`-link) |

Klassen die je mag gebruiken: `big` (heel groot), `mid`, `sub` (klein), `dim` (vager), `row` (naast elkaar).
De letters schalen automatisch mee met de grootte van de tegel.

### Soorten instellingen
`text`, `number`, `date`, `color`, `checkbox`, `select` (met `"options": ["a", "b"]`).

## Tips
- Je mag alles uit de standaardbibliotheek van Python gebruiken (`datetime`, `json`,
  `urllib.request` voor internet, `random`, ...).
- Houd `data()` snel; zet `refresh` hoger als je iets van internet haalt.
- Een bestand dat met `_` begint, wordt overgeslagen (handig voor hulpcode).
- **Let op met widgets van anderen**: het is code die op je pc draait. Importeer alleen
  widgets van mensen die je vertrouwt. Deck Studio vraagt daarom eerst om toestemming.
