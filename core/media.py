"""Wat speelt er nu? (titel, artiest, albumhoes)

Leest de Windows-mediabediening uit. Daardoor werkt het met Spotify, maar ook
met YouTube in je browser, zonder in te loggen. Spotify krijgt voorrang.
"""
import asyncio
import base64
import threading
import time

try:
    from winrt.windows.media.control import \
        GlobalSystemMediaTransportControlsSessionManager as MediaManager
    from winrt.windows.storage.streams import Buffer, InputStreamOptions
    HAVE_WINRT = True
except Exception:
    HAVE_WINRT = False

_state = {"title": "", "artist": "", "art": None, "playing": False, "app": "", "app_name": "",
          "position": None, "duration": None, "measured_at": None}

APP_NAMES = {"spotify": "Spotify", "opera": "Opera GX", "chrome": "Chrome", "msedge": "Edge",
             "firefox": "Firefox", "brave": "Brave", "vlc": "VLC", "discord": "Discord"}


def _app_name(app_id):
    low = (app_id or "").lower()
    return next((name for key, name in APP_NAMES.items() if key in low), app_id.split("!")[-1] if app_id else "")


def _timeline(session, playing):
    """Positie en lengte in seconden. Windows meldt de positie niet elke seconde,
    dus rekenen we zelf door sinds het laatste update-moment."""
    try:
        tl = session.get_timeline_properties()
        dur = (tl.end_time - tl.start_time).total_seconds()
        pos = tl.position.total_seconds()
        if dur <= 0:
            return None, None
        if playing and tl.last_updated_time:
            import datetime
            now = datetime.datetime.now(datetime.timezone.utc)
            pos += max(0.0, (now - tl.last_updated_time).total_seconds())
        return min(pos, dur), dur
    except Exception:
        return None, None
_lock = threading.Lock()
_started = False


TIMEOUT = 5  # seconden; Windows mag nooit de hele app laten hangen


async def _read_thumbnail(ref):
    stream = await asyncio.wait_for(ref.open_read_async(), TIMEOUT)
    size = int(stream.size)
    if size <= 0 or size > 5_000_000:
        return None
    buf = Buffer(size)
    await asyncio.wait_for(stream.read_async(buf, size, InputStreamOptions.READ_AHEAD), TIMEOUT)
    raw = bytes(buf)
    mime = "image/png" if raw[:4] == b"\x89PNG" else "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(raw).decode()


async def _poll_once(last_key):
    mgr = await asyncio.wait_for(MediaManager.request_async(), TIMEOUT)
    sessions = list(mgr.get_sessions())

    def is_playing(s):
        try:
            return int(s.get_playback_info().playback_status) == 4  # 4 = Playing
        except Exception:
            return False

    def is_spotify(s):
        return "spotify" in s.source_app_user_model_id.lower()

    # Voorrang: wat nu speelt (Spotify eerst), anders Spotify, anders wat Windows kiest.
    playing_now = [s for s in sessions if is_playing(s)]
    session = (next((s for s in playing_now if is_spotify(s)), None)
               or (playing_now[0] if playing_now else None)
               or next((s for s in sessions if is_spotify(s)), None)
               or mgr.get_current_session())
    if session is None:
        with _lock:
            _state.update(title="", artist="", art=None, playing=False, app="", app_name="",
                          position=None, duration=None, measured_at=None)
        return None

    props = await asyncio.wait_for(session.try_get_media_properties_async(), TIMEOUT)
    playing = is_playing(session)
    position, duration = _timeline(session, playing)
    key = (props.title, props.artist)

    art = _state["art"]
    if key != last_key:
        art = None
        if props.thumbnail is not None:
            try:
                art = await _read_thumbnail(props.thumbnail)
            except Exception as exc:
                print(f"[media] albumhoes lezen mislukt: {exc}")
    with _lock:
        app_id = session.source_app_user_model_id
        _state.update(title=props.title or "", artist=props.artist or "", art=art,
                      playing=playing, app=app_id, app_name=_app_name(app_id),
                      position=position, duration=duration, measured_at=time.time())
    return key


def _loop():
    last_key = None
    while True:
        try:
            last_key = asyncio.run(_poll_once(last_key))
        except Exception as exc:
            print(f"[media] {exc}")
        time.sleep(1.0)


def start():
    global _started
    if HAVE_WINRT and not _started:
        _started = True
        threading.Thread(target=_loop, daemon=True).start()


def now_playing():
    with _lock:
        return dict(_state, available=HAVE_WINRT)
