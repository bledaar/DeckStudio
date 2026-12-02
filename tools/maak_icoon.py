"""Maakt het standaard-icoon (icon.ico) voor de .exe: een paars raster met 6x4 knopjes."""
import os

from PIL import Image, ImageDraw

SIZE = 256
img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle((8, 8, SIZE - 8, SIZE - 8), radius=48, fill=(27, 31, 46, 255))
cols, rows, pad, gap = 4, 3, 40, 12
w = (SIZE - 2 * pad - (cols - 1) * gap) / cols
h = (SIZE - 2 * pad - (rows - 1) * gap) / rows
colors = [(124, 108, 255), (157, 145, 255), (88, 101, 242), (29, 185, 84)]
for r in range(rows):
    for c in range(cols):
        x, y = pad + c * (w + gap), pad + r * (h + gap)
        d.rounded_rectangle((x, y, x + w, y + h), radius=10, fill=colors[(r + c) % len(colors)] + (255,))

out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "icon.ico")
img.save(out, sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print(f"Icoon gemaakt: {out}")
