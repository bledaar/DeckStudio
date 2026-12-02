"""Deck Studio-helper automatisch laten starten met Windows.

Gebruikt de gewone 'Run'-lijst van Windows voor jouw gebruiker
(Taakbeheer → Opstarten toont hem daar ook, en daar kun je hem ook uitzetten).
"""
import os
import sys
import winreg

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
NAME = "Deck Studio"


def command():
    """Wat Windows bij het opstarten uitvoert: de helper, zonder venster."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --helper'
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    main = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "main.py")
    return f'"{pyw if os.path.exists(pyw) else sys.executable}" "{main}" --helper'


def is_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            value, _ = winreg.QueryValueEx(k, NAME)
            return bool(value)
    except OSError:
        return False


def set_enabled(on):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, NAME, 0, winreg.REG_SZ, command())
        else:
            try:
                winreg.DeleteValue(k, NAME)
            except FileNotFoundError:
                pass
    return is_enabled()


def sync(wanted):
    """Zorgt dat Windows doet wat in de instellingen staat (en het pad klopt)."""
    if not getattr(sys, "frozen", False):
        return is_enabled()          # tijdens het ontwikkelen niets aanpassen
    if wanted:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
                current, _ = winreg.QueryValueEx(k, NAME)
        except OSError:
            current = None
        if current != command():
            set_enabled(True)
    elif is_enabled():
        set_enabled(False)
    return is_enabled()
