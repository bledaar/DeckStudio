"""Widgets: weer en pc-status.

Ze werken alleen als je er echt een op een knop zet: de app vraagt pas gegevens
op als er een weer- of pc-tegel op een pagina staat.

Weer: Open-Meteo (open-meteo.com), gratis en zonder account. Er wordt alleen de
plaats verstuurd die jij zelf instelt.
"""
import ctypes
import json
import threading
import time
import urllib.parse
import urllib.request
from ctypes import wintypes

UA = {"User-Agent": "DeckStudio/1.0"}
TIMEOUT = 8

# WMO-weercodes -> (emoji dag, emoji nacht, omschrijving)
WEATHER = {
    0: ("☀️", "🌙", "Helder"), 1: ("🌤️", "🌙", "Vooral helder"), 2: ("⛅", "☁️", "Half bewolkt"),
    3: ("☁️", "☁️", "Bewolkt"), 45: ("🌫️", "🌫️", "Mist"), 48: ("🌫️", "🌫️", "Rijpmist"),
    51: ("🌦️", "🌧️", "Lichte motregen"), 53: ("🌦️", "🌧️", "Motregen"), 55: ("🌧️", "🌧️", "Zware motregen"),
    56: ("🌧️", "🌧️", "IJzel"), 57: ("🌧️", "🌧️", "IJzel"),
    61: ("🌦️", "🌧️", "Lichte regen"), 63: ("🌧️", "🌧️", "Regen"), 65: ("🌧️", "🌧️", "Zware regen"),
    66: ("🌧️", "🌧️", "IJzel"), 67: ("🌧️", "🌧️", "IJzel"),
    71: ("🌨️", "🌨️", "Lichte sneeuw"), 73: ("🌨️", "🌨️", "Sneeuw"), 75: ("❄️", "❄️", "Zware sneeuw"),
    77: ("🌨️", "🌨️", "Sneeuwkorrels"), 80: ("🌦️", "🌧️", "Buien"), 81: ("🌧️", "🌧️", "Buien"),
    82: ("⛈️", "⛈️", "Zware buien"), 85: ("🌨️", "🌨️", "Sneeuwbuien"), 86: ("❄️", "❄️", "Sneeuwbuien"),
    95: ("⛈️", "⛈️", "Onweer"), 96: ("⛈️", "⛈️", "Onweer met hagel"), 99: ("⛈️", "⛈️", "Onweer met hagel"),
}


def _get_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read().decode("utf-8"))


def search_places(name):
    """Zoekt een plaats. Geeft [{'label', 'lat', 'lon'}] terug."""
    name = (name or "").strip()
    if len(name) < 2:
        return []
    q = urllib.parse.urlencode({"name": name, "count": 6, "language": "nl", "format": "json"})
    data = _get_json(f"https://geocoding-api.open-meteo.com/v1/search?{q}")
    out = []
    for r in data.get("results") or []:
        parts = [r.get("name"), r.get("admin1"), r.get("country")]
        out.append({"label": ", ".join(p for p in parts if p), "name": r.get("name"),
                    "lat": r["latitude"], "lon": r["longitude"]})
    return out


_weather_cache = {}     # (lat, lon) -> {"at", "data", "error"}; elke plaats apart
_weather_lock = threading.Lock()
WEATHER_TTL = 10 * 60   # elke 10 minuten nieuw weer


def weather(place):
    """place = {'name', 'lat', 'lon'}. Resultaat wordt per plaats 10 minuten bewaard."""
    if not place or place.get("lat") is None:
        return {"error": "Kies een plaats: klik op de weer-widget"}
    key = (round(place["lat"], 3), round(place["lon"], 3))
    with _weather_lock:
        c = _weather_cache.get(key)
        if c and time.time() - c["at"] < WEATHER_TTL and (c["data"] or c["error"]):
            return dict(c["data"], place=place.get("name", "")) if c["data"] else {"error": c["error"]}
    try:
        q = urllib.parse.urlencode({
            "latitude": place["lat"], "longitude": place["lon"], "timezone": "auto", "forecast_days": 1,
            "current": "temperature_2m,apparent_temperature,weather_code,is_day,wind_speed_10m",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        })
        d = _get_json(f"https://api.open-meteo.com/v1/forecast?{q}")
        cur, day = d["current"], d["daily"]
        code = int(cur["weather_code"])
        emo_day, emo_night, desc = WEATHER.get(code, ("🌡️", "🌡️", "Onbekend"))
        data = {
            "place": place.get("name", ""), "temp": round(cur["temperature_2m"]),
            "feels": round(cur["apparent_temperature"]), "wind": round(cur["wind_speed_10m"]),
            "icon": emo_day if cur.get("is_day", 1) else emo_night, "desc": desc,
            "min": round(day["temperature_2m_min"][0]), "max": round(day["temperature_2m_max"][0]),
            "rain": day.get("precipitation_probability_max", [None])[0],
            "updated": time.time(),
        }
        err = None
    except Exception as exc:
        data, err = None, f"Weer ophalen mislukt ({exc.__class__.__name__})"
    with _weather_lock:
        _weather_cache[key] = {"at": time.time(), "data": data, "error": err}
    return data or {"error": err}


