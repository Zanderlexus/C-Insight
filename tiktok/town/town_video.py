"""'In this town, everybody...' – blocky-town storytime video (1080x1920, 30 fps).

Original blocky characters and town, drawn with PIL; soundtrack synthesized with numpy;
narration from ElevenLabs (gen_voice.py -> voice.mp3 + words.json).
Run:  python3 town_video.py            -> town_video.mp4
      python3 town_video.py --still 3 13.5 24.6   (test frames)
"""
import json
import math
import os
import subprocess
import sys
import wave
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1080, 1920, 30
VO = 0.3                      # voice starts here
WORDS = json.load(open(os.path.join(HERE, "words.json")))
DUR = round(WORDS[-1][2] + VO + 2.2, 2)
N = int(DUR * FPS)
GY = 1390                     # ground line (feet)

FD = "/usr/share/fonts/truetype"
F_BLACK = f"{FD}/dejavu/DejaVuSans-Bold.ttf"
F_HAND = f"{FD}/liberation/LiberationSerif-Italic.ttf"
F_ROUND = os.path.join(HERE, "fonts", "Fredoka.ttf")  # SIL OFL 1.1

# Scenes in voice time (seconds)
SCENES = [(0.0, "hook"), (5.9, "famous"), (11.1, "alone"), (14.0, "ask"), (21.2, "morning"),
          (25.3, "ignored"), (31.5, "house"), (38.5, "photo"), (45.9, "memory"), (49.0, "funeral"),
          (55.9, "hug"), (59.6, "cta")]

_fc = {}


def font(path, size):
    k = (path, size)
    if k not in _fc:
        f = ImageFont.truetype(path, size)
        if path == F_ROUND:
            f.set_variation_by_axes([700, 100])
        _fc[k] = f
    return _fc[k]


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def back_out(x):
    x = clamp(x)
    c = 1.9
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def mix(c1, c2, k):
    return tuple(int(a + (b - a) * k) for a, b in zip(c1, c2))


def grey(c, k=0.75):
    g = int(0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2])
    return mix(c, (g, g, g), k)


# ---------------------------------------------------------------- characters
HERO = dict(skin=(241, 194, 150), shirt=(52, 120, 230), pants=(40, 50, 70), hair=(90, 60, 35))
MAX = dict(skin=(198, 140, 100), shirt=(225, 60, 55), pants=(35, 35, 45), hair=(30, 25, 20), cap=(240, 240, 240))
MAYOR = dict(skin=(250, 215, 180), shirt=(30, 30, 40), pants=(25, 25, 30), hair=(200, 200, 200), tophat=(20, 20, 25),
             tie=(200, 30, 40))
TEACHER = dict(skin=(160, 110, 80), shirt=(60, 160, 90), pants=(60, 55, 50), hair=(40, 30, 25), glasses=True)
NEIGHBOR = dict(skin=(245, 205, 170), shirt=(150, 80, 200), pants=(70, 70, 90), hair=(230, 180, 60))
GRANNY = dict(skin=(240, 205, 175), shirt=(180, 150, 210), pants=(120, 100, 140), hair=(225, 225, 230), bun=True)
BLACKS = [dict(skin=s, shirt=(28, 28, 34), pants=(20, 20, 24), hair=h) for s, h in
          [((241, 194, 150), (40, 30, 20)), ((160, 110, 80), (20, 20, 20)), ((250, 215, 180), (200, 160, 60)),
           ((198, 140, 100), (60, 40, 30)), ((120, 80, 55), (15, 15, 15)), ((245, 205, 170), (120, 70, 40))]]
rng0 = np.random.default_rng(3)
NPCS = []
for i in range(14):
    NPCS.append(dict(skin=[(241, 194, 150), (160, 110, 80), (250, 215, 180), (198, 140, 100), (120, 80, 55)][i % 5],
                     shirt=tuple(int(v) for v in rng0.integers(60, 240, 3)),
                     pants=tuple(int(v) for v in rng0.integers(30, 110, 3)),
                     hair=[(40, 30, 20), (20, 20, 20), (200, 160, 60), (120, 70, 40), (230, 230, 230)][i % 5]))
NPC_NUMS = [37, 128, 9, 204, 56, 811, 73, 15, 342, 61, 1200, 88, 23, 490]


def part(img, x0, y0, x1, y1, col, s, alpha=255, r=8, depth=True):
    """Shaded 3D box: lit front face (gradient), lighter top face, darker side face."""
    x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
    w, h = x1 - x0, y1 - y0
    if w < 2 or h < 2:
        return
    d = ImageDraw.Draw(img)
    c = np.array(col, np.float32)
    if depth:
        dx, dy = 9 * s, -7 * s
        side = tuple(int(v) for v in np.clip(c * 0.55, 0, 255)) + (alpha,)
        top = tuple(int(v) for v in np.clip(c * 1.18 + 12, 0, 255)) + (alpha,)
        d.polygon([(x1 - r * 0.5, y0 + r * 0.3), (x1 + dx, y0 + dy + r * 0.3), (x1 + dx, y1 + dy - r * 0.5),
                   (x1 - r * 0.5, y1 - r * 0.3)], fill=side)
        d.polygon([(x0 + r * 0.6, y0 + 1), (x0 + r * 0.6 + dx, y0 + dy), (x1 + dx, y0 + dy), (x1 - r * 0.5, y0 + 1)],
                  fill=top)
    u = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    vv = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    k = (1.14 - 0.32 * u) * (1.06 - 0.16 * vv)
    rgb = np.clip(c[None, None, :] * k[..., None], 0, 255).astype(np.uint8)
    face = Image.fromarray(rgb, "RGB").convert("RGBA")
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), max(1, int(r)), fill=alpha)
    face.putalpha(m)
    img.alpha_composite(face, dest=(x0, y0))
    # rim light on the top edge
    d.line([(x0 + r, y0 + 1), (x1 - r, y0 + 1)], fill=(255, 255, 255, int(alpha * 0.35)), width=max(1, int(2 * s)))


_shadow = {}


