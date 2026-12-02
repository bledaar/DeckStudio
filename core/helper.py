"""De Deck Studio-helper: draait op de achtergrond, met alleen een icoontje
rechtsonder in de taakbalk (naast de klok).

- Start met Windows (als dat aan staat) en doet verder niets tot je deck iets vraagt.
- Laadt bewust GEEN zware onderdelen (geen browservenster, geen audio, geen
  mediabediening) zolang ze niet nodig zijn.
- Rechtsklik op het icoontje: Editor openen / Starten met Windows / Afsluiten.
  Dubbelklik (of klik): editor openen.

Later komt hier ook de verbinding met het scherm (USB) bij.
"""
import ctypes
import os
import subprocess
import sys
import threading
import time

from . import autostart, config

HELPER_MUTEX = "Local\\DeckStudio_Helper"
EDITOR_MUTEX = "Local\\DeckStudio_EenVenster"
_k32 = ctypes.windll.kernel32
_u32 = ctypes.windll.user32
_k32.CreateMutexW.restype = ctypes.c_void_p
_k32.OpenMutexW.restype = ctypes.c_void_p
_u32.FindWindowW.restype = ctypes.c_void_p
SYNCHRONIZE = 0x00100000


def mutex_exists(name):
    h = _k32.OpenMutexW(SYNCHRONIZE, False, name)
    if h:
        _k32.CloseHandle(ctypes.c_void_p(h))
        return True
    return False


def _clean_env():
    return {k: v for k, v in os.environ.items() if not k.startswith("DECKSTUDIO_")}


def _self_command(*args):
    """Hoe we onszelf opnieuw starten (als .exe, of met Python tijdens het ontwikkelen)."""
    if getattr(sys, "frozen", False):
        return [sys.executable, *args]
    main = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "main.py")
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return [pyw if os.path.exists(pyw) else sys.executable, main, *args]


def ensure_running():
    """Start de helper als hij nog niet draait (aangeroepen als de editor opent)."""
    if not mutex_exists(HELPER_MUTEX):
        subprocess.Popen(_self_command("--helper"), env=_clean_env(), close_fds=True)


def open_editor():
    if mutex_exists(EDITOR_MUTEX):
        hwnd = _u32.FindWindowW(None, "Deck Studio")
        if hwnd:
            _u32.ShowWindow(ctypes.c_void_p(hwnd), 9)
            _u32.SetForegroundWindow(ctypes.c_void_p(hwnd))
        return
    subprocess.Popen(_self_command(), env=_clean_env(), close_fds=True)


def _tray_image():
    """Hetzelfde logo als de app: paars vlak met gekleurde knopjes."""
    from PIL import Image, ImageDraw
    s = 64
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((2, 2, s - 2, s - 2), radius=12, fill=(27, 31, 46, 255))
    colors = [(124, 108, 255), (157, 145, 255), (88, 101, 242), (29, 185, 84)]
    for r in range(3):
        for c in range(3):
            x, y = 9 + c * 16, 9 + r * 16
            d.rounded_rectangle((x, y, x + 13, y + 13), radius=3, fill=colors[(r + c) % 4] + (255,))
    return img


def _serial_ports():
    """COM-poorten op deze pc (supersnel: uit het register, zonder extra libraries)."""
    import winreg
    ports = []
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DEVICEMAP\SERIALCOMM") as k:
            i = 0
            while True:
                try:
                    ports.append(winreg.EnumValue(k, i)[1]); i += 1
                except OSError:
                    break
    except OSError:
        pass
    return ports


