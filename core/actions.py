"""Wat er gebeurt als je op een knop drukt of aan een draaiknop draait."""
from . import apps, assets, audio, winput

ACTION_TYPES = {
    "none": "Niets",
    "discord_mute": "Discord: mute",
    "discord_deafen": "Discord: deafen",
    "media": "Media (Spotify, YouTube, …)",
    "now_playing": "Nu aan het spelen (banner met hoes)",
    "clock": "Klok + datum",
    "weather": "Widget: weer",
    "pc_stats": "Widget: CPU, GPU en RAM",
    "temps": "Widget: temperaturen (CPU + GPU)",
    "todo": "Widget: to-do-lijstje",
    "calendar": "Widget: agenda vandaag",
    "custom": "Widget: eigen widget",
    "sound": "Soundboard-geluid",
    "stop_sounds": "Alle geluiden stoppen",
    "hotkey": "Sneltoets",
    "text": "Tekst typen",
    "open": "Programma / website openen",
    "app_mute": "Programma muten",
    "page": "Naar andere pagina",
}


DISPLAY_TYPES = ("now_playing", "clock", "weather", "pc_stats", "temps", "todo", "custom", "calendar")   # tegels die iets tonen


def run(action, settings):
    """Voert een actie uit. Geeft een korte melding terug (of None)."""
    kind = (action or {}).get("type", "none")

    if kind == "none":
        return None
    if kind == "discord_mute":
        winput.press_combo(settings["discord_mute_keys"])
        return None
    if kind == "discord_deafen":
        winput.press_combo(settings["discord_deafen_keys"])
        return None
    if kind == "media":
        winput.press_media(action.get("key", "play_pause"))
        return None
    if kind in DISPLAY_TYPES:
        # Weergave-tegels doen standaard niets; je kunt er wel een actie aan hangen.
        press = action.get("press") or {"type": "none"}
        if press.get("type") in DISPLAY_TYPES:
            return None
        return run(press, settings)
    if kind == "hotkey":
        winput.press_combo(action.get("keys", ""))
        return None
    if kind == "text":
        winput.type_text(action.get("text", ""))
        return None
    if kind == "sound":
        p = assets.path(action.get("asset"))
        if not p:
            raise RuntimeError("Geen geluid gekozen voor deze knop")
        per_sound = float(action.get("volume", 1.0))
        me = per_sound * float(settings.get("sound_volume_me", settings.get("sound_volume", 0.8)))
        call = per_sound * float(settings.get("sound_volume_call", settings.get("sound_volume", 0.8)))
        audio.play_sound(p, me, call, settings.get("sound_monitor_device"), settings.get("sound_discord_device"))
        return None
    if kind == "stop_sounds":
        audio.stop_all()
        return None
    if kind == "open":
        apps.open_target(action.get("target"), action.get("with") or None)
        return None
    if kind == "app_mute":
        state = audio.toggle_app_mute(action.get("app", ""))
        if state is None:
            return f"{action.get('app')} speelt nu geen geluid af"
        return f"{action.get('app')}: {'gemute' if state else 'geluid aan'}"
    if kind == "page":
        return None  # wordt in de interface afgehandeld
    raise RuntimeError(f"Onbekende actie: {kind}")


KNOB_TYPES = {
    "none": "Niets",
    "app_volume": "Volume van één programma",
    "master_volume": "Hoofdvolume van Windows",
    "hotkeys": "Twee sneltoetsen (links / rechts)",
}


def turn_knob(knob, direction):
    """direction = +1 (rechtsom) of -1 (linksom). Geeft een melding terug."""
    kind = knob.get("type", "none")
    if kind == "none":
        return None
    if kind == "app_volume":
        app = knob.get("app") or ""
        new = audio.change_app_volume(app, direction * int(knob.get("step", 4)))
        return f"{app} speelt nu niets af" if new is None else f"{app}: {new}%"
    if kind == "master_volume":
        winput.press_media("volume_up" if direction > 0 else "volume_down")
        return None
    if kind == "hotkeys":
        keys = knob.get("right_keys") if direction > 0 else knob.get("left_keys")
        if keys:
            winput.press_combo(keys)
        return None
    raise RuntimeError(f"Onbekend type draaiknop: {kind}")
