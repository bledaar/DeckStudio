"""Deck Studio: de app voor je zelfgemaakte stream deck.

Starten tijdens het ontwikkelen:   python main.py
Snelkoppeling maken en stoppen:    python main.py --maak-snelkoppeling
"""
import os
import sys
import threading
import time
import traceback


# ---------------------------------------------------------------- internet-markering
def _verwijder_internet_markering():
    """Windows markeert bestanden uit een gedownloade zip als 'van internet'
    (een verborgen :Zone.Identifier bij elk bestand). Dan weigert .NET
    Python.Runtime.dll te laden en crasht het venster. Daarom halen we die
    markering weg bij alle bestanden van de app zelf (niet daarbuiten)."""
    if not getattr(sys, "frozen", False) or os.name != "nt":
        return
    app_dir = os.path.dirname(sys.executable)
    # snelle check: alleen de hele map doorlopen als er echt markeringen zijn
    probes = (sys.executable, os.path.join(app_dir, "_internal", "pythonnet", "runtime", "Python.Runtime.dll"))
    if not any(os.path.exists(p + ":Zone.Identifier") for p in probes):
        return
    for root, _dirs, files in os.walk(app_dir):
        for f in files:
            try:
                os.remove(os.path.join(root, f) + ":Zone.Identifier")
            except OSError:
                pass


_verwijder_internet_markering()


# ---------------------------------------------------------------- live updates
# Staat de broncode (main.py, core/, web/) naast de .exe (zoals op de pc waar hij
# gemaakt wordt), dan draait de .exe die broncode. Zo werkt een aanpassing meteen,
# zonder de .exe opnieuw te bouwen. In het deelpakket voor vrienden staat er geen
# broncode naast, en dan gebruikt hij gewoon de ingebouwde versie.

def _source_root():
    if not getattr(sys, "frozen", False):
        return None
    exe_dir = os.path.dirname(sys.executable)
    for cand in (os.path.join(exe_dir, "..", ".."), os.path.join(exe_dir, "..")):
        cand = os.path.abspath(cand)
        if all(os.path.exists(os.path.join(cand, p)) for p in ("main.py", "core", "web")):
            return cand
    return None


class _SourceFinder:
    """Laadt 'core' uit de broncode in plaats van de versie die in de .exe zit."""

    def __init__(self, root):
        self.root = root

    def find_spec(self, name, path=None, target=None):
        import importlib.machinery
        if name == "core":
            return importlib.machinery.PathFinder.find_spec(name, [self.root])
        if name.startswith("core."):
            return importlib.machinery.PathFinder.find_spec(name, path)
        return None


if (__name__ == "__main__" and getattr(sys, "frozen", False)
        and not os.environ.get("DECKSTUDIO_SRC") and "--ingebouwd" not in sys.argv):
    _src = _source_root()
    if _src:
        os.environ["DECKSTUDIO_SRC"] = _src
        _finder = _SourceFinder(_src)
        sys.meta_path.insert(0, _finder)
        sys.path.insert(0, _src)
        import runpy
        try:
            runpy.run_path(os.path.join(_src, "main.py"), run_name="__main__")
            sys.exit(0)
        except SystemExit:
            raise
        except Exception:
            if os.environ.get("DECKSTUDIO_STARTED"):
                raise
            # De broncode start niet (bv. een fout die ik net maakte): gebruik de ingebouwde versie
            _err = traceback.format_exc()
            os.environ.pop("DECKSTUDIO_SRC", None)
            sys.meta_path.remove(_finder)
            sys.path.remove(_src)
            for _m in [m for m in sys.modules if m == "core" or m.startswith("core.")]:
                del sys.modules[_m]
            os.environ["DECKSTUDIO_SOURCE_ERROR"] = _err[-1500:]

from core import config  # noqa: E402

