"""Soundboard en volume per programma.

Soundboard: een geluid wordt tegelijk afgespeeld op
  1. jouw koptelefoon/speakers (zodat jij het hoort)
  2. de virtuele kabel (VB-Audio Virtual Cable), zodat je Discord-vrienden het horen.

Volume per programma (bv. Spotify) gaat via pycaw.
"""
import threading

try:
    import numpy as np
    import sounddevice as sd
    import soundfile as sf
    HAVE_SOUND = True
except Exception:  # library niet geïnstalleerd
    HAVE_SOUND = False

try:
    import comtypes
    from pycaw.pycaw import AudioUtilities
    HAVE_PYCAW = True
except Exception:
    HAVE_PYCAW = False

_stop_event = threading.Event()
_cache = {}
_cache_lock = threading.Lock()


# ---------------------------------------------------------------- apparaten

def _preferred_hostapi():
    """WASAPI: de moderne geluidsroute van Windows, met volledige apparaatnamen.
    Let op: DirectSound speelt naar virtuele apparaten (Sonar-microfoon, VB-Cable)
    stilletjes NIETS af; daarom gebruiken we die niet. MME is de reserve."""
    if not HAVE_SOUND:
        return None
    for wanted in ("Windows WASAPI", "MME"):
        for i, api in enumerate(sd.query_hostapis()):
            if api["name"] == wanted:
                return i
    return None


def _extra_settings(device):
    """Bij WASAPI laten we Windows de sample rate omzetten (anders weigert hij vaak)."""
    if device is None:
        return None
    if sd.query_hostapis(sd.query_devices(device)["hostapi"])["name"] == "Windows WASAPI":
        return sd.WasapiSettings(auto_convert=True)
    return None


def list_output_devices():
    if not HAVE_SOUND:
        return []
    api = _preferred_hostapi()
    names = []
    for dev in sd.query_devices():
        if dev["max_output_channels"] > 0 and (api is None or dev["hostapi"] == api):
            # De 'Primary Sound Driver' (NL: 'Primair geluidsstuurprogramma') is gewoon
            # de standaard-uitgang, die staat al als eerste keuze in de lijst.
            is_primary = any(w in dev["name"] for w in ("Primary Sound", "Primair geluid"))
            if dev["name"] not in names and not is_primary:
                names.append(dev["name"])
    return names


def _device_index(name):
    """Zoekt het apparaat op naam. Geen naam = de standaard-uitgang van Windows."""
    api = _preferred_hostapi()
    if not name:
        if api is None:
            return None
        default = sd.query_hostapis(api)["default_output_device"]
        return default if default >= 0 else None
    for i, dev in enumerate(sd.query_devices()):
        if dev["max_output_channels"] > 0 and dev["name"] == name and (api is None or dev["hostapi"] == api):
            return i
    return None


# ---------------------------------------------------------------- soundboard

def _load(path):
    with _cache_lock:
        if path in _cache:
            return _cache[path]
    data, sr = sf.read(path, dtype="float32", always_2d=True)
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    elif data.shape[1] > 2:
        data = data[:, :2]
    with _cache_lock:
        _cache[path] = (data, sr)
    return data, sr


def _play_on(device, data, sr):
    block = 1024
    try:
        with sd.OutputStream(samplerate=sr, channels=2, device=device, dtype="float32",
                             extra_settings=_extra_settings(device)) as stream:
            for start in range(0, len(data), block):
                if _stop_event.is_set():
                    break
                stream.write(data[start:start + block])
    except Exception as exc:
        print(f"[audio] afspelen mislukt op {device}: {exc}")


def play_sound(path, volume_me, volume_call, monitor_device, discord_device):
    """Speelt af op jouw koptelefoon (volume_me) en naar Discord (volume_call), elk met een eigen volume."""
    if not HAVE_SOUND:
        raise RuntimeError("Geluidslibraries ontbreken (sounddevice/soundfile)")
    _stop_event.clear()
    data, sr = _load(path)

    targets = []
    if volume_me > 0:
        targets.append((_device_index(monitor_device), volume_me))
    if discord_device and volume_call > 0:
        idx = _device_index(discord_device)
        if idx is None:
            raise RuntimeError(f"Uitgang '{discord_device}' niet gevonden. Kijk bij Instellingen → Soundboard.")
        targets.append((idx, volume_call))
    for dev, vol in targets:
        scaled = np.clip(data * float(vol), -1.0, 1.0)
        threading.Thread(target=_play_on, args=(dev, scaled, sr), daemon=True).start()


def play_test_tone(device_name):
    """Ding-dong (2 tonen) op één uitgang, om de route naar Discord te testen."""
    if not HAVE_SOUND:
        raise RuntimeError("Geluidslibraries ontbreken")
    idx = _device_index(device_name)
    if idx is None:
        raise RuntimeError(f"Uitgang '{device_name}' niet gevonden")
    sr = 48000
    t = np.arange(int(sr * 0.35)) / sr
    fade = np.minimum(1, np.minimum(t, t[::-1]) * 40)
    tone = np.concatenate([np.sin(2 * np.pi * 880 * t), np.sin(2 * np.pi * 660 * t)]) * np.tile(fade, 2) * 0.4
    data = np.column_stack([tone, tone]).astype(np.float32)
    _stop_event.clear()
    threading.Thread(target=_play_on, args=(idx, data, sr), daemon=True).start()


def stop_all():
    _stop_event.set()


def forget(path):
    with _cache_lock:
        _cache.pop(path, None)


# ---------------------------------------------------------------- volume per app

def _com_init():
    """COM starten in 'multithreaded' modus. De standaardmodus (STA) laat andere
    Windows-functies (zoals het uitlezen van de albumhoes) in dezelfde thread hangen."""
    try:
        comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
    except OSError:
        pass  # deze thread had COM al gestart, dat is ook goed


def _sessions(app_name):
    _com_init()
    want = app_name.lower().replace(".exe", "")
    for s in AudioUtilities.GetAllSessions():
        if s.Process and s.Process.name().lower().replace(".exe", "") == want:
            yield s


def change_app_volume(app_name, delta_percent):
    """Verandert het volume van een programma. Geeft het nieuwe volume (0-100) of None."""
    if not HAVE_PYCAW:
        raise RuntimeError("pycaw ontbreekt")
    new = None
    for s in _sessions(app_name):
        vol = s.SimpleAudioVolume
        level = max(0.0, min(1.0, vol.GetMasterVolume() + delta_percent / 100.0))
        vol.SetMasterVolume(level, None)
        new = round(level * 100)
    return new


def toggle_app_mute(app_name):
    if not HAVE_PYCAW:
        raise RuntimeError("pycaw ontbreekt")
    state = None
    for s in _sessions(app_name):
        vol = s.SimpleAudioVolume
        state = not bool(vol.GetMute())
        vol.SetMute(state, None)
    return state


def list_audio_apps():
    if not HAVE_PYCAW:
        return []
    _com_init()
    names = set()
    for s in AudioUtilities.GetAllSessions():
        if s.Process:
            names.add(s.Process.name())
    return sorted(names, key=str.lower)
