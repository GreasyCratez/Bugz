"""Packs the Blender frames (render3d.py --raw DIR) into the film strips and pictures make_skin.py lays on the page:
tools/chassis/knob_deck.png (127 frames, one under the other; the deck's knob) and stomp_l/r_off/on.png (the deck's footswitches).
Usage: python tools/pack_chassis.py <raw dir>"""
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
CH = os.path.join(HERE, "chassis")


def down(path, size):
    im = np.asarray(Image.open(path).convert("RGBA"), dtype=np.float32)
    a = im[..., 3:4] / 255.0
    pm = np.concatenate([im[..., :3] * a, im[..., 3:4]], axis=2)
    chans = [Image.fromarray(pm[..., i], "F").resize((size, size), Image.LANCZOS) for i in range(4)]
    out = np.stack([np.asarray(c) for c in chans], axis=2)
    al = np.clip(out[..., 3:4], 0, 255)
    rgb = np.where(al > 0.5, out[..., :3] / np.maximum(al / 255.0, 1e-4), 0)
    # the soft shadow must die before the frame's edge (no visible square): fade only the translucent, shadow-like alpha
    h = size
    yy, xx = np.mgrid[0:h, 0:h].astype(np.float32)
    ramp = lambda d, w: np.clip(d / w, 0.0, 1.0)
    win = ramp(xx, 3) * ramp(yy, 3) * ramp(h - 1 - xx, h * 0.22) * ramp(h - 1 - yy, h * 0.22)
    win = (win * win * (3 - 2 * win))[..., None]
    solid = np.clip((al - 150.0) / 80.0, 0.0, 1.0)
    al = np.maximum(al - 6.0, 0.0) * (1.0 - (1.0 - win) * (1.0 - solid))
    return Image.fromarray(np.clip(np.concatenate([rgb, al], axis=2), 0, 255).astype(np.uint8), "RGBA")


def main(raw):
    for tag, name, size in (("k96", "knob_deck.png", 68),):
        strip = Image.new("RGBA", (size, size * 127), (0, 0, 0, 0))
        for fi in range(127):
            strip.paste(down(os.path.join(raw, "%s_%03d.png" % (tag, fi)), size), (0, fi * size))
        strip.save(os.path.join(CH, name), optimize=True)
    for n in ("stomp_l_off", "stomp_l_on", "stomp_r_off", "stomp_r_on"):
        down(os.path.join(raw, n + ".png"), 92).save(os.path.join(CH, n + ".png"), optimize=True)
    print("packed")


if __name__ == "__main__":
    main(sys.argv[1])
