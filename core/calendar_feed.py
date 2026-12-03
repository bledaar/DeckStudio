"""Agenda-widget: afspraken van vandaag (en morgen) uit een iCal-adres.

Werkt met elke agenda die een iCal-link (.ics) heeft, zoals Google Agenda:
Google Agenda → Instellingen → je agenda → 'Agenda integreren' →
'Geheim adres in iCal-indeling'. Die link is privé: hij wordt alleen op deze pc
bewaard en gaat nooit mee in een export of preset.

Herhalende afspraken (elke week dezelfde les, ...) worden goed uitgerekend.
"""
import datetime as dt
import threading
import time
import urllib.request

CACHE_SECONDS = 5 * 60          # agenda hoogstens elke 5 minuten opnieuw ophalen
_cache = {}                     # url -> (tijdstip, ics-bytes)
_lock = threading.Lock()


def _fetch(url):
    url = url.strip()
    if url.startswith("webcal://"):
        url = "https://" + url[len("webcal://"):]
    if not url.startswith("https://"):
        raise ValueError("De agendalink moet met https:// (of webcal://) beginnen")
    with _lock:
        hit = _cache.get(url)
        if hit and time.time() - hit[0] < CACHE_SECONDS:
            return hit[1]
    req = urllib.request.Request(url, headers={"User-Agent": "DeckStudio-agenda"})
    with urllib.request.urlopen(req, timeout=15) as r:
        data = r.read()
    with _lock:
        _cache[url] = (time.time(), data)
    return data


def _local(value):
    """Datum of datum+tijd uit de agenda -> (lokale datetime, hele dag?)"""
    if isinstance(value, dt.datetime):
        if value.tzinfo is None:
            return value, False                     # 'zwevende' tijd: zoals hij is
        return value.astimezone().replace(tzinfo=None), False
    return dt.datetime.combine(value, dt.time()), True


def events(urls, days=2):
    """Afspraken van vandaag (en de dagen erna) uit één of meer agendalinks."""
    import icalendar
    import recurring_ical_events

    start = dt.datetime.combine(dt.date.today(), dt.time())
    end = start + dt.timedelta(days=days)
    out, errors = [], []
    for n, url in enumerate(u for u in urls if u and u.strip()):
        try:
            cal = icalendar.Calendar.from_ical(_fetch(url))
            name = str(cal.get("X-WR-CALNAME", "") or f"Agenda {n + 1}")
            for ev in recurring_ical_events.of(cal).between(start, end):
                if str(ev.get("STATUS", "")).upper() == "CANCELLED":
                    continue
                s, allday = _local(ev.get("DTSTART").dt)
                e_raw = ev.get("DTEND")
                e, _ = _local(e_raw.dt) if e_raw else (s + (dt.timedelta(days=1) if allday else dt.timedelta(hours=1)), allday)
                out.append({
                    "title": str(ev.get("SUMMARY", "") or "(geen titel)"),
                    "location": str(ev.get("LOCATION", "") or ""),
                    "start": s.isoformat(), "end": e.isoformat(), "allday": allday,
                    "calendar": name, "cal_index": n,
                })
        except Exception as exc:
            errors.append(f"Agenda {n + 1}: {exc.__class__.__name__}: {exc}"[:200])
    out.sort(key=lambda x: (x["start"][:10], not x["allday"], x["start"]))
    return {"events": out, "errors": errors, "fetched": time.time()}