def contact_shadow(img, x, gy, s, alpha=1.0):
    if "base" not in _shadow:
        sh = Image.new("RGBA", (320, 110), (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse((40, 30, 280, 80), fill=(0, 0, 0, 150))
        _shadow["base"] = sh.filter(ImageFilter.GaussianBlur(14))
    w, h = max(2, int(320 * s * 0.8)), max(2, int(110 * s * 0.8))
    sh = _shadow["base"].resize((w, h))
    if alpha < 1:
        sh.putalpha(sh.getchannel("A").point(lambda a: int(a * alpha)))
    img.alpha_composite(sh, dest=(int(x - w / 2), int(gy - h / 2)))


def draw_char(img, x, gy, s, L, phase=None, face=0.0, mood="n", alpha=255, desat=0.0, arms_up=0.0, hug=0.0):
    """Original blocky character with shaded 3D parts. Returns y of the top of the head."""
    d = ImageDraw.Draw(img)
    col = {k: (grey(v, desat) if isinstance(v, tuple) else v) for k, v in L.items()}
    contact_shadow(img, x + 6 * s, gy - 2 * s, s, alpha / 255)
    sw = math.sin(phase) if phase is not None else 0.0
    bob = abs(math.sin(phase)) * 6 * s if phase is not None else 0.0
    leg_h, leg_w = 96 * s, 40 * s
    tw, th = 96 * s, 104 * s
    top = gy - leg_h - th - bob
    for side, k in ((-1, sw), (1, -sw)):
        lx = x + side * 23 * s + k * 16 * s
        part(img, lx - leg_w / 2, gy - leg_h - bob, lx + leg_w / 2, gy - bob * 0.3, col["pants"], s, alpha, 7 * s)
        part(img, lx - leg_w / 2 - 2 * s, gy - 16 * s - bob * 0.3, lx + leg_w / 2 + 3 * s, gy - bob * 0.3 + 2 * s,
             (45, 40, 40), s, alpha, 6 * s, depth=False)
    aw, ah = 34 * s, 100 * s
    for side, k in ((-1, -sw), (1, sw)):
        ax = x + side * (tw / 2 + aw / 2 + 1 * s)
        if arms_up > 0 or hug > 0:
            lift = max(arms_up, hug)
            ax2 = ax - side * hug * 42 * s
            y_a = top - ah * 0.55 * arms_up + 4 * s + hug * 22 * s
            y_b = top + ah * (1 - 0.6 * lift)
            part(img, ax2 - aw / 2, y_a, ax2 + aw / 2, y_b, col["shirt"], s, alpha, 9 * s)
            part(img, ax2 - aw / 2, y_a, ax2 + aw / 2, y_a + 26 * s, col["skin"], s, alpha, 9 * s, depth=False)
        else:
            ay = top + 4 * s
            part(img, ax - aw / 2 + k * 10 * s, ay, ax + aw / 2 + k * 10 * s, ay + ah, col["shirt"], s, alpha, 9 * s)
            part(img, ax - aw / 2 + k * 10 * s, ay + ah - 26 * s, ax + aw / 2 + k * 10 * s, ay + ah, col["skin"], s,
                 alpha, 9 * s, depth=False)
    part(img, x - tw / 2, top, x + tw / 2, top + th, col["shirt"], s, alpha, 12 * s)
    # collar
    d.polygon([(x - 18 * s, top + 1), (x, top + 16 * s), (x + 18 * s, top + 1)],
              fill=tuple(int(v * 0.75) for v in col["shirt"]) + (alpha,))
    if "tie" in col:
        d.polygon([(x - 8 * s, top + 8 * s), (x + 8 * s, top + 8 * s), (x + 11 * s, top + 70 * s), (x, top + 84 * s),
                   (x - 11 * s, top + 70 * s)], fill=col["tie"] + (alpha,))
    # head: big rounded cube
    hs = 104 * s
    hx0, hy0 = x - hs / 2, top - hs - 2 * s
    part(img, x - 16 * s, top - 8 * s, x + 16 * s, top + 4 * s, col["skin"], s, alpha, 4 * s, depth=False)
    part(img, hx0, hy0, hx0 + hs, hy0 + hs, col["skin"], s, alpha, 28 * s)
    # hair: sculpted cap with bumps
    hc = col["hair"]
    if not col.get("bun") or True:
        part(img, hx0 - 4 * s, hy0 - 10 * s, hx0 + hs + 4 * s, hy0 + 26 * s, hc, s, alpha, 18 * s)
        for k in range(5):
            bx = hx0 + 8 * s + k * (hs - 16 * s) / 4
            d.ellipse((bx - 15 * s, hy0 - 20 * s, bx + 15 * s, hy0 + 8 * s),
                      fill=tuple(int(v * (1.1 - 0.05 * k)) for v in hc) + (alpha,))
        part(img, hx0 - 6 * s, hy0 + 4 * s, hx0 + 12 * s, hy0 + 48 * s, hc, s, alpha, 8 * s, depth=False)
    if col.get("bun"):
        d.ellipse((x - 24 * s, hy0 - 46 * s, x + 24 * s, hy0 + 2 * s), fill=hc + (alpha,))
        d.ellipse((x - 14 * s, hy0 - 40 * s, x + 2 * s, hy0 - 26 * s), fill=mix(hc, (255, 255, 255), 0.5) + (alpha,))
    if "cap" in col:
        part(img, hx0 - 6 * s, hy0 - 22 * s, hx0 + hs + 6 * s, hy0 + 18 * s, col["cap"], s, alpha, 16 * s)
        bx = x + (face if face else 1) * hs * 0.42
        part(img, bx - 36 * s, hy0 + 6 * s, bx + 36 * s, hy0 + 20 * s, tuple(int(v * 0.85) for v in col["cap"]), s,
             alpha, 6 * s)
    if "tophat" in col:
        part(img, hx0 - 14 * s, hy0 - 8 * s, hx0 + hs + 14 * s, hy0 + 8 * s, col["tophat"], s, alpha, 4 * s)
        part(img, hx0 + 12 * s, hy0 - 84 * s, hx0 + hs - 12 * s, hy0 - 4 * s, col["tophat"], s, alpha, 6 * s)
        d.rectangle((hx0 + 12 * s, hy0 - 22 * s, hx0 + hs - 12 * s, hy0 - 12 * s), fill=(160, 30, 40, alpha))
    # face
    ex = face * 10 * s
    cy = hy0 + hs * 0.56
    dark = (30, 26, 34, alpha)
    for side in (-1, 1):
        cx = x + side * 21 * s + ex
        if mood == "happy":
            d.arc((cx - 11 * s, cy - 10 * s, cx + 11 * s, cy + 10 * s), 200, 340, fill=dark, width=max(2, int(5 * s)))
        else:
            d.ellipse((cx - 11 * s, cy - 14 * s, cx + 11 * s, cy + 12 * s), fill=(255, 255, 255, alpha))
            px = cx + face * 3 * s
            d.ellipse((px - 7 * s, cy - 8 * s, px + 7 * s, cy + 9 * s), fill=dark)
            d.ellipse((px - 4 * s, cy - 6 * s, px + 0 * s, cy - 2 * s), fill=(255, 255, 255, alpha))
        # brows
        tilt = {"sad": 5, "o": 3}.get(mood, 0) * s * side
        d.line([(cx - 10 * s, cy - 24 * s - tilt), (cx + 10 * s, cy - 24 * s + tilt)], fill=dark,
               width=max(2, int(4 * s)))
        d.ellipse((cx - 10 * s + side * 6 * s, cy + 14 * s, cx + 10 * s + side * 6 * s, cy + 24 * s),
                  fill=(255, 120, 120, int(alpha * 0.35)))
    if col.get("glasses"):
        for side in (-1, 1):
            gx = x + side * 21 * s + ex
            d.ellipse((gx - 16 * s, cy - 17 * s, gx + 16 * s, cy + 15 * s), outline=(25, 25, 25, alpha),
                      width=max(2, int(4 * s)))
        d.line([(x - 5 * s + ex, cy - 2 * s), (x + 5 * s + ex, cy - 2 * s)], fill=(25, 25, 25, alpha), width=3)
    my = cy + 26 * s
    if mood == "happy":
        d.chord((x - 16 * s + ex, my - 12 * s, x + 16 * s + ex, my + 12 * s), 0, 180, fill=(120, 30, 40, alpha))
    elif mood == "sad":
        d.arc((x - 12 * s + ex, my, x + 12 * s + ex, my + 16 * s), 200, 340, fill=dark, width=max(2, int(4 * s)))
    elif mood == "o":
        d.ellipse((x - 7 * s + ex, my - 5 * s, x + 7 * s + ex, my + 10 * s), fill=(120, 30, 40, alpha))
    else:
        d.arc((x - 10 * s + ex, my - 8 * s, x + 10 * s + ex, my + 4 * s), 30, 150, fill=dark, width=max(2, int(4 * s)))
    return hy0 - (80 * s if "tophat" in col else 14 * s)


_glow = {}


def number_tag(img, text, x, y, size, color=(255, 255, 255), glow=(90, 200, 255), alpha=1.0, scale=1.0):
    """Glowing number centred at (x, y)."""
    if alpha <= 0.02 or scale <= 0.02:
        return
    size = max(8, int(size * scale))
    key = (text, size, color, glow)
    if key not in _glow:
        f = font(F_ROUND if text.isascii() else F_BLACK, size)
        tw = int(f.getlength(text)) + 2 * size
        lay = Image.new("RGBA", (tw, int(size * 2.6)), (0, 0, 0, 0))
        dd = ImageDraw.Draw(lay)
        dd.text((size, size * 0.6), text, font=f, fill=glow + (255,), stroke_width=int(size * 0.12),
                stroke_fill=glow + (255,))
        g = lay.filter(ImageFilter.GaussianBlur(size * 0.28))
        out = Image.new("RGBA", lay.size, (0, 0, 0, 0))
        out.alpha_composite(g)
        out.alpha_composite(g)
        dd = ImageDraw.Draw(out)
        dd.text((size, size * 0.6), text, font=f, fill=color + (255,), stroke_width=int(size * 0.06),
                stroke_fill=(20, 30, 50, 255))
        _glow[key] = out
    lay = _glow[key]
    if alpha < 0.99:
        lay = lay.copy()
        a = lay.getchannel("A").point(lambda v: int(v * alpha))
        lay.putalpha(a)
    img.alpha_composite(lay, dest=(int(x - lay.width / 2), int(y - lay.height / 2)))


# ---------------------------------------------------------------- backgrounds
_pre = {}


def town_strip():
    if "town" in _pre:
        return _pre["town"]
    TWW = 4200
    img = Image.new("RGBA", (TWW, H))
    arr = np.zeros((H, TWW, 3), np.float32)
    ys = np.linspace(0, 1, GY)[:, None]
    top, bot = np.array([70, 150, 235], np.float32), np.array([175, 220, 250], np.float32)
    arr[:GY] = (top + (bot - top) * ys)[:, None, :]
    img = Image.fromarray(arr.astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(8)
    # clouds (blocky)
    for i in range(12):
        cx, cy = int(rng.integers(0, TWW)), int(rng.integers(180, 650))
        for j in range(4):
            w = int(rng.integers(90, 170))
            d.rounded_rectangle((cx + j * 70 - w / 2, cy - w / 3 - (j % 2) * 25, cx + j * 70 + w / 2, cy + w / 3), 22,
                                fill=(250, 252, 255, 235))
    # far hills
    pts = [(x, 1040 + 50 * math.sin(x * 0.003) + 30 * math.sin(x * 0.011)) for x in range(0, TWW + 40, 40)]
    d.polygon(pts + [(TWW, GY), (0, GY)], fill=(120, 185, 120, 255))
    # houses
    x = 40
    pal = [(235, 120, 90), (240, 200, 110), (120, 170, 220), (160, 210, 150), (230, 160, 200), (210, 210, 220)]
    while x < TWW - 200:
        w = int(rng.integers(230, 300))
        h = int(rng.integers(260, 360))
        c = pal[int(rng.integers(0, len(pal)))]
        base = GY - 30
        d.rectangle((x, base - h, x + w, base), fill=c + (255,))
        d.rectangle((x, base - h, x + 12, base), fill=tuple(int(v * 0.8) for v in c) + (255,))
        rc = tuple(int(v * 0.55) for v in c) + (255,)
        d.polygon([(x - 24, base - h), (x + w / 2, base - h - 110), (x + w + 24, base - h)], fill=rc)
        for wx in (x + 40, x + w - 100):
            for wy in (base - h + 50, base - h + 150):
                if wy + 70 < base - 90:
                    d.rectangle((wx, wy, wx + 60, wy + 70), fill=(255, 240, 170, 255), outline=(90, 70, 50, 255),
                                width=6)
                    d.line([(wx + 30, wy), (wx + 30, wy + 70)], fill=(90, 70, 50, 255), width=4)
        d.rectangle((x + w / 2 - 36, base - 120, x + w / 2 + 36, base), fill=(110, 70, 45, 255))
        d.ellipse((x + w / 2 + 18, base - 66, x + w / 2 + 28, base - 56), fill=(240, 210, 90, 255))
        x += w + int(rng.integers(60, 120))
        # tree
        if rng.random() < 0.7:
            tx = x - int(rng.integers(30, 50))
            d.rectangle((tx - 14, base - 170, tx + 14, base), fill=(110, 75, 45, 255))
            for k, (ox, oy, sz) in enumerate([(0, -230, 120), (-50, -190, 90), (50, -190, 90)]):
                d.rounded_rectangle((tx + ox - sz / 2, base + oy - sz / 2, tx + ox + sz / 2, base + oy + sz / 2), 14,
                                    fill=(70 + k * 12, 160 + k * 10, 80, 255))
    # sidewalk + road
    d.rectangle((0, GY - 30, TWW, GY + 40), fill=(205, 205, 210, 255))
    for xx in range(0, TWW, 120):
        d.line([(xx, GY - 30), (xx, GY + 40)], fill=(175, 175, 182, 255), width=4)
    d.rectangle((0, GY + 40, TWW, H), fill=(70, 72, 80, 255))
    for xx in range(0, TWW, 220):
        d.rectangle((xx, GY + 200, xx + 120, GY + 216), fill=(240, 220, 120, 255))
    # lamps
    for xx in range(300, TWW, 900):
        d.rectangle((xx - 8, GY - 330, xx + 8, GY - 30), fill=(60, 60, 70, 255))
        d.rounded_rectangle((xx - 30, GY - 360, xx + 30, GY - 320), 8, fill=(255, 235, 160, 255))
    _pre["town"] = img.filter(ImageFilter.GaussianBlur(7))  # depth of field
    return _pre["town"]


def town_view(cam_x, tint=None, desat=0.0, zoom=1.0, focus=(540, 1100)):
    strip = town_strip()
    cw, ch = int(W / zoom), int(H / zoom)
    fx, fy = focus
    x0 = int(cam_x + fx - fx / zoom)
    y0 = int(fy - fy / zoom)
    x0 = max(0, min(strip.width - cw, x0))
    y0 = max(0, min(H - ch, y0))
    img = strip.crop((x0, y0, x0 + cw, y0 + ch))
    if zoom != 1.0:
        img = img.resize((W, H), Image.BILINEAR)
    if tint is not None or desat > 0:
        arr = np.asarray(img).astype(np.float32)
        if desat > 0:
            g = arr[..., :3] @ np.array([0.3, 0.59, 0.11], np.float32)
            arr[..., :3] = arr[..., :3] * (1 - desat) + g[..., None] * desat
        if tint is not None:
            arr[..., :3] *= np.array(tint, np.float32)
        img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    return img, x0, y0


def world_to_screen(wx, wy, x0, y0, zoom):
    return (wx - x0) * zoom, (wy - y0) * zoom


def gradient(top, bot, h=H):
    ys = np.linspace(0, 1, h)[:, None]
    a = (np.array(top, np.float32) + (np.array(bot, np.float32) - np.array(top, np.float32)) * ys)
    arr = np.repeat(a[:, None, :], W, 1)
    return Image.fromarray(arr.astype(np.uint8)).convert("RGBA")


# ---------------------------------------------------------------- scenes
def sc_hook(lt, v):
    zoom = 1.0 + 0.35 * smooth((lt - 3.2) / 2.4)
    cam = 300 + lt * 70
    img, x0, y0 = town_view(cam, zoom=zoom, focus=(540, 1150))
    # NPCs walking both ways
    for i, L in enumerate(NPCS[:8]):
        dirn = 1 if i % 2 == 0 else -1
        wx = 200 + i * 260 + dirn * lt * 110 + cam * 0.0
        sx, sy = world_to_screen(wx, GY, x0, y0, zoom)
        if -200 < sx < W + 200:
            top = draw_char(img, sx, sy, 1.05 * zoom, L, phase=lt * 7 + i, face=dirn)
            number_tag(img, str(NPC_NUMS[i]), sx, top - 50 * zoom, 46 * zoom,
                       alpha=smooth((v - 1.73 - i * 0.12) / 0.3), scale=back_out((v - 1.73 - i * 0.12) / 0.35))
    # hero standing still in the middle of the crowd
    hx = cam + 540
    sx, sy = world_to_screen(hx, GY, x0, y0, zoom)
    top = draw_char(img, sx, sy, 1.15 * zoom, HERO, face=0)
    return img


def sc_famous(lt, v):
    img, x0, y0 = town_view(1500 + lt * 25)
    k1 = back_out((v - 6.8) / 0.4)
    k2 = back_out((v - 9.17) / 0.4)
    # Max on the left, mayor on the right, each with a crowd of fans
    for i in range(3):
        draw_char(img, 120 + i * 70, GY + 40, 0.8, NPCS[i + 3], face=1, mood="happy", arms_up=0.6 * smooth(v - 7.4))
    top = draw_char(img, 330, GY, 1.25, MAX, mood="happy", face=0.5)
    number_tag(img, "412", 330, top - 70, 92, glow=(255, 120, 90), alpha=smooth((v - 7.38) / 0.2),
               scale=k1 if v > 6.8 else 0)
    for i in range(3):
        draw_char(img, 960 - i * 70, GY + 40, 0.8, NPCS[i + 7], face=-1, mood="happy", arms_up=0.6 * smooth(v - 10.1))
    top = draw_char(img, 760, GY, 1.4, MAYOR, mood="happy", face=-0.5)
    number_tag(img, "9,000+", 760, top - 140, 96, color=(255, 240, 180), glow=(255, 190, 40),
               alpha=smooth((v - 9.85) / 0.2), scale=k2 if v > 9.17 else 0)
    return img


def sc_alone(lt, v):
    img, x0, y0 = town_view(2600, tint=(0.75, 0.78, 0.9), desat=0.35, zoom=1.0 + 0.25 * smooth(lt / 3))
    arr = np.asarray(img).astype(np.float32)
    yy, xx = np.ogrid[0:H, 0:W]
    spot = np.exp(-(((xx - 540) / 380.0) ** 2 + ((yy - 1180) / 700.0) ** 2))[..., None]
    arr[..., :3] *= 0.35 + 0.75 * spot
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    zoom = 1.0 + 0.25 * smooth(lt / 3)
    top = draw_char(img, 540, GY + 60 * zoom, 1.5 * zoom, HERO, mood="sad")
    k = back_out((v - 13.11) / 0.45)
    number_tag(img, "1", 540, top - 90, 150, alpha=smooth((v - 13.05) / 0.15), scale=k if v > 13.05 else 0)
    return img


def sc_ask(lt, v):
    img, x0, y0 = town_view(800 + lt * 160)
    people = [(15.27, TEACHER, "?"), (16.14, NEIGHBOR, "?"), (17.41, MAX, "?")]
    draw_char(img, 260, GY, 1.2, HERO, face=1, mood="o", phase=lt * 3 if v < 15.0 else None)
    tag_top = GY - 100 * 1.2 - 110 * 1.2 - 78 * 1.2
    number_tag(img, "1", 260, tag_top - 60, 80)
    for i, (t0, L, _) in enumerate(people):
        if v < t0 - 0.3:
            continue
        nxt = people[i + 1][0] if i + 1 < len(people) else 99
        if v > nxt - 0.1 and v < 18.6:
            continue
        slide = smooth((v - t0 + 0.3) / 0.45)
        x = 1250 - 480 * slide
        if v >= 18.6:  # all three line up and shake their heads
            x = 560 + i * 190
        shake = math.sin(v * 18) * 8 if v > 18.74 else 0
        top = draw_char(img, x, GY, 1.05 if v >= 18.6 else 1.2, L, face=-1 + shake / 40, mood="n")
        number_tag(img, "?", x, top - 60, 90, color=(255, 255, 255), glow=(160, 160, 170),
                   scale=back_out((v - t0) / 0.4))
    return img


def sc_morning(lt, v):
    img = gradient((250, 225, 190), (220, 180, 140))
    d = ImageDraw.Draw(img)
    # window + sunbeam
    d.rectangle((640, 300, 960, 700), fill=(255, 245, 200, 255), outline=(150, 110, 70, 255), width=18)
    d.line([(800, 300), (800, 700)], fill=(150, 110, 70, 255), width=12)
    d.line([(640, 500), (960, 500)], fill=(150, 110, 70, 255), width=12)
    beam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(beam).polygon([(640, 700), (960, 700), (700, 1500), (180, 1500)], fill=(255, 240, 180, 70))
    img.alpha_composite(beam.filter(ImageFilter.GaussianBlur(30)))
    # floor and bed
    d.rectangle((0, 1450, W, H), fill=(150, 105, 70, 255))
    d.rectangle((120, 1180, 900, 1330), fill=(110, 70, 45, 255))
    d.rectangle((120, 1100, 200, 1330), fill=(90, 55, 35, 255))
    d.rectangle((200, 1120, 880, 1200), fill=(240, 240, 245, 255))
    d.rectangle((420, 1150, 880, 1230), fill=(90, 140, 220, 255))
    sit = smooth((v - 22.42) / 0.6)
    top = draw_char(img, 330 + 60 * sit, 1200 + 40 * (1 - sit), 1.05, HERO, mood="o" if v > 24.0 else "n")
    if v < 24.2:
        flick = 1.0 if v < 23.6 else (1.0 if math.sin(v * 60) > 0 else 0.3)
        number_tag(img, "1", 330 + 60 * sit, top - 60, 100, alpha=flick)
    else:
        k = back_out((v - 24.34) / 0.35)
        jitter = (math.sin(v * 90) * 10 if v < 24.9 else 0)
        number_tag(img, "0", 330 + 60 * sit + jitter, top - 60, 130, color=(255, 230, 230), glow=(255, 40, 40),
                   scale=k)
    # glitch overlay
    if 24.2 < v < 24.9:
        arr = np.asarray(img).copy()
        rng = np.random.default_rng(int(v * 100))
        for _ in range(8):
            y = int(rng.integers(0, H - 60))
            hgt = int(rng.integers(10, 60))
            arr[y:y + hgt] = np.roll(arr[y:y + hgt], int(rng.integers(-80, 80)), axis=1)
        arr[..., 0] = np.roll(arr[..., 0], 8, axis=1)
        img = Image.fromarray(arr, "RGBA")
    return img


def sc_ignored(lt, v):
    img, x0, y0 = town_view(1900 + lt * 30, tint=(0.85, 0.88, 1.0), desat=0.7)
    hero_x = 540
    walkers = [(25.4, NPCS[1], 1), (25.9, NPCS[6], -1), (27.24, TEACHER, 1), (26.4, NPCS[9], -1)]
    for t0, L, dirn in walkers:
        x = (540 - dirn * 700) + dirn * (v - t0) * 360
        if -200 < x < W + 200:
            top = draw_char(img, x, GY + (30 if dirn < 0 else 0), 1.1, L, phase=v * 7, face=dirn, desat=0.5)
    top = draw_char(img, hero_x, GY, 1.25, HERO, mood="sad", face=0)
    number_tag(img, "0", hero_x, top - 70, 100, color=(255, 230, 230), glow=(255, 40, 40))
    if v > 29.3:
        mt = v - 29.42
        x = 860 - 40 * smooth(mt / 0.5)
        top = draw_char(img, x, GY, 1.2, MAX, face=-1 if mt < 1.0 else 1, mood="o")
        number_tag(img, "?", x, top - 70, 80, glow=(160, 160, 170), scale=back_out((mt - 0.6) / 0.4))
    return img


def sc_house(lt, v):
    img = gradient((70, 40, 90), (240, 140, 80), h=H)
    d = ImageDraw.Draw(img)
    d.ellipse((620, 820, 860, 1060), fill=(255, 190, 110, 255))
    pts = [(x, 1250 + 30 * math.sin(x * 0.004)) for x in range(0, W + 40, 40)]
    d.polygon(pts + [(W, H), (0, H)], fill=(45, 35, 50, 255))
    # lone house
    z = 1.0 + 0.18 * smooth(lt / 7)
    hx, hy = 540, 1270
    w, h = 360 * z, 300 * z
    d.rectangle((hx - w / 2, hy - h, hx + w / 2, hy), fill=(70, 55, 70, 255))
    d.polygon([(hx - w / 2 - 30, hy - h), (hx, hy - h - 150 * z), (hx + w / 2 + 30, hy - h)], fill=(45, 30, 45, 255))
    lit = 1.0 if v < 35.8 else max(0.0, 1 - (v - 35.8) / 1.2)
    wc = mix((40, 35, 50), (255, 210, 120), lit)
    d.rectangle((hx - 110 * z, hy - 210 * z, hx - 30 * z, hy - 130 * z), fill=wc + (255,))
    d.rectangle((hx + 30 * z, hy - 210 * z, hx + 110 * z, hy - 130 * z), fill=wc + (255,))
    d.rectangle((hx - 40 * z, hy - 120 * z, hx + 40 * z, hy), fill=(35, 25, 35, 255))
    # fence + dead tree
    for fx in range(40, W, 70):
        d.rectangle((fx, 1300, fx + 18, 1400), fill=(35, 28, 40, 255))
    d.rectangle((0, 1330, W, 1342), fill=(35, 28, 40, 255))
    d.line([(900, 1300), (900, 980), (840, 900)], fill=(30, 22, 35, 255), width=22)
    d.line([(900, 1060), (980, 980)], fill=(30, 22, 35, 255), width=14)
    # birds
    for i in range(4):
        bx = (lt * 60 + i * 160) % (W + 200) - 100
        by = 500 + i * 50 + 10 * math.sin(lt * 3 + i)
        d.line([(bx - 18, by), (bx, by + 10), (bx + 18, by)], fill=(30, 20, 35, 255), width=5)
    # glint of the photo
    if v > 37.6:
        k = smooth((v - 37.6) / 0.4) * (1 - smooth((v - 38.3) / 0.3))
        number_tag(img, "✦", hx + 75 * z, hy - 170 * z, 70, color=(255, 255, 255), glow=(255, 230, 150), alpha=k)
    return img


def polaroid(side, scale_x, t):
    pw, ph = 620, 740
    lay = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle((0, 0, pw, ph), 10, fill=(245, 240, 228, 255))
    if side == "front":
        d.rectangle((40, 40, pw - 40, ph - 160), fill=(250, 220, 190, 255))
        d.rectangle((40, 380, pw - 40, ph - 160), fill=(230, 190, 160, 255))
        # baby in blanket
        d.rounded_rectangle((160, 300, 460, 520), 60, fill=(140, 190, 240, 255))
        d.rounded_rectangle((250, 210, 370, 330), 26, fill=(241, 194, 150, 255))
        d.rounded_rectangle((248, 204, 372, 236), 12, fill=(90, 60, 35, 255))
        for sx in (285, 335):
            d.rounded_rectangle((sx - 6, 262, sx + 6, 278), 3, fill=(25, 25, 30, 255))
        d.arc((288, 280, 332, 304), 20, 160, fill=(25, 25, 30, 255), width=4)
        # granny's hand
        d.rounded_rectangle((420, 330, 560, 380), 18, fill=(240, 205, 175, 255))
        d.text((60, ph - 130), "1 day old", font=font(F_HAND, 50), fill=(60, 50, 70, 255))
    else:
        txt1, txt2, txt3 = "My grandson.", "I'll never", "forget you."
        f = font(F_HAND, 62)
        d.text((60, 120), txt1, font=f, fill=(40, 40, 90, 255))
        d.text((60, 220), txt2, font=f, fill=(40, 40, 90, 255))
        d.text((60, 320), txt3, font=f, fill=(40, 40, 90, 255))
        d.text((60, 480), "— Grandma ♥", font=font(F_HAND, 52), fill=(40, 40, 90, 255))
        if t is not None:
            # hide what has not been written yet
            chars = int(clamp((t - 41.9) / 1.9) * 36)
            covered = 36 - chars
            if covered > 0:
                lines = [(120, len(txt1)), (220, len(txt2)), (320, len(txt3))]
                rem = chars
                for y, ln in lines:
                    show = min(ln, max(0, rem))
                    rem -= ln
                    x_start = 60 + f.getlength([txt1, txt2, txt3][[120, 220, 320].index(y)][:show])
                    d.rectangle((x_start, y - 5, pw, y + 90), fill=(245, 240, 228, 255))
                d.rectangle((40, 470, pw, 560), fill=(245, 240, 228, 255))
    w = max(2, int(pw * abs(scale_x)))
    return lay.resize((w, ph), Image.BICUBIC)


def sc_photo(lt, v):
    img = gradient((60, 40, 30), (30, 20, 15))
    d = ImageDraw.Draw(img)
    for y in range(0, H, 140):
        d.line([(0, y), (W, y + 30)], fill=(45, 30, 22, 255), width=6)
    # flip at 40.8
    if v < 40.8:
        side, sx = "front", 1.0
    else:
        p = clamp((v - 40.8) / 0.5)
        sx = math.cos(p * math.pi)
        side = "front" if sx > 0 else "back"
    z = 0.8 + 0.25 * back_out((v - 38.5) / 0.6) + 0.04 * lt / 7
    lay = polaroid(side, sx, v)
    lay = lay.resize((max(2, int(lay.width * z)), int(lay.height * z)), Image.BICUBIC)
    lay = lay.rotate(-4 + 2 * math.sin(lt * 0.6), resample=Image.BICUBIC, expand=True)
    sh = Image.new("RGBA", lay.size, (0, 0, 0, 0))
    sh.putalpha(lay.getchannel("A").point(lambda a: int(a * 0.5)))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(20)), dest=(int(540 - lay.width / 2 + 20), int(900 - lay.height / 2 + 30)))
    img.alpha_composite(lay, dest=(int(540 - lay.width / 2), int(880 - lay.height / 2)))
    if v > 44.6:  # "She was the one."
        number_tag(img, "1", 540, 300, 120, color=(255, 240, 200), glow=(255, 170, 90),
                   scale=back_out((v - 44.66) / 0.4))
    return img


def sc_memory(lt, v):
    img = gradient((250, 170, 110), (120, 70, 110))
    d = ImageDraw.Draw(img)
    pts = [(x, 1330 + 25 * math.sin(x * 0.005 + 1)) for x in range(0, W + 40, 40)]
    d.polygon(pts + [(W, H), (0, H)], fill=(70, 50, 70, 255))
    # ghostly grandma behind the hero
    ghost = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    top_g = draw_char(ghost, 640, 1330, 1.55, GRANNY, mood="happy")
    a = smooth(lt / 1.2) * 0.45
    ghost.putalpha(ghost.getchannel("A").point(lambda x: int(x * a)))
    img.alpha_composite(ghost.filter(ImageFilter.GaussianBlur(3)))
    number_tag(img, "♥", 640, top_g - 70, 90, color=(255, 230, 235), glow=(255, 120, 160), alpha=a * 2)
    top = draw_char(img, 420, 1380, 1.2, HERO, mood="sad", face=0.6)
    number_tag(img, "0", 420, top - 60, 80, color=(255, 230, 230), glow=(255, 40, 40), alpha=0.8)
    return img


def sc_funeral(lt, v):
    warm = smooth((v - 52.2) / 3.0)
    top_c = mix((90, 95, 110), (250, 190, 120), warm)
    bot_c = mix((150, 155, 165), (255, 230, 170), warm)
    img = gradient(top_c, bot_c)
    d = ImageDraw.Draw(img)
    d.rectangle((0, 1300, W, H), fill=mix((60, 75, 60), (90, 120, 70), warm) + (255,))
    # rain until it warms up
    if warm < 0.95:
        rng = np.random.default_rng(int(v * 30))
        for _ in range(110):
            x = int(rng.integers(0, W))
            y = int(rng.integers(0, H))
            d.line([(x, y), (x - 8, y + 40)], fill=(200, 210, 230, int(120 * (1 - warm))), width=3)
    # photo on stand
    d.rectangle((520, 760, 560, 1300), fill=(60, 40, 30, 255))
    pl = polaroid("front", 1.0, None).resize((210, 250))
    img.alpha_composite(pl, dest=(435, 540))
    for fx in (380, 700):  # flowers
        for k in range(5):
            d.ellipse((fx + k * 22 - 14, 1240 - (k % 2) * 20, fx + k * 22 + 14, 1268 - (k % 2) * 20),
                      fill=(255, 240, 245, 255) if k % 2 else (240, 200, 90, 255))
    # crowd (back rows)
    for i, L in enumerate(BLACKS * 2):
        x = 90 + (i % 6) * 180 + (40 if i >= 6 else 0)
        y = 1290 + (0 if i < 6 else 90)
        if 380 < x < 700:
            continue
        look = mix((0, 0, 0), (0, 0, 0), 0)
        draw_char(img, x, y, 0.8 if i < 6 else 0.92, L, face=0, mood="sad" if v < 53.0 else "n")
    # hero front centre, number counts up
    top = draw_char(img, 540, 1450, 1.25, HERO, mood="sad" if v < 53.6 else "happy")
    seq = [(0, "0"), (53.8, "2"), (54.37, "10"), (54.97, "50")]
    cur = "0"
    t_last = 0
    for t0, s in seq:
        if v >= t0:
            cur, t_last = s, t0
    if cur == "0":
        number_tag(img, "0", 540, top - 80, 110, color=(255, 230, 230), glow=(255, 40, 40))
    else:
        number_tag(img, cur, 540, top - 80, 130, color=(255, 250, 220), glow=(255, 200, 60),
                   scale=back_out((v - t_last) / 0.3))
        rng = np.random.default_rng(1)
        for k in range(40):
            ang = rng.uniform(0, 2 * math.pi)
            sp = rng.uniform(150, 450)
            age = (v - 53.8 - rng.uniform(0, 1.5)) % 1.6
            px = 540 + math.cos(ang) * sp * age
            py = top - 80 + math.sin(ang) * sp * age - 120 * age
            r = 9 * (1 - age / 1.6)
            if r > 0:
                d.rectangle((px - r, py - r, px + r, py + r), fill=(255, 215, 80, int(255 * (1 - age / 1.6))))
    return img


def sc_hug(lt, v):
    img, x0, y0 = town_view(2200, tint=(1.08, 1.0, 0.88))
    run = smooth((v - 56.1) / 0.95)
    mx = 1250 - 560 * run
    hugging = smooth((v - 57.0) / 0.35)
    top = draw_char(img, 470, GY, 1.3, HERO, mood="happy", hug=hugging, face=1)
    number_tag(img, str(50 + int(max(0, v - 56.0) * 7)), 400, top - 80, 100, color=(255, 250, 220),
               glow=(255, 200, 60))
    topm = draw_char(img, mx, GY, 1.3, MAX, mood="happy", phase=None if run >= 1 else v * 10, face=-1, hug=hugging)
    number_tag(img, "413", mx + 70, topm - 80, 80, glow=(255, 120, 90))
    if hugging > 0.5:
        for k in range(5):
            age = (v - 57.2 + k * 0.33) % 1.6
            number_tag(img, "♥", 560 + 60 * math.sin(k * 2 + age * 3), top - 170 - age * 200, 60,
                       color=(255, 120, 150), glow=(255, 80, 120), alpha=1 - age / 1.6)
    if v > 58.0:  # speech bubble
        k = back_out((v - 58.07) / 0.35)
        if k > 0.05:
            bw, bh = int(560 * k), int(150 * k)
            bx, by = 640, 560
            d = ImageDraw.Draw(img)
            d.rounded_rectangle((bx - bw / 2, by - bh / 2, bx + bw / 2, by + bh / 2), 40, fill=(255, 255, 255, 255),
                                outline=(30, 30, 40, 255), width=6)
            d.polygon([(bx + 40 * k, by + bh / 2 - 4), (bx + 110 * k, by + bh / 2 + 70 * k), (bx + 120 * k, by + bh / 2 - 4)],
                      fill=(255, 255, 255, 255))
            if k > 0.9:
                f = font(F_BLACK, 50)
                txt = '"I remember you."'
                d.text((bx - f.getlength(txt) / 2, by - 32), txt, font=f, fill=(30, 30, 40, 255))
    return img


def sc_cta(lt, v):
    img = gradient((25, 20, 40), (10, 8, 18))
    lay = polaroid("back", 1.0, None)
    d = ImageDraw.Draw(lay)
    # the name she wrote at the bottom – smudged
    d.text((60, 600), "Your father:", font=font(F_HAND, 46), fill=(40, 40, 90, 255))
    rng = np.random.default_rng(4)
    for k in range(10):
        y = 655 + int(rng.integers(-8, 8))
        d.line([(60 + k * 30, y), (110 + k * 30, y + int(rng.integers(-10, 10)))], fill=(30, 30, 60, 255), width=14)
    lay = lay.resize((int(lay.width * 0.95), int(lay.height * 0.95)))
    lay = lay.rotate(3 * math.sin(lt * 0.7), resample=Image.BICUBIC, expand=True)
    img.alpha_composite(lay, dest=(int(540 - lay.width / 2), int(860 - lay.height / 2)))
    if v > 62.0:
        number_tag(img, "?", 760, 1170, 150, color=(255, 255, 255), glow=(255, 60, 60), scale=back_out((v - 62.05) / 0.4))
    k = back_out((v - 59.65) / 0.45)
    if k > 0.05:
        number_tag(img, "PART 2", 540, 300, 120, color=(255, 255, 255), glow=(255, 60, 60), scale=k)
    return img


SCENE_FN = dict(hook=sc_hook, famous=sc_famous, alone=sc_alone, ask=sc_ask, morning=sc_morning, ignored=sc_ignored,
                house=sc_house, photo=sc_photo, memory=sc_memory, funeral=sc_funeral, hug=sc_hug, cta=sc_cta)


# ---------------------------------------------------------------- captions (word by word)
def build_chunks():
    chunks, cur = [], []
    for i, (w, s, e) in enumerate(WORDS):
        cur.append(i)
        end_punct = w.rstrip('"').endswith((".", ",", "?", "!", ":", "..."))
        if len(cur) >= 3 or end_punct:
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    out = []
    for k, c in enumerate(chunks):
        st = WORDS[c[0]][1]
        en = WORDS[chunks[k + 1][0]][1] if k + 1 < len(chunks) else WORDS[c[-1]][2] + 1.5
        en = min(en, WORDS[c[-1]][2] + 0.6)
        out.append((st, en, c))
    return out


CHUNKS = build_chunks()


def clean(w):
    w = w.replace('"', "").replace("...", "…")
    return w.rstrip(".,:").lower() if not w.endswith(("?", "!", "…")) else w.lower()


def captions(img, v):
    for i, (w, st, en) in enumerate(WORDS):
        nxt = WORDS[i + 1][1] if i + 1 < len(WORDS) else en + 1.0
        if st - 0.03 <= v < min(nxt, en + 0.35):
            txt = clean(w)
            size = 150
            f = font(F_ROUND, size)
            while f.getlength(txt) > 960 and size > 80:
                size -= 10
                f = font(F_ROUND, size)
            key = ("cap", txt, size)
            if key not in _glow:
                tw = int(f.getlength(txt)) + 60
                lay = Image.new("RGBA", (tw, int(size * 1.7)), (0, 0, 0, 0))
                dd = ImageDraw.Draw(lay)
                dd.text((30, size * 0.3 + 8), txt, font=f, fill=(0, 0, 0, 140), stroke_width=12, stroke_fill=(0, 0, 0, 140))
                lay = lay.filter(ImageFilter.GaussianBlur(6))
                dd = ImageDraw.Draw(lay)
                dd.text((30, size * 0.3), txt, font=f, fill=(255, 255, 255, 255), stroke_width=11,
                        stroke_fill=(10, 10, 14, 255))
                _glow[key] = lay
            lay = _glow[key]
            pop = back_out((v - st) / 0.16)
            sc = 0.7 + 0.3 * pop
            if sc < 0.99:
                lay = lay.resize((max(2, int(lay.width * sc)), max(2, int(lay.height * sc))))
            img.alpha_composite(lay, dest=(int(540 - lay.width / 2), int(1230 - lay.height / 2)))
            break


# ---------------------------------------------------------------- frame
_vig = {}


# per-scene key light: (x, y, radius, (r, g, b) tint, ambient)
LIGHTS = dict(hook=(820, 700, 900, (1.12, 1.0, 0.82), 0.62), famous=(540, 600, 850, (1.12, 1.0, 0.85), 0.6),
              alone=(540, 900, 520, (1.05, 1.0, 0.9), 0.28), ask=(300, 600, 950, (1.1, 1.0, 0.86), 0.62),
              morning=(800, 500, 900, (1.0, 0.94, 0.82), 0.6), ignored=(540, 800, 900, (0.95, 1.0, 1.08), 0.55),
              house=(740, 940, 700, (1.2, 0.95, 0.8), 0.55), photo=(560, 800, 700, (1.0, 0.92, 0.78), 0.45),
              memory=(600, 900, 800, (1.2, 1.0, 0.85), 0.5), funeral=(540, 700, 900, (1.08, 1.0, 0.92), 0.5),
              hug=(600, 700, 900, (1.15, 1.02, 0.85), 0.62), cta=(540, 860, 650, (1.1, 1.0, 0.95), 0.3))


def light_map(name):
    key = ("light", name)
    if key not in _vig:
        lx, ly, rad, tint, amb = LIGHTS[name]
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        g = np.exp(-(((xx - lx) ** 2 + (yy - ly) ** 2) / (rad ** 2)))
        lm = amb + (1.25 - amb) * g
        r = np.sqrt(((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
        vig = np.clip(1.12 - r ** 2 * 0.6, 0.3, 1.0)
        _vig[key] = (lm * vig)[..., None] * np.array(tint, np.float32)
    return _vig[key]


# per-scene camera: (zoom, focus x, focus y)
CAMS = dict(hook=(1.35, 540, 1250), famous=(1.3, 545, 1250), ask=(1.22, 600, 1250), ignored=(1.3, 540, 1250),
            morning=(1.4, 420, 1150), memory=(1.2, 520, 1150), funeral=(1.18, 540, 1200), hug=(1.3, 560, 1250),
            alone=(1.1, 540, 1200))
BOKEH = {"hook", "famous", "hug", "funeral", "memory", "alone"}


def camera(img, name, v):
    if name in CAMS:
        z, fx, fy = CAMS[name]
        z *= 1.0 + 0.01 * math.sin(v * 0.7)          # subtle handheld breathing
        fx += 6 * math.sin(v * 0.9)
        cw, ch = W / z, H / z
        x0 = min(max(0, fx - cw / 2), W - cw)
        y0 = min(max(0, fy - ch * 0.62), H - ch)
        img = img.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((W, H), Image.BICUBIC)
    if name in BOKEH:
        if "bokeh" not in _vig:
            lay = Image.new("RGBA", (W + 400, H), (0, 0, 0, 0))
            dd = ImageDraw.Draw(lay)
            rng = np.random.default_rng(9)
            for _ in range(26):
                x, y, r = rng.uniform(0, W + 400), rng.uniform(80, 1000), rng.uniform(25, 85)
                c = [(255, 220, 150), (255, 190, 120), (200, 220, 255)][int(rng.integers(0, 3))]
                dd.ellipse((x - r, y - r, x + r, y + r), fill=c + (int(rng.uniform(25, 70)),))
                dd.ellipse((x - r * 0.8, y - r * 0.8, x + r * 0.8, y + r * 0.8), fill=c + (int(rng.uniform(10, 30)),))
            _vig["bokeh"] = lay.filter(ImageFilter.GaussianBlur(4))
        off = int((v * 12) % 400)
        img.alpha_composite(_vig["bokeh"].crop((off, 0, off + W, H)))
    return img


def cinematic(arr, name, i):
    arr = arr * light_map(name)
    # bloom from bright areas (computed at quarter resolution)
    small = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).resize((W // 4, H // 4), Image.BILINEAR)
    sa = np.asarray(small).astype(np.float32)
    bright = np.clip(sa - 170, 0, 255)
    bl = Image.fromarray(bright.astype(np.uint8)).filter(ImageFilter.GaussianBlur(10)).resize((W, H), Image.BILINEAR)
    arr = arr + np.asarray(bl).astype(np.float32) * 0.9
    # split toning: teal shadows, warm highlights
    lum = (arr @ np.array([0.3, 0.59, 0.11], np.float32))[..., None] / 255.0
    arr = arr + (1 - lum) * np.array([-6, 4, 10], np.float32) + lum * np.array([10, 4, -8], np.float32)
    # contrast curve
    arr = 255 * (np.clip(arr / 255.0, 0, 1) ** 1.08)
    if "grain" not in _vig:
        rng = np.random.default_rng(5)
        _vig["grain"] = [rng.normal(0, 5, (H // 2, W // 2)).astype(np.float32) for _ in range(4)]
    g = _vig["grain"][i % 4]
    arr = arr + np.repeat(np.repeat(g, 2, 0), 2, 1)[..., None]
    return arr




def frame(i):
    t = i / FPS
    v = t - VO
    name, s0 = SCENES[0][1], SCENES[0][0]
    for st, nm in SCENES:
        if v >= st:
            name, s0 = nm, st
    img = camera(SCENE_FN[name](v - s0, v).convert("RGBA"), name, v)
    arr = cinematic(np.asarray(img.convert("RGB")).astype(np.float32), name, i)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")
    captions(img, v)
    arr = np.asarray(img.convert("RGB")).astype(np.float32)
    # quick white flash on cuts + fades
    for st, _ in SCENES[1:]:
        dt = v - st
        if 0 <= dt < 0.18:
            arr = arr + (255 - arr) * (0.35 * (1 - dt / 0.18))
    k = smooth(t / 0.4) * smooth((DUR - t) / 0.8)
    arr *= k
    return np.clip(arr, 0, 255).astype(np.uint8).tobytes()


# ---------------------------------------------------------------- music + sfx
def note(f, dur, sr, kind="pluck"):
    tt = np.arange(int(dur * sr)) / sr
    if kind == "pluck":
        env = np.exp(-tt * 5.0) * np.clip(tt / 0.005, 0, 1)
        return (np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(4 * np.pi * f * tt) + 0.12 * np.sin(6 * np.pi * f * tt)) * env
    if kind == "pad":
        env = np.clip(tt / 0.8, 0, 1) * np.clip((dur - tt) / 0.8, 0, 1)
        return (np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(2 * np.pi * f * 1.003 * tt)
                + 0.25 * np.sin(4 * np.pi * f * tt)) * env
    if kind == "bell":
        env = np.exp(-tt * 3.0)
        return (np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(2 * np.pi * f * 2.76 * tt) * np.exp(-tt * 6)) * env


def hz(n):  # midi -> Hz
    return 440.0 * 2 ** ((n - 69) / 12)


def make_audio(path, sr=44100):
    n = int(DUR * sr)
    out = np.zeros(n)

    def add(sig, t0, gain):
        i0 = int(t0 * sr)
        if i0 >= n:
            return
        e = min(n, i0 + len(sig))
        out[i0:e] += sig[: e - i0] * gain

    bar = 3.0
    chords_a = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]   # Am F C G
    chords_c = [(48, 52, 55), (55, 59, 62), (57, 60, 64), (53, 57, 60)]   # C G Am F
    zero_t = 24.34 + VO
    warm_t = 51.85 + VO
    # part 1: mysterious arpeggio
    t = 0.0
    k = 0
    while t < zero_t:
        ch = chords_a[k % 4]
        add(note(hz(ch[0] - 12), bar + 0.8, sr, "pad"), t, 0.05)
        add(note(hz(ch[1]), bar + 0.8, sr, "pad"), t, 0.025)
        seq = [ch[0], ch[1], ch[2], ch[1] + 12, ch[2], ch[1], ch[0] + 12, ch[2]]
        for j, m in enumerate(seq):
            tt = t + j * bar / 8
            if tt < zero_t:
                add(note(hz(m + 12), 1.2, sr), tt, 0.05)
        t += bar
        k += 1
    # part 2: dark, sparse
    t = zero_t + 0.6
    drone_len = warm_t - t
    tt = np.arange(int(drone_len * sr)) / sr
    drone = (np.sin(2 * np.pi * hz(33) * tt) + 0.6 * np.sin(2 * np.pi * hz(40) * tt)) * np.clip(tt / 2, 0, 1) * \
        np.clip((drone_len - tt) / 1.5, 0, 1)
    add(drone, t, 0.07)
    for j, m in enumerate([69, 64, 67, 60, 64, 62, 57, 64, 60, 59, 57, 52, 57, 60, 64, 69]):
        add(note(hz(m), 2.5, sr, "bell"), t + j * 1.6, 0.045)
    # part 3: warm build
    t = warm_t
    k = 0
    while t < DUR:
        ch = chords_c[k % 4]
        g = 0.6 + 0.4 * min(1.0, (t - warm_t) / 6)
        for m in ch:
            add(note(hz(m - 12), bar + 0.8, sr, "pad"), t, 0.03 * g)
        for j in range(8):
            m = [ch[0], ch[1], ch[2], ch[1] + 12][j % 4] + 12
            add(note(hz(m), 1.0, sr), t + j * bar / 8, 0.05 * g)
        t += bar
        k += 1

    rng = np.random.default_rng(2)

    def ding(t0, base=1320, gain=0.12):
        add(note(base, 0.9, sr, "bell"), t0, gain)
        add(note(base * 1.5, 0.9, sr, "bell"), t0 + 0.04, gain * 0.6)

    def whoosh(t0, gain=0.08):
        ln = int(0.45 * sr)
        nz = rng.normal(0, 1, ln)
        nz = np.convolve(nz, np.ones(12) / 12, mode="same")
        env = np.sin(np.linspace(0, np.pi, ln)) ** 2
        add(nz * env, t0 - 0.25, gain)

    for v0 in (7.38, 9.85):
        ding(v0 + VO, 1320)
    ding(13.11 + VO, 880, 0.16)
    for st, _ in SCENES[1:]:
        whoosh(st + VO)
    # glitch on zero
    ln = int(0.7 * sr)
    tt = np.arange(ln) / sr
    sq = np.sign(np.sin(2 * np.pi * 110 * tt * (1 + 3 * (rng.random(ln) > 0.97)))) * 0.5 + rng.normal(0, 0.5, ln)
    sq *= (np.floor(tt * 40) % 2 == 0)
    add(sq * np.exp(-tt * 2), zero_t, 0.12)
    tt = np.arange(int(1.5 * sr)) / sr
    add(np.sin(2 * np.pi * (60 * np.exp(-tt * 2) + 30) * tt) * np.exp(-tt * 2.5), zero_t, 0.35)
    # count-up chimes
    for j, v0 in enumerate((53.8, 54.37, 54.97)):
        ding(v0 + VO, 990 * 2 ** (j * 4 / 12), 0.14)
    ding(57.3 + VO, 1568, 0.1)
    ding(59.65 + VO, 660, 0.14)

    env = np.clip(np.arange(n) / sr / 0.5, 0, 1) * np.clip((DUR - np.arange(n) / sr) / 1.5, 0, 1)
    out *= env
    out /= np.abs(out).max() / 0.8
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", os.path.join(HERE, "voice.mp3"), "-ac", "1", "-ar",
                          str(sr), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    vo = np.frombuffer(raw, np.float32).astype(np.float64)
    vo = vo / (np.abs(vo).max() + 1e-9) * 0.9
    voice = np.zeros(n)
    i0 = int(VO * sr)
    m = min(len(vo), n - i0)
    voice[i0:i0 + m] = vo[:m]
    lvl = np.convolve(np.abs(voice), np.ones(int(0.3 * sr)) / (0.3 * sr), mode="same")
    duck = 1 - 0.55 * np.clip(lvl / 0.05, 0, 1)
    mixd = out * 0.5 * duck + voice
    mixd /= max(1.0, np.abs(mixd).max() / 0.95)
    st = np.stack([mixd, mixd], 1)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes((st * 32767).astype(np.int16).tobytes())


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--still":
        for ts in map(float, sys.argv[2:]):
            Image.frombytes("RGB", (W, H), frame(int(ts * FPS))).save(os.path.join(HERE, f"still_{ts:05.1f}.png"))
        return
    wav = os.path.join(HERE, "mix.wav")
    tmp = os.path.join(HERE, "tmp.mp4")
    mp4 = os.path.join(HERE, "town_video.mp4")
    make_audio(wav)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
                           f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "medium",
                           "-crf", "28", "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100",
                           "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", tmp],
                          stdin=subprocess.PIPE)
    with Pool(os.cpu_count()) as pool:
        for k, buf in enumerate(pool.imap(frame, range(N), chunksize=4)):
            ff.stdin.write(buf)
            if k % 300 == 0:
                print(f"{k}/{N}", flush=True)
    ff.stdin.close()
    ff.wait()
    os.replace(tmp, mp4)
    os.remove(wav)
    print("done:", mp4)


if __name__ == "__main__":
    main()
