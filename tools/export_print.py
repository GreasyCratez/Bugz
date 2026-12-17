"""Writes the flat print the 3D bake (render_pedal.py) lays on the pedal's top: tools/chassis/print_<page>.png (RGB: the
flake with the ink on it, and the printed display window) and mask_<page>.png (L, painted coverage: ink is paint, the
rest is bare metal-flake).
Run: python tools/export_print.py   then blender -b -P tools/render_pedal.py, then python tools/make_pointers.py"""
import os

import numpy as np
from PIL import Image

import face_geom as G
import make_skin as M

OUT = os.path.join(M.HERE, "chassis")
os.makedirs(OUT, exist_ok=True)


def window():
    """The display as printed on the face: black glass with the name; the live display is on the deck."""
    w, h = G.OLED[2], G.OLED[3]

    def draw(d, k):
        M.px_text(d, w / 2, 36, "BUGZ", 5, M.rgba(M.OLED_INK), k, "m")

    return M.glass(w, h, draw)


fl = np.clip(M.flake(M.PED_W, M.PED_H, 7), 0, 255)
for page in ("PEDAL", "ALT", "SEQ"):
    rgb, mask = M.face_art(page)
    m = np.asarray(mask, dtype=np.float32)[..., None] / 255.0
    ink = np.asarray(rgb, dtype=np.float32) + np.random.default_rng(5).normal(0.0, 1.3, (M.PED_H, M.PED_W, 1))
    out = Image.fromarray(np.clip(fl * (1 - m) + ink * m, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    mk = Image.fromarray((m[..., 0] * 255).astype(np.uint8), "L")
    g = window()
    out.alpha_composite(g, (G.OLED[0], G.OLED[1]))
    mk.paste(255, (G.OLED[0], G.OLED[1]), g.getchannel("A"))
    out.convert("RGB").save(os.path.join(OUT, "print_%s.png" % page.lower()))
    mk.save(os.path.join(OUT, "mask_%s.png" % page.lower()))
print("ok")