# In de .exe is er geen zwart venster, dus schrijven we meldingen naar een logbestand.
if sys.stdout is None or sys.stderr is None:
    _log = open(os.path.join(config.DATA_DIR, "log.txt"), "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or _log
    sys.stderr = sys.stderr or _log
if os.environ.get("DECKSTUDIO_SOURCE_ERROR"):
    print("[live] broncode start niet, ingebouwde versie gebruikt:\n" + os.environ["DECKSTUDIO_SOURCE_ERROR"])

# De helper (icoontje rechtsonder) laadt bewust niets van het zware werk hieronder
# (geen browservenster, geen audio): daarom splitsen we hier al af.
if __name__ == "__main__" and "--helper" in sys.argv:
    from core import helper as _helper
    _helper.run()
    sys.exit(0)

import webview  # noqa: E402

from core import actions, apps, assets, audio, export, icons, media, plugins, presets, shortcut, widgets  # noqa: E402


def _dialog_type():
    fd = getattr(webview, "FileDialog", None)
    return fd.OPEN if fd else webview.OPEN_DIALOG


IMAGE_FILTER = ("Afbeeldingen (*.png;*.jpg;*.jpeg;*.gif;*.bmp;*.webp;*.ico)",)
SOUND_FILTER = ("Geluiden (*.wav;*.mp3;*.ogg;*.flac)",)


def safe(fn):
    """Fouten worden netjes teruggegeven aan de interface in plaats van te crashen."""
    def wrapper(*args, **kwargs):
        try:
            return {"ok": True, "data": fn(*args, **kwargs)}
        except Exception as exc:
            traceback.print_exc()
            return {"ok": False, "error": str(exc)}
    wrapper.__name__ = fn.__name__
    return wrapper


class Api:
    """Alles wat de HTML-interface kan aanroepen via window.pywebview.api.<naam>()."""

    def __init__(self):
        self._window = None
        self._cfg = config.load()
        self._mtime = self._disk_mtime()
        self._toggles = {}   # (pagina-id, knopnummer) -> True/False
        self._lock = threading.RLock()

    # ------------------------------------------------------------ helpers
    @staticmethod
    def _disk_mtime():
        try:
            return os.path.getmtime(config.CONFIG_PATH)
        except OSError:
            return 0.0

    def _save(self):
        """Opslaan en onthouden wanneer, zodat we wijzigingen van buitenaf herkennen."""
        config.save(self._cfg)
        self._mtime = self._disk_mtime()

    def _reload_if_changed(self):
        """Is config.json door iets anders aangepast (een ander venster, een script)?
        Dan die versie laden in plaats van hem te overschrijven met oude gegevens."""
        m = self._disk_mtime()
        if m > self._mtime + 0.01:
            self._cfg = config.load()
            self._mtime = m
            return True
        return False

    def _pick(self, filters):
        result = self._window.create_file_dialog(_dialog_type(), allow_multiple=False, file_types=filters)
        if not result:
            return None
        return result[0] if isinstance(result, (list, tuple)) else result

    def _asset_urls(self):
        ids = set()
        s = self._cfg["settings"]
        for key in ("background", "shortcut_icon", "app_bg"):
            if s.get(key):
                ids.add(s[key])
        for page in self._cfg["pages"]:
            for b in page["buttons"]:
                for icon in (b.get("icon"), (b.get("toggle") or {}).get("icon")):
                    if icon and icon.get("kind") == "image":
                        ids.add(icon["asset"])
        return {i: assets.data_url(i) for i in ids}

    # ------------------------------------------------------------ algemeen
    @safe
    def get_state(self):
        with self._lock:
            self._reload_if_changed()
            return {
                "config": self._cfg,
                "assets": self._asset_urls(),
                "action_types": actions.ACTION_TYPES,
                "knob_types": actions.KNOB_TYPES,
                "toggles": {f"{k[0]}:{k[1]}": v for k, v in self._toggles.items()},
                "data_dir": config.DATA_DIR,
                "frozen": bool(getattr(sys, "frozen", False)),
                "features": {"sound": audio.HAVE_SOUND, "app_volume": audio.HAVE_PYCAW,
                             "now_playing": media.HAVE_WINRT},
            }

    @safe
    def save_config(self, cfg):
        with self._lock:
            if self._reload_if_changed():
                return {"stale": True}       # de interface laadt dan de nieuwe versie opnieuw
            self._cfg = config._merge_defaults(cfg)
            self._save()
            return {"stale": False}

    @safe
    def config_changed(self):
        """Wordt om de paar seconden gevraagd door de interface."""
        with self._lock:
            return self._reload_if_changed()

    @safe
    def list_devices(self):
        return {"outputs": audio.list_output_devices(), "apps": audio.list_audio_apps()}

    @safe
    def list_apps(self, refresh=False):
        """Startmenu-apps + gevonden browsers, voor de knop 'kies een app'."""
        return {"apps": apps.list_start_apps(bool(refresh)), "browsers": apps.list_browsers()}

    # ------------------------------------------------------------ bibliotheek (knop-, pagina- en thema-presets)
    @safe
    def library_get(self):
        from core import library
        return library.get()

    @safe
    def library_add(self, kind, item):
        from core import library
        return library.add(kind, item)

    @safe
    def library_remove(self, kind, item_id):
        from core import library
        return library.remove(kind, item_id)

    @safe
    def remove_icon_bg(self, asset_id):
        """Effen achtergrond (of nep-ruitjespatroon) uit een bestaand icoon halen."""
        new = assets.remove_icon_background(asset_id)
        return {"asset": new, "url": assets.data_url(new)} if new else None

    @safe
    def app_icon(self, target):
        """Het echte icoon van een app of programma als afbeelding voor een knop."""
        aid = icons.extract(target)
        return {"asset": aid, "url": assets.data_url(aid)}

    # ------------------------------------------------------------ widgets
    @safe
    def widget_data(self, wants):
        """Alleen ophalen wat er echt op het deck staat. wants = ['weather', 'pc', 'temps']"""
        out = {}
        if "weather" in wants:
            out["weather"] = widgets.weather(self._cfg["settings"].get("weather_place"))
        if "pc" in wants or "temps" in wants:
            hw = widgets.hw_stats(want_cpu_temp="temps" in wants)
            if "pc" in wants:
                out["pc"] = widgets.pc_stats() | {k: hw[k] for k in ("gpu", "gpu_name", "vram_used", "vram_total", "has_nvidia")}
            if "temps" in wants:
                out["temps"] = {k: hw[k] for k in ("cpu_temp", "cpu_temp_source", "gpu_temp", "gpu_name", "has_nvidia")}
        return out

    # ------------------------------------------------------------ eigen widgets
    @safe
    def custom_widgets(self):
        return plugins.list_widgets()

    @safe
    def custom_data(self, wid, settings):
        return plugins.run(wid, settings)

    @safe
    def create_custom_widget(self, name):
        path = plugins.create(name)
        editor = plugins.open_in_editor(path)
        return {"id": os.path.basename(path), "editor": editor}

    @safe
    def open_custom_widget(self, wid):
        return plugins.open_in_editor(os.path.join(plugins.PLUGIN_DIR, os.path.basename(wid)))

    @safe
    def open_widget_folder(self):
        plugins.open_folder()
        return True

    # ------------------------------------------------------------ delen / exporteren
    def _save_dialog(self, filename, filters):
        fd = getattr(webview, "FileDialog", None)
        kind = fd.SAVE if fd else webview.SAVE_DIALOG
        r = self._window.create_file_dialog(kind, save_filename=filename, file_types=filters)
        if not r:
            return None
        return r[0] if isinstance(r, (list, tuple)) else r

    @safe
    def export_setup(self):
        dest = self._save_dialog("Mijn Deck Studio setup.deckstudio", ("Deck Studio setup (*.deckstudio)",))
        if not dest:
            return None
        with self._lock:
            return export.export_setup(self._cfg, dest)

    @safe
    def pick_setup_file(self):
        src = self._pick(("Deck Studio setup (*.deckstudio)",))
        if not src:
            return None
        info = export.inspect_setup(src)
        info.update(path=src, name=os.path.splitext(os.path.basename(src))[0])
        return info

    @safe
    def import_setup(self, path, name, allow_widgets):
        with self._lock:
            return export.import_setup(path, self._cfg, name, bool(allow_widgets))

    @safe
    def make_share_package(self):
        # let op: pywebview staat in de naam van een filter alleen letters, cijfers en spaties toe
        dest = self._save_dialog("Deck Studio.zip", ("Zip bestand (*.zip)",))
        if not dest:
            return None
        return export.make_share_package(dest)

    @safe
    def calendar_events(self, urls, days=2):
        """Afspraken uit de agendalinks van een agenda-widget (vandaag + morgen)."""
        from core import calendar_feed
        return calendar_feed.events(urls or [], int(days or 2))

    @safe
    def weather_for(self, place):
        """Weer voor één plaats (elke weer-widget kan een eigen plaats hebben)."""
        return widgets.weather(place or self._cfg["settings"].get("weather_place"))

    @safe
    def search_places(self, name):
        return widgets.search_places(name)

    # ------------------------------------------------------------ presets
    @safe
    def list_presets(self):
        return presets.list_presets()

    @safe
    def save_preset(self, name):
        with self._lock:
            return presets.save(self._cfg, name)

    @safe
    def load_preset(self, name):
        with self._lock:
            presets.save(self._cfg, "Automatische backup")   # vangnet: wat er nu staat
            self._cfg = presets.load(self._cfg, name)
            self._save()
            self._toggles.clear()
        return self.get_state()["data"]

    @safe
    def delete_preset(self, name):
        presets.delete(name)
        return True

    @safe
    def save_generated_background(self, b64, kind):
        """kind = 'deck' (schermgrootte van het deck) of 'app' (1920x1080)."""
        import base64
        size = self._cfg["settings"].get("screen", "800x480") if kind == "deck" else "1920x1080"
        aid = assets.import_background_bytes(base64.b64decode(b64), size)
        return {"asset": aid, "url": assets.data_url(aid)}

    @safe
    def pick_app_background(self):
        src = self._pick(IMAGE_FILTER)
        if not src:
            return None
        aid = assets.import_background(src, "1920x1080")
        return {"asset": aid, "url": assets.data_url(aid)}

    @safe
    def now_playing(self):
        return media.now_playing()

    # ------------------------------------------------------------ updates
    @safe
    def update_info(self):
        from core import updater
        from core.version import VERSION
        return {"current": VERSION, "dev": updater.is_dev(), "status": updater.read_status(),
                "auto": self._cfg["settings"].get("auto_update", True)}

    @safe
    def check_update(self):
        from core import updater
        info = updater.check()
        updater.write_status(info)
        return info

    @safe
    def set_auto_update(self, on):
        with self._lock:
            self._cfg["settings"]["auto_update"] = bool(on)
            self._save()
        return bool(on)

    @safe
    def install_update(self):
        """Nu bijwerken: downloaden, vervang-script starten en Deck Studio afsluiten."""
        from core import updater
        info = updater.check()
        if not info.get("available"):
            raise RuntimeError("Je hebt al de nieuwste versie")
        src = updater.download(info)
        updater.install(src, reopen_editor=True)

        def bye():
            time.sleep(0.8)
            try:
                self._window.destroy()
            finally:
                os._exit(0)
        threading.Thread(target=bye, daemon=True).start()
        return info["latest"]

    @safe
    def set_autostart(self, on):
        """Helper wel/niet laten starten met Windows."""
        from core import autostart
        with self._lock:
            self._cfg["settings"]["autostart"] = bool(on)
            self._save()
        return autostart.set_enabled(bool(on)) if getattr(sys, "frozen", False) else bool(on)

    @safe
    def autostart_state(self):
        from core import autostart
        return {"enabled": autostart.is_enabled(), "frozen": bool(getattr(sys, "frozen", False))}

    @safe
    def open_url(self, url):
        """Opent een website in je standaardbrowser (alleen https)."""
        if not str(url).startswith("https://"):
            raise RuntimeError("Alleen https-links")
        apps.open_target(url)
        return True

    @safe
    def open_data_folder(self):
        os.startfile(config.DATA_DIR)
        return True

    # ------------------------------------------------------------ bestanden kiezen
    @safe
    def pick_icon(self):
        src = self._pick(IMAGE_FILTER)
        if not src:
            return None
        aid = assets.import_icon(src)
        return {"asset": aid, "url": assets.data_url(aid)}

    @safe
    def pick_background(self):
        src = self._pick(IMAGE_FILTER)
        if not src:
            return None
        aid = assets.import_background(src, self._cfg["settings"].get("screen", "800x480"))
        return {"asset": aid, "url": assets.data_url(aid)}

    @safe
    def pick_sound(self):
        src = self._pick(SOUND_FILTER)
        if not src:
            return None
        aid, name = assets.import_sound(src)
        return {"asset": aid, "name": name}

    @safe
    def pick_sounds(self):
        """Meerdere geluiden tegelijk kiezen (voor de soundboard-pagina)."""
        result = self._window.create_file_dialog(_dialog_type(), allow_multiple=True, file_types=SOUND_FILTER)
        if not result:
            return []
        files = [result] if isinstance(result, str) else list(result)
        out = []
        for src in files:
            aid, name = assets.import_sound(src)
            out.append({"asset": aid, "name": name})
        return out

    @safe
    def import_sound_data(self, filename, b64):
        """Een geluid dat op de app gesleept is (inhoud als base64)."""
        import base64
        aid, name = assets.import_sound_bytes(filename, base64.b64decode(b64))
        return {"asset": aid, "name": name}

    @safe
    def test_discord_sound(self):
        """Korte 'ding-dong' alleen naar de Discord-uitgang, om te testen met de microfoontest van Discord."""
        s = self._cfg["settings"]
        if not s.get("sound_discord_device"):
            raise RuntimeError("Kies eerst bij 'Geluid naar Discord sturen via' een uitgang")
        audio.play_test_tone(s["sound_discord_device"])
        return True

    @safe
    def pick_shortcut_icon(self):
        src = self._pick(IMAGE_FILTER)
        if not src:
            return None
        aid = assets.import_shortcut_icon(src)
        return {"asset": aid, "url": assets.data_url(aid)}

    # ------------------------------------------------------------ snelkoppeling
    @safe
    def create_shortcut(self, name, icon_asset):
        with self._lock:
            s = self._cfg["settings"]
            if not shortcut.clean_name(name):
                raise RuntimeError("Geef de snelkoppeling een naam")
            lnk = shortcut.create(name, icon_asset, s.get("shortcut_path"))
            s.update(shortcut_name=shortcut.clean_name(name), shortcut_icon=icon_asset, shortcut_path=lnk)
            self._save()
            return lnk

    def _sync_shortcut(self):
        """Bij het opstarten: zorgt dat de snelkoppeling op het bureaublad bestaat,
        de juiste naam en het juiste logo heeft, en naar deze app wijst."""
        s = self._cfg["settings"]
        try:
            from core import autostart
            autostart.sync(s.get("autostart", True))
        except Exception as exc:
            print(f"[opstarten] instellen mislukt: {exc}")
        if not getattr(sys, "frozen", False) or not s.get("shortcut_auto", True):
            return
        try:
            lnk = shortcut.create(s.get("shortcut_name") or "Deck Studio", s.get("shortcut_icon"), s.get("shortcut_path"))
            with self._lock:
                if s.get("shortcut_path") != lnk:
                    s["shortcut_path"] = lnk
                    self._save()
        except Exception as exc:
            print(f"[snelkoppeling] bijwerken mislukt: {exc}")

    # ------------------------------------------------------------ knoppen
    @safe
    def press(self, page_id, index):
        with self._lock:
            page = next((p for p in self._cfg["pages"] if p["id"] == page_id), None)
            if page is None:
                raise RuntimeError("Pagina bestaat niet meer")
            btn = page["buttons"][index]
            settings = dict(self._cfg["settings"])
        message = actions.run(btn["action"], settings)
        toggled = None
        if btn.get("toggle", {}).get("enabled"):
            key = (page_id, index)
            with self._lock:
                self._toggles[key] = not self._toggles.get(key, False)
                toggled = self._toggles[key]
        return {"message": message, "toggled": toggled}

    @safe
    def reset_toggles(self):
        with self._lock:
            self._toggles.clear()
        return True

    @safe
    def test_sound(self, asset_id, volume=1.0):
        actions.run({"type": "sound", "asset": asset_id, "volume": volume}, self._cfg["settings"])
        return True

    @safe
    def send_keys_later(self, combo, delay=3):
        """Voor Discord: klik in Discord op 'sneltoets opnemen', de app drukt de toets dan voor je in."""
        from core import winput
        winput.parse_combo(combo)  # meteen controleren of de toetsen kloppen

        def later():
            time.sleep(float(delay))
            winput.press_combo(combo)
        threading.Thread(target=later, daemon=True).start()
        return True

    # ------------------------------------------------------------ draaiknoppen
    @safe
    def turn_knob(self, index, direction):
        knob = self._cfg["settings"]["knobs"][index]
        return actions.turn_knob(knob, 1 if direction > 0 else -1)

    @safe
    def press_knob(self, index):
        knob = self._cfg["settings"]["knobs"][index]
        return actions.run(knob.get("press") or {"type": "none"}, self._cfg["settings"])


def already_running():
    """Staat Deck Studio al open? Dan halen we dat venster naar voren in plaats van
    een tweede te openen. (Een oud tweede venster kan anders je nieuwe instellingen
    overschrijven met verouderde gegevens.)"""
    import ctypes
    k32, u32 = ctypes.windll.kernel32, ctypes.windll.user32
    k32.CreateMutexW.restype = ctypes.c_void_p
    already_running._mutex = k32.CreateMutexW(None, False, "Local\\DeckStudio_EenVenster")  # blijft open zolang de app draait
    if k32.GetLastError() != 183:   # 183 = ERROR_ALREADY_EXISTS
        return False
    u32.FindWindowW.restype = ctypes.c_void_p
    hwnd = u32.FindWindowW(None, "Deck Studio")
    if hwnd:
        u32.ShowWindow(ctypes.c_void_p(hwnd), 9)          # 9 = herstellen als hij geminimaliseerd is
        u32.SetForegroundWindow(ctypes.c_void_p(hwnd))
    return True


def main():
    if "--zelftest" in sys.argv:
        # Controleert of alle onderdelen werken; resultaat staat in Documenten\Deck Studio\log.txt
        media.start()
        time.sleep(4)
        try:
            test_icon = icons.extract("app:Microsoft.Windows.Explorer")
            assets.delete(test_icon)
            icon_ok = True
        except Exception as exc:
            icon_ok = f"FOUT: {exc}"
        w = widgets.weather({"name": "test", "lat": 52.37, "lon": 4.89})   # neutrale testlocatie
        widgets.hw_stats(); time.sleep(2.5)
        custom = {x["id"]: ("ok" if "__error" not in plugins.run(x["id"], {}) else "FOUT") for x in plugins.list_widgets()}
        from core import calendar_feed
        day = time.strftime("%Y%m%d")
        calendar_feed._fetch = lambda url: ("BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nUID:1\r\nDTSTART;TZID=Europe/Brussels:"
                                            f"{day}T235800\r\nSUMMARY:test\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n").encode()
        cal = calendar_feed.events(["https://test"], 1)
        print("ZELFTEST", {"agenda": len(cal["events"]) if not cal["errors"] else cal["errors"],"app_iconen": icon_ok, "weer": "temp" in w or w.get("error"), "pc": widgets.pc_stats().get("ram"),
                           "gpu": widgets.hw_stats().get("gpu_name"), "eigen_widgets": custom,"geluid": audio.HAVE_SOUND, "volume_per_app": audio.HAVE_PYCAW,
                           "nu_aan_het_spelen": media.HAVE_WINRT, "uitgangen": len(audio.list_output_devices()),
                           "titel": media.now_playing().get("title")})
        return

    if "--maak-snelkoppeling" in sys.argv:
        cfg = config.load()
        s = cfg["settings"]
        lnk = shortcut.create(s.get("shortcut_name") or "Deck Studio", s.get("shortcut_icon"), s.get("shortcut_path"))
        s["shortcut_path"] = lnk
        config.save(cfg)
        print(f"Snelkoppeling gemaakt: {lnk}")
        return

    if already_running():
        return

    print(f"[start] {time.strftime('%H:%M:%S')} code uit: {os.environ.get('DECKSTUDIO_SRC') or 'ingebouwde versie'}")
    try:
        from core import helper
        helper.ensure_running()            # de helper hoort er altijd bij
    except Exception as exc:
        print(f"[start] helper starten mislukt: {exc}")
    media.start()
    api = Api()
    window = webview.create_window(
        "Deck Studio", url=config.resource_path("web", "index.html"), js_api=api,
        width=1320, height=860, min_size=(1100, 700), background_color="#0f111a")
    api._window = window
    threading.Thread(target=api._sync_shortcut, daemon=True).start()
    if os.environ.get("DECKSTUDIO_SRC"):
        threading.Thread(target=watch_source, args=(window,), daemon=True).start()
    os.environ["DECKSTUDIO_STARTED"] = "1"
    webview.start(debug="--debug" in sys.argv)


def _snapshot(root, folder, exts):
    out = {}
    base = os.path.join(root, folder) if folder else root
    for dirpath, _, files in os.walk(base):
        if "__pycache__" in dirpath:
            continue
        for f in files:
            if f.endswith(exts) and not f.startswith("__test"):
                p = os.path.join(dirpath, f)
                try:
                    out[p] = os.path.getmtime(p)
                except OSError:
                    pass
        if not folder:
            break   # alleen de bovenste map (main.py), niet .venv/dist/...
    return out


def watch_source(window):
    """Live updates: interface aangepast -> venster herladen; Python aangepast -> app herstart zichzelf."""
    root = os.environ["DECKSTUDIO_SRC"]
    web = _snapshot(root, "web", (".html", ".css", ".js"))
    py = {**_snapshot(root, "", (".py",)), **_snapshot(root, "core", (".py",))}
    while True:
        time.sleep(1.0)
        web2 = _snapshot(root, "web", (".html", ".css", ".js"))
        py2 = {**_snapshot(root, "", (".py",)), **_snapshot(root, "core", (".py",))}
        if py2 != py:
            time.sleep(0.8)            # even wachten tot alle bestanden geschreven zijn
            print("[live] Python-code aangepast: app herstart zichzelf")
            restart_self(window)
            return
        if web2 != web:
            web = web2
            time.sleep(0.3)
            print("[live] interface aangepast: venster herladen")
            try:
                window.evaluate_js("location.reload()")
            except Exception as exc:
                print(f"[live] herladen mislukt: {exc}")


def restart_self(window):
    """Start een nieuwe Deck Studio en sluit deze. Je instellingen staan al op schijf."""
    import ctypes
    import subprocess
    m = getattr(already_running, "_mutex", None)
    if m:
        ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(m))   # zodat de nieuwe mag starten
    env = {k: v for k, v in os.environ.items() if not k.startswith("DECKSTUDIO_")}
    subprocess.Popen([sys.executable], env=env, close_fds=True)
    try:
        window.destroy()
    finally:
        time.sleep(0.5)
        os._exit(0)


if __name__ == "__main__":
    main()
