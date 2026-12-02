"""Het echte icoon van een app ophalen, in hoge kwaliteit (256 x 256).

Werkt voor gewone programma's (.exe) en voor apps uit de Microsoft Store
(zoals Claude en Spotify). We vragen Windows zelf om het plaatje, net zoals
het Startmenu en de Verkenner dat doen.
"""
import ctypes
import os
from ctypes import POINTER, byref, c_void_p, wintypes

from PIL import Image

from . import config

try:
    import comtypes
    from comtypes import COMMETHOD, GUID, HRESULT, IUnknown
    HAVE_COM = True
except Exception:
    HAVE_COM = False

SIIGBF_BIGGERSIZEOK = 0x01
SIIGBF_ICONONLY = 0x04


class SIZE(ctypes.Structure):
    _fields_ = [("cx", ctypes.c_long), ("cy", ctypes.c_long)]


class BITMAP(ctypes.Structure):
    _fields_ = [("bmType", ctypes.c_long), ("bmWidth", ctypes.c_long), ("bmHeight", ctypes.c_long),
                ("bmWidthBytes", ctypes.c_long), ("bmPlanes", wintypes.WORD),
                ("bmBitsPixel", wintypes.WORD), ("bmBits", c_void_p)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", ctypes.c_long), ("biHeight", ctypes.c_long),
                ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", ctypes.c_long),
                ("biYPelsPerMeter", ctypes.c_long), ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD)]


if HAVE_COM:
    class IShellItemImageFactory(IUnknown):
        _iid_ = GUID("{bcc18b79-ba16-442f-80c4-8a59c30c463b}")
        _methods_ = [COMMETHOD([], HRESULT, "GetImage",
                               (["in"], SIZE, "size"), (["in"], ctypes.c_int, "flags"),
                               (["out"], POINTER(wintypes.HBITMAP), "phbm"))]


def _setup_types():
    """64-bits 'handvatten' moeten als pointer doorgegeven worden, anders krijg je een OverflowError."""
    gdi, user = ctypes.windll.gdi32, ctypes.windll.user32
    gdi.GetObjectW.argtypes = [wintypes.HANDLE, ctypes.c_int, c_void_p]
    gdi.GetDIBits.argtypes = [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT,
                              c_void_p, c_void_p, wintypes.UINT]
    gdi.DeleteObject.argtypes = [wintypes.HANDLE]
    user.GetDC.argtypes = [wintypes.HWND]
    user.GetDC.restype = wintypes.HDC
    user.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]


_setup_types()


def _hbitmap_to_image(hbmp):
    gdi = ctypes.windll.gdi32
    bm = BITMAP()
    gdi.GetObjectW(hbmp, ctypes.sizeof(bm), byref(bm))
    w, h = bm.bmWidth, bm.bmHeight
    bih = BITMAPINFOHEADER(biSize=ctypes.sizeof(BITMAPINFOHEADER), biWidth=w, biHeight=-h,
                           biPlanes=1, biBitCount=32, biCompression=0)
    buf = ctypes.create_string_buffer(w * h * 4)
    hdc = ctypes.windll.user32.GetDC(None)
    try:
        gdi.GetDIBits(hdc, hbmp, 0, h, buf, byref(bih), 0)
    finally:
        ctypes.windll.user32.ReleaseDC(None, hdc)
    img = Image.frombuffer("RGBA", (w, h), buf.raw, "raw", "BGRA", 0, 1)
    # Windows geeft 'voorvermenigvuldigde' kleuren; terugrekenen voorkomt donkere randjes.
    import numpy as np
    a = np.asarray(img).astype(np.float32)
    alpha = a[..., 3:4]
    rgb = np.where(alpha > 0, np.clip(a[..., :3] * 255.0 / np.maximum(alpha, 1), 0, 255), 0)
    return Image.fromarray(np.concatenate([rgb, alpha], axis=-1).astype(np.uint8), "RGBA")


def _shell_path(target):
    target = (target or "").strip()
    if target.lower().startswith("app:"):
        return "shell:AppsFolder\\" + target[4:]
    return target


def extract(target, size=256):
    """Haalt het icoon op voor 'app:<AppID>' of een pad. Geeft een asset-id terug."""
    if not HAVE_COM:
        raise RuntimeError("comtypes ontbreekt")
    path = _shell_path(target)
    if not path or path.lower().startswith(("http://", "https://")):
        raise RuntimeError("Websites hebben geen app-icoon; kies zelf een afbeelding")
    try:
        comtypes.CoInitialize()
    except OSError:
        pass
    fn = ctypes.windll.shell32.SHCreateItemFromParsingName
    fn.argtypes = [wintypes.LPCWSTR, c_void_p, POINTER(GUID), POINTER(c_void_p)]
    fn.restype = HRESULT
    ptr = c_void_p()
    fn(path, None, byref(IShellItemImageFactory._iid_), byref(ptr))
    factory = ctypes.cast(ptr, POINTER(IShellItemImageFactory))
    hbmp = factory.GetImage(SIZE(size, size), SIIGBF_ICONONLY | SIIGBF_BIGGERSIZEOK)
    try:
        img = _hbitmap_to_image(hbmp)
    finally:
        ctypes.windll.gdi32.DeleteObject(hbmp)
    bbox = img.getbbox()
    if bbox is None:
        raise RuntimeError("Windows gaf een leeg icoon terug")
    # Bijsnijden tot het icoon zelf en vierkant maken
    img = img.crop(bbox)
    side = max(img.size)
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.paste(img, ((side - img.width) // 2, (side - img.height) // 2), img)
    canvas = canvas.resize((256, 256), Image.LANCZOS) if side != 256 else canvas
    asset_id = f"icon_{config.new_id()}.png"
    canvas.save(os.path.join(config.ASSET_DIR, asset_id), optimize=True)
    return asset_id