class Helper:
    def __init__(self):
        self.cfg = config.load()
        self.mtime = self._mtime()
        self.status = "geen deck aangesloten"
        self.icon = None
        self.running = True

    @staticmethod
    def _mtime():
        try:
            return os.path.getmtime(config.CONFIG_PATH)
        except OSError:
            return 0.0

    # ---------------------------------------------------------- menu
    def _autostart_on(self, item=None):
        return autostart.is_enabled()

    def _toggle_autostart(self, icon, item):
        on = not autostart.is_enabled()
        autostart.set_enabled(on)
        self.cfg = config.load()
        self.cfg["settings"]["autostart"] = on
        config.save(self.cfg)
        self.mtime = self._mtime()

    @staticmethod
    def _version():
        from .version import VERSION
        return VERSION

    def _quit(self, icon, item):
        self.running = False
        icon.stop()

    def _title(self):
        return f"Deck Studio: {self.status}"

    # ---------------------------------------------------------- achtergrondwerk (bijna niets)
    # ---------------------------------------------------------- updates (GitHub Releases)
    UPDATE_EVERY = 6 * 3600

    def _update_loop(self):
        """Kijkt na 20 s en daarna elke 6 uur of er een nieuwe versie is.
        Automatisch installeren gebeurt alleen als de editor dicht is."""
        from . import updater
        time.sleep(20)
        while self.running:
            try:
                if not updater.is_dev():
                    info = updater.check()
                    updater.write_status(info)
                    if info.get("available"):
                        self.status = f"update {info['latest']} beschikbaar"
                        if self.icon:
                            self.icon.title = self._title()
                        if self.cfg["settings"].get("auto_update", True):
                            src = updater.download(info)
                            while self.running and mutex_exists(EDITOR_MUTEX):   # wachten tot de editor dicht is
                                time.sleep(30)
                            if self.running:
                                print(f"[helper] update naar {info['latest']} wordt geïnstalleerd")
                                updater.install(src)
                                self.running = False
                                if self.icon:
                                    self.icon.stop()
                                return
            except Exception as exc:
                print(f"[helper] update-check mislukt: {exc}")
            for _ in range(self.UPDATE_EVERY // 5):
                if not self.running:
                    return
                time.sleep(5)

    def _background(self):
        last_ports = None
        while self.running:
            # instellingen aangepast in de editor? (bv. 'Starten met Windows')
            m = self._mtime()
            if m != self.mtime:
                self.mtime = m
                try:
                    self.cfg = config.load()
                    autostart.sync(self.cfg["settings"].get("autostart", True))
                except Exception as exc:
                    print(f"[helper] instellingen lezen mislukt: {exc}")
            # deck zoeken (de echte verbinding komt er als het scherm binnen is)
            ports = _serial_ports()
            if ports != last_ports:
                last_ports = ports
                self.status = "geen deck aangesloten"
                if self.icon:
                    self.icon.title = self._title()
            time.sleep(5)

    def _watch_source(self):
        """Live updates: Python-code aangepast -> helper herstart zichzelf."""
        root = os.environ["DECKSTUDIO_SRC"]

        def snap():
            out = {}
            for folder in ("", "core"):
                d = os.path.join(root, folder)
                for f in os.listdir(d):
                    if f.endswith(".py"):
                        out[f] = os.path.getmtime(os.path.join(d, f))
            return out

        before = snap()
        while self.running:
            time.sleep(2)
            if snap() != before:
                time.sleep(0.8)
                print("[helper] code aangepast: helper herstart zichzelf")
                _k32.CloseHandle(ctypes.c_void_p(self._mutex))
                subprocess.Popen(_self_command("--helper"), env=_clean_env(), close_fds=True)
                self.running = False
                if self.icon:
                    self.icon.stop()
                return

    # ---------------------------------------------------------- starten
    def run(self):
        self._mutex = _k32.CreateMutexW(None, False, HELPER_MUTEX)
        if _k32.GetLastError() == 183:          # draait al
            return
        print(f"[helper] gestart {time.strftime('%H:%M:%S')}")
        try:
            autostart.sync(self.cfg["settings"].get("autostart", True))
        except Exception as exc:
            print(f"[helper] opstarten-met-Windows instellen mislukt: {exc}")

        import pystray
        menu = pystray.Menu(
            pystray.MenuItem("Editor openen", lambda icon, item: open_editor(), default=True),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Starten met Windows", self._toggle_autostart, checked=self._autostart_on),
            pystray.MenuItem(lambda item: f"Versie {self._version()}", None, enabled=False),
            pystray.MenuItem("Afsluiten", self._quit),
        )
        self.icon = pystray.Icon("DeckStudio", _tray_image(), self._title(), menu)
        threading.Thread(target=self._background, daemon=True).start()
        threading.Thread(target=self._update_loop, daemon=True).start()
        if os.environ.get("DECKSTUDIO_SRC"):
            threading.Thread(target=self._watch_source, daemon=True).start()
        self.icon.run()


def run():
    Helper().run()