# ------------------------------------------------------------------ pc-status (zonder extra libraries)

class _FILETIME(ctypes.Structure):
    _fields_ = [("lo", wintypes.DWORD), ("hi", wintypes.DWORD)]


class _MEMSTATUS(ctypes.Structure):
    _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def _ft(f):
    return (f.hi << 32) | f.lo


_last_cpu = None


# ------------------------------------------------------------ videokaart + temperaturen
# Wordt in een aparte thread opgehaald, en alleen zolang er een widget om vraagt
# (na 15 seconden zonder vraag stopt hij vanzelf).

import os
import shutil
import subprocess

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_hw = {"gpu": None, "gpu_temp": None, "gpu_name": None, "vram_used": None, "vram_total": None,
       "cpu_temp": None, "cpu_temp_source": None}
_hw_lock = threading.Lock()
_hw_state = {"last_request": 0.0, "thread": None, "want_cpu_temp": False}


def _nvidia_smi():
    p = shutil.which("nvidia-smi") or os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "nvidia-smi.exe")
    return p if os.path.exists(p) else None


def _read_gpu():
    exe = _nvidia_smi()
    if not exe:
        return {}
    out = subprocess.run([exe, "--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total",
                          "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5,
                         creationflags=_NO_WINDOW).stdout.strip().splitlines()
    if not out:
        return {}
    name, util, temp, used, total = [x.strip() for x in out[0].split(",")]
    return {"gpu_name": name, "gpu": round(float(util)), "gpu_temp": round(float(temp)),
            "vram_used": round(float(used) / 1024, 1), "vram_total": round(float(total) / 1024)}


_PS_CPU_TEMP = r"""
foreach ($ns in 'root/LibreHardwareMonitor','root/OpenHardwareMonitor') {
  try {
    $s = Get-CimInstance -Namespace $ns -ClassName Sensor -ErrorAction Stop |
         Where-Object { $_.SensorType -eq 'Temperature' -and $_.Identifier -match 'cpu' }
    $best = $s | Where-Object { $_.Name -match 'Package|Tctl|Tdie|Core \(Tctl' } | Select-Object -First 1
    if (-not $best) { $best = $s | Sort-Object Value -Descending | Select-Object -First 1 }
    if ($best) { Write-Output ("{0}|{1}" -f $best.Value, $ns.Split('/')[1]); exit }
  } catch {}
}
"""


def _read_cpu_temp():
    """CPU-temperatuur via LibreHardwareMonitor (of OpenHardwareMonitor) als die draait.
    Windows zelf geeft de CPU-temperatuur niet vrij."""
    r = subprocess.run(["powershell", "-NoProfile", "-Command", _PS_CPU_TEMP], capture_output=True,
                       text=True, timeout=10, creationflags=_NO_WINDOW).stdout.strip()
    if "|" in r:
        value, source = r.split("|", 1)
        return {"cpu_temp": round(float(value.replace(",", "."))), "cpu_temp_source": source}
    return {"cpu_temp": None, "cpu_temp_source": None}


def _hw_loop():
    tick = 0
    while time.time() - _hw_state["last_request"] < 15:
        try:
            g = _read_gpu()
        except Exception:
            g = {}
        with _hw_lock:
            _hw.update(g)
        if _hw_state["want_cpu_temp"] and tick % 3 == 0:      # elke ~6 seconden
            try:
                c = _read_cpu_temp()
            except Exception:
                c = {"cpu_temp": None, "cpu_temp_source": None}
            with _hw_lock:
                _hw.update(c)
        tick += 1
        time.sleep(2)
    _hw_state["thread"] = None


def hw_stats(want_cpu_temp=False):
    """Videokaart + temperaturen (uit de achtergrond-thread; de eerste keer nog leeg)."""
    _hw_state["last_request"] = time.time()
    _hw_state["want_cpu_temp"] = _hw_state["want_cpu_temp"] or want_cpu_temp
    if _hw_state["thread"] is None:
        _hw_state["thread"] = threading.Thread(target=_hw_loop, daemon=True)
        _hw_state["thread"].start()
    with _hw_lock:
        return dict(_hw, has_nvidia=_nvidia_smi() is not None)


def pc_stats():
    """CPU- en geheugengebruik in procent."""
    global _last_cpu
    idle, kernel, user = _FILETIME(), _FILETIME(), _FILETIME()
    ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user))
    now = (_ft(idle), _ft(kernel), _ft(user))
    cpu = None
    if _last_cpu:
        di, dk, du = (a - b for a, b in zip(now, _last_cpu))
        total = dk + du            # kernel-tijd bevat ook de idle-tijd
        cpu = round(max(0.0, min(100.0, (1 - di / total) * 100))) if total else None
    _last_cpu = now
    m = _MEMSTATUS(dwLength=ctypes.sizeof(_MEMSTATUS))
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    used_gb = (m.ullTotalPhys - m.ullAvailPhys) / 1024 ** 3
    return {"cpu": cpu, "ram": int(m.dwMemoryLoad), "ram_used": round(used_gb, 1),
            "ram_total": round(m.ullTotalPhys / 1024 ** 3)}
