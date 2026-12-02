"""Afbeeldingen en geluiden importeren.

Afbeeldingen worden meteen op het juiste formaat gezet, zodat het deck
(en straks de ESP32) niet met enorme foto's hoeft te werken.
"""
import base64
import mimetypes
import os
import re
import shutil

from PIL import Image, ImageOps

from . import config

ICON_SIZE = 256
SOUND_EXT = {".wav", ".mp3", ".ogg", ".flac"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".ico"}


def path(asset_id):
    if not asset_id:
        return None
    p = os.path.join(config.ASSET_DIR, os.path.basename(asset_id))
    return p if os.path.exists(p) else None


def remove_plain_background(img, tol=38):
    """Haalt een effen achtergrond (of een nep-'doorzichtig' ruitjespatroon) weg.

    Werkt alleen als de rand van het plaatje grotendeels uit 1 of 2 kleuren bestaat.
    Alleen pixels die met de rand verbonden zijn worden doorzichtig, dus wit ín het
    logo (zoals het driehoekje van YouTube) blijft staan.
    Geeft het plaatje terug, en of er iets weggehaald is."""
    import numpy as np
    img = img.convert("RGBA")
    a = np.asarray(img).astype(np.int16)
    h, w = a.shape[:2]
    if (a[..., 3] < 250).mean() > 0.02:
        return img, False                     # heeft al echte doorzichtigheid
    rgb = a[..., :3]
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
    # de 1 of 2 meest voorkomende randkleuren (afgerond, zodat licht ruis niet uitmaakt)
    q = (border // 8) * 8
    colors, counts = np.unique(q, axis=0, return_counts=True)
    order = np.argsort(-counts)
    bg = [colors[i] + 4 for i in order[:2] if counts[i] / len(q) > 0.08]
    if not bg:
        return img, False
    dist = np.min([np.abs(rgb - c).max(axis=-1) for c in bg], axis=0)
    near = dist <= tol
    if near[[0, -1], :].mean() < 0.8 and near[:, [0, -1]].mean() < 0.8:
        return img, False                     # rand is geen effen achtergrond: niets doen
    # vanaf de rand 'inkleuren' (flood fill) binnen de pixels die op de achtergrond lijken
    region = np.zeros_like(near)
    region[0, :] = near[0, :]; region[-1, :] = near[-1, :]
    region[:, 0] |= near[:, 0]; region[:, -1] |= near[:, -1]
    while True:
        grown = region.copy()
        grown[1:, :] |= region[:-1, :]; grown[:-1, :] |= region[1:, :]
        grown[:, 1:] |= region[:, :-1]; grown[:, :-1] |= region[:, 1:]
        grown &= near
        if (grown == region).all():
            break
        region = grown
    if region.mean() < 0.03:
        return img, False
    alpha = a[..., 3].copy()
    alpha[region] = 0
    # zachte rand: pixels naast de weggehaalde achtergrond half doorzichtig maken
    edge = np.zeros_like(region)
    edge[1:, :] |= region[:-1, :]; edge[:-1, :] |= region[1:, :]
    edge[:, 1:] |= region[:, :-1]; edge[:, :-1] |= region[:, 1:]
    edge &= ~region
    soft = np.clip((dist - tol) / (tol * 2.0), 0, 1)
    alpha[edge] = (alpha[edge] * np.maximum(soft[edge], 0.35)).astype(np.int16)
    out = np.dstack([a[..., :3], alpha]).astype(np.uint8)
    return Image.fromarray(out, "RGBA"), True


def import_icon(src):
    """Knop-icoon: vierkant, max 256x256, PNG met transparantie.
    Een effen achtergrond (of nep-ruitjespatroon) wordt automatisch weggehaald."""
    img = Image.open(src)
    img = ImageOps.exif_transpose(img).convert("RGBA")
    img, _ = remove_plain_background(img)
    bbox = img.getbbox()                      # lege randen eraf, zodat het logo zo groot mogelijk is
    if bbox:
        img = img.crop(bbox)
    img.thumbnail((ICON_SIZE, ICON_SIZE), Image.LANCZOS)
    canvas = Image.new("RGBA", (ICON_SIZE, ICON_SIZE), (0, 0, 0, 0))
    canvas.paste(img, ((ICON_SIZE - img.width) // 2, (ICON_SIZE - img.height) // 2), img)
    asset_id = f"icon_{config.new_id()}.png"
    canvas.save(os.path.join(config.ASSET_DIR, asset_id), optimize=True)
    return asset_id


def remove_icon_background(asset_id):
    """Voor een icoon dat al op een knop staat. Geeft een nieuw asset-id terug (of None)."""
    p = path(asset_id)
    if not p:
        raise RuntimeError("Afbeelding niet gevonden")
    img, changed = remove_plain_background(Image.open(p))
    if not changed:
        return None
    bbox = img.getbbox()
    if bbox:
        img = img.crop(bbox)
    img.thumbnail((ICON_SIZE, ICON_SIZE), Image.LANCZOS)
    canvas = Image.new("RGBA", (ICON_SIZE, ICON_SIZE), (0, 0, 0, 0))
    canvas.paste(img, ((ICON_SIZE - img.width) // 2, (ICON_SIZE - img.height) // 2), img)
    new_id = f"icon_{config.new_id()}.png"
    canvas.save(os.path.join(config.ASSET_DIR, new_id), optimize=True)
    return new_id


def import_background(src, screen="800x480"):
    """Achtergrond: bijgesneden tot precies de schermgrootte."""
    w, h = (int(x) for x in screen.lower().split("x"))
    img = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    img = ImageOps.fit(img, (w, h), Image.LANCZOS)
    asset_id = f"bg_{config.new_id()}.jpg"
    img.save(os.path.join(config.ASSET_DIR, asset_id), quality=90)
    return asset_id


_JUNK = re.compile(
    r"\b(made with voicemod|voicemod|sound ?effects?|sfx|myinstants|free download|download|"
    r"meme sound|ringtone|hq|hd|official)\b", re.IGNORECASE)


def clean_sound_name(filename):
    """'goodbye-my-ninja-back-to-the-lobby-made-with-Voicemod.mp3' -> 'Goodbye my ninja back to the lobby'"""
    name = os.path.splitext(os.path.basename(filename))[0]
    name = re.sub(r"[_\-.]+", " ", name)
    name = re.sub(r"[\(\[][^\)\]]*[\)\]]", " ", name)      # (Sound Effect), [HD] ...
    name = _JUNK.sub(" ", name)
    name = re.sub(r"\s+", " ", name).strip(" -")
    if not name:
        name = os.path.splitext(os.path.basename(filename))[0]
    return name[:1].upper() + name[1:]


def import_sound(src):
    ext = os.path.splitext(src)[1].lower()
    if ext not in SOUND_EXT:
        raise ValueError("Alleen .wav, .mp3, .ogg of .flac")
    name = clean_sound_name(src)
    asset_id = f"snd_{config.new_id()}{ext}"
    shutil.copyfile(src, os.path.join(config.ASSET_DIR, asset_id))
    return asset_id, name


def import_background_bytes(data, screen="800x480"):
    """Een zelfgemaakte achtergrond (gemaakt in de achtergrondmaker) opslaan."""
    from io import BytesIO
    w, h = (int(x) for x in screen.lower().split("x"))
    img = ImageOps.fit(Image.open(BytesIO(data)).convert("RGB"), (w, h), Image.LANCZOS)
    asset_id = f"bg_{config.new_id()}.jpg"
    img.save(os.path.join(config.ASSET_DIR, asset_id), quality=92)
    return asset_id


def import_sound_bytes(filename, data):
    """Voor geluiden die je op de app sleept (de browser geeft geen pad, alleen de inhoud)."""
    ext = os.path.splitext(filename)[1].lower()
    if ext not in SOUND_EXT:
        raise ValueError("Alleen .wav, .mp3, .ogg of .flac")
    if len(data) > 30_000_000:
        raise ValueError("Dit geluid is groter dan 30 MB")
    asset_id = f"snd_{config.new_id()}{ext}"
    with open(os.path.join(config.ASSET_DIR, asset_id), "wb") as f:
        f.write(data)
    return asset_id, clean_sound_name(filename)


def import_shortcut_icon(src):
    """Logo voor de snelkoppeling: wordt omgezet naar een .ico-bestand."""
    img = ImageOps.exif_transpose(Image.open(src)).convert("RGBA")
    side = max(img.width, img.height)
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.paste(img, ((side - img.width) // 2, (side - img.height) // 2), img)
    asset_id = f"logo_{config.new_id()}.ico"
    canvas.save(os.path.join(config.ASSET_DIR, asset_id),
                sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return asset_id


def data_url(asset_id):
    p = path(asset_id)
    if not p:
        return None
    mime = mimetypes.guess_type(p)[0] or "application/octet-stream"
    if p.endswith(".ico"):
        # Browsers tonen .ico niet altijd goed; geef een PNG-voorbeeld.
        from io import BytesIO
        buf = BytesIO()
        Image.open(p).save(buf, format="PNG")
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    with open(p, "rb") as f:
        return f"data:{mime};base64," + base64.b64encode(f.read()).decode()


def delete(asset_id):
    p = path(asset_id)
    if p:
        try:
            os.remove(p)
        except OSError:
            pass
