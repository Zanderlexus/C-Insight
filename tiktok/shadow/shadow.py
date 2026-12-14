"""In this town... your shadow does whatever it wants  (1080x1920, 30 fps, voice + SFX, no background music)

Original cast (Finn, Ziggy, Professor Noon) on the shared blocky renderer.
Run:  python3 shadow.py              -> shadow_town.mp4
      python3 shadow.py --still 3 17 (test frames)
"""
import importlib.util
import json
import math
import os
import subprocess
import sys
import wave
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("sz", os.path.join(HERE, "..", "sneeze", "sneeze.py"))
sz = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sz)
import ep1  # noqa: E402
from ep1 import GRANDPA, TOWN, bg, char, char_rot, gradient, head_geo, hz, part, push, tone  # noqa: E402
from town_video import back_out, clamp, number_tag, smooth  # noqa: E402
import town_video as tv  # noqa: E402

tag, dim = sz.tag, sz.dim

W, H, FPS, GY = 1080, 1920, 30, 1390
TL = json.load(open(os.path.join(HERE, "timeline.json")))
SEG = {s["id"]: s for s in TL["segments"]}
END_CARD = 3.2
DUR = round(TL["duration"] + END_CARD, 2)
N = int(DUR * FPS)


def S(sid):
    return SEG[sid]["start"]


def E(sid):
    return SEG[sid]["end"]


def wt(sid, word, nth=0):
    k = 0
    for w, st, en in SEG[sid]["words"]:
        if w.lower().strip('".,!?…').startswith(word.lower()):
            if k == nth:
                return st
            k += 1
    raise KeyError((sid, word, nth))


# ---------------------------------------------------------------- cast (original)
FINN = dict(skin=(241, 194, 150), shirt=(40, 150, 220), pants=(50, 50, 70), hair=(235, 195, 90))
ZIG = dict(skin=(241, 194, 150), shirt=(255, 205, 60), pants=(220, 90, 120), hair=(225, 110, 50), bun=True)
NOON = dict(skin=(235, 205, 180), shirt=(245, 245, 250), pants=(90, 90, 110), hair=(240, 240, 245), tie=(255, 200, 40))


def finn(img, x, gy, s, **kw):
    return char(img, x, gy, s, FINN, spiky=True, **kw)


def ziggy(img, x, gy, s, **kw):
    return char(img, x, gy, s, ZIG, **kw)


def noon(img, x, gy, s, **kw):
    out = char(img, x, gy, s, NOON, spiky=True, **kw)
    hy0, cx, cy = head_geo(x, gy, s, face=kw.get("face", 0.0))
    d = ImageDraw.Draw(img)
    for side in (-1, 1):                                        # big sunglasses
        gx = cx + side * 22 * s
        d.rounded_rectangle((gx - 20 * s, cy - 14 * s, gx + 20 * s, cy + 12 * s), 6 * s, fill=(20, 20, 26, 255))
        d.line([(gx - 12 * s, cy - 8 * s), (gx - 2 * s, cy - 8 * s)], fill=(255, 255, 255, 160), width=max(2, int(3 * s)))
    d.line([(cx - 4 * s, cy - 4 * s), (cx + 4 * s, cy - 4 * s)], fill=(20, 20, 26, 255), width=max(2, int(4 * s)))
    return out


def shadow(img, drawer, x, gy, s, alpha=0.55, col=(18, 16, 34), blur=3, eyes=0.0, **kw):
    """Silhouette of a character, drawn wherever the shadow 'wants' to be."""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    drawer(lay, x, gy, s, **kw)
    arr = np.asarray(lay).copy()
    arr[..., 0], arr[..., 1], arr[..., 2] = col
    arr[..., 3] = (arr[..., 3].astype(np.float32) * alpha).astype(np.uint8)
    lay = Image.fromarray(arr)
    if blur:
        lay = lay.filter(ImageFilter.GaussianBlur(blur))
    img.alpha_composite(lay)
    if eyes > 0:
        hy0, cx, cy = head_geo(x, gy, s, face=kw.get("face", 0.0))
        d = ImageDraw.Draw(img)
        for side in (-1, 1):
            ex = cx + side * 21 * s
            d.ellipse((ex - 9 * s, cy - 10 * s, ex + 9 * s, cy + 8 * s), fill=(255, 255, 230, int(255 * eyes)))


def bright(img, k):
    """Wash the frame out towards white (the 'always noon' light)."""
    if k <= 0:
        return img
    return Image.blend(img, Image.new("RGBA", (W, H), (255, 252, 235, 255)), clamp(k) * 0.35)


# ---------------------------------------------------------------- sets
_env = {}


def env(name):
    if name in _env:
        return _env[name].copy()
    if name == "pool":
        img = gradient((120, 200, 255), (200, 235, 255))
        d = ImageDraw.Draw(img)
        for k in range(5):
            part(img, -40 + k * 260, 880 - (k % 2) * 60, 180 + k * 260, 1150, (80, 160, 90), 1.0, 255, 60)
        d.rectangle((0, 1150, W, H), fill=(110, 190, 90, 255))
        part(img, 440, 1250, W + 40, 1500, (235, 235, 240), 1.0, 255, 20)            # pool rim
        d.rectangle((470, 1280, W, 1480), fill=(60, 170, 230, 255))
        img = img.filter(ImageFilter.GaussianBlur(5))
    elif name == "roof":
        img = gradient((140, 200, 250), (230, 240, 255))
        d = ImageDraw.Draw(img)
        img2, _, _ = tv.town_view(2100)
        img.alpha_composite(img2.resize((W, H)).crop((0, 300, W, H)).resize((W, H - 300)), dest=(0, 900))
        img = img.filter(ImageFilter.GaussianBlur(5))
        part(img, -40, 1450, W + 40, 1560, (170, 80, 70), 1.0, 255, 14)              # roof edge
        ImageDraw.Draw(img).rectangle((0, 1540, W, H), fill=(150, 70, 60, 255))
    elif name == "bedroom":
        img = gradient((70, 80, 140), (100, 90, 150))
        part(img, 0, 1450, W, H, (110, 85, 100), 1.0, 255, 4, depth=False)
        part(img, 80, 380, 360, 760, (40, 50, 110), 1.0, 255, 14)                    # window
        ImageDraw.Draw(img).ellipse((180, 460, 260, 540), fill=(250, 245, 210, 255))
        img = img.filter(ImageFilter.GaussianBlur(4))
    _env[name] = img
    return img.copy()


def spotlight(img, x, y, s, on=1.0, angle=0.0):
    lay = Image.new("RGBA", (int(420 * s), int(420 * s)), (0, 0, 0, 0))
    part(lay, 60 * s, 110 * s, 360 * s, 310 * s, (70, 70, 85), s, 255, 60 * s)
    dl = ImageDraw.Draw(lay)
    dl.ellipse((90 * s, 130 * s, 330 * s, 290 * s), fill=(255, 250, 210, 255) if on > 0.5 else (90, 90, 100, 255))
    part(lay, 190 * s, 300 * s, 230 * s, 410 * s, (60, 60, 70), s, 255, 8 * s)
    lay = lay.rotate(angle, expand=True, resample=Image.BILINEAR)
    if on > 0:
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse((x - 260 * s, y - 220 * s, x + 260 * s, y + 220 * s), fill=(255, 250, 200, int(160 * on)))
        img.alpha_composite(g.filter(ImageFilter.GaussianBlur(60)))
    img.alpha_composite(lay, dest=(int(x - lay.width / 2), int(y - lay.height / 2)))


def beam(img, x, y, k=1.0, spread=700):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(lay).polygon([(x - 90, y), (x + 90, y), (x + spread, H), (x - spread, H)],
                                fill=(255, 250, 210, int(70 * k)))
    img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(30)))


def umbrella(img, x, y, s, open_=1.0):
    d = ImageDraw.Draw(img)
    d.line([(x, y), (x, y + 380 * s)], fill=(60, 50, 50, 255), width=int(14 * s))
    d.arc((x - 50 * s, y + 340 * s, x + 10 * s, y + 420 * s), 0, 180, fill=(60, 50, 50, 255), width=int(14 * s))
    w = (60 + 440 * open_) * s
    h = (300 - 120 * open_) * s
    pts = [(x, y - h)]
    for k in range(9):
        u = k / 8
        px = x - w + 2 * w * u
        py = y - (0 if k % 2 == 0 else 26 * s * open_)
        pts.append((px, py))
    d.polygon(pts[:1] + pts[1:], fill=(220, 50, 60, 255))
    for k in range(1, 8, 2):
        u = k / 8
        d.polygon([(x, y - h), (x - w + 2 * w * (u - 0.0625), y), (x - w + 2 * w * (u + 0.0625), y)],
                  fill=(250, 250, 250, 255))


# ---------------------------------------------------------------- scenes
def sc_hook(v):  # s1-s2
    img = bg("town")
    t_w, t_m = wt("s1", "whatever"), wt("s2", "menace")
    free = smooth((v - t_w + 0.2) / 0.6)
    dance = math.sin(v * 7)
    shadow(img, finn, 540 + 220 * free, GY - 20, 1.75, arms_up=free * (0.5 + 0.5 * dance),
           phase=v * 9 if free > 0.5 else None, face=dance * free)
    finn(img, 430, GY + 60, 1.6, mood="n" if v < t_m else "o", face=0.6 * free)
    if v > t_m:
        tag(img, "?!", 430, 620, 110, glow=(255, 200, 60), sc=back_out((v - t_m) / 0.3))
    return push(img, 1.0 + 0.1 * smooth(v / 5), 540, 1100)


def sc_intro(v):  # s3
    img = bg("town")
    t_f, t_z = wt("s3", "finn"), wt("s3", "ziggy")
    shadow(img, finn, 420, GY - 30, 1.55, arms_up=0.8, face=1)
    shadow(img, ziggy, 820, GY - 30, 1.2, arms_up=0.3 + 0.3 * math.sin(v * 8))
    finn(img, 340, GY + 60, 1.5, mood="happy", face=0.5)
    pop = back_out((v - t_z + 0.1) / 0.35)
    ziggy(img, 720, GY + 60 + 300 * (1 - min(1, pop)), 1.1, mood="happy", face=-0.5)
    if v > t_f:
        tag(img, "FINN", 340, 760, 70, glow=(40, 150, 220), sc=back_out((v - t_f) / 0.3))
    if v > t_z:
        tag(img, "ZIGGY", 720, 860, 70, glow=(255, 160, 40), sc=back_out((v - t_z) / 0.3))
    return img


def vase_pieces(img, x, y, v, t0):
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(3)
    k = clamp((v - t0) / 0.4)
    for j in range(7):
        a = rng.uniform(math.pi * 1.05, math.pi * 1.95)
        r = 30 + 140 * k * rng.uniform(0.6, 1.2)
        px, py = x + math.cos(a) * r, y + 10 - abs(math.sin(a)) * 30 * k
        d.polygon([(px - 18, py), (px + 14, py - 10), (px + 8, py + 14)], fill=(90, 160, 220, 255))


def ziggy_shout(sid):
    def sc(v):
        img = bg("town")
        t0 = S(sid)
        shake = math.sin(v * 70) * 12 if v - t0 < 0.9 else 0
        shadow(img, ziggy, 820, 1460, 2.0, arms_up=0.0, face=-1, mood="happy")          # the shadow looks innocent
        ziggy(img, 450 + shake, 1560, 2.5, mood="o", arms_up=1.0)
        if sid == "s4":
            vase_pieces(img, 820, 1500, v, t0 - 0.5)
        k = clamp(1 - (v - t0) / 1.2)
        if k > 0:
            d = ImageDraw.Draw(img)
            for j in range(24):
                a = j / 24 * 2 * math.pi
                d.line([(450 + math.cos(a) * 520, 1000 + math.sin(a) * 520),
                        (450 + math.cos(a) * 900, 1000 + math.sin(a) * 900)], fill=(255, 240, 150, int(200 * k)),
                       width=10)
        return img
    return sc


def sc_honest(v):  # s5 – Ziggy's shadow sneaks away with the vase
    img = bg("town")
    t_u = wt("s5", "usually")
    k = smooth((v - t_u) / 1.2)
    shadow(img, ziggy, 700 + 350 * k, GY - 20, 1.3, phase=v * 10 if k > 0 else None, arms_up=0.4, face=1)
    finn(img, 300, GY + 60, 1.5, mood="n", face=1)
    ziggy(img, 520, GY + 60, 1.1, mood="happy", face=-0.5)
    return img


def sc_pancakes(v):  # s6
    img = bg("kitchen")
    t_a = wt("s6", "ate")
    t_f = wt("s6", "fork")
    eating = v > t_a - 0.2
    chew = 0.5 + 0.5 * math.sin(v * 14)
    shadow(img, finn, 640, 1060, 1.45, alpha=0.5, arms_up=chew * 0.8 if eating else 0.0, face=-0.6, blur=6)
    finn(img, 300, 1560, 1.7, mood="o" if eating else "happy", face=0.6, arms_up=0.35)
    d = ImageDraw.Draw(img)
    d.line([(400, 1110), (470, 990)], fill=(200, 200, 210, 255), width=10)                      # fork
    part(img, 470, 1040, 700, 1070, (245, 245, 250), 1.0, 255, 14)                              # plate
    left = 5 - int(clamp((v - t_a) / 1.5) * 5) if eating else 5
    for k in range(left):
        part(img, 500, 1010 - k * 22, 670, 1040 - k * 22, (225, 160, 80), 1.0, 255, 12)
    if v > t_f:
        tag(img, "?", 300, 700, 120, glow=(255, 200, 60), sc=back_out((v - t_f) / 0.3))
    return img


def sc_school(v):  # s7
    img = bg("class")
    t_r, t_w = wt("s7", "raised"), wt("s7", "wrong")
    hand = smooth((v - t_r + 0.2) / 0.4)
    shadow(img, finn, 560, 1000, 1.3, alpha=0.45, arms_up=hand, face=0.4, blur=5)
    finn(img, 300, 1620, 1.7, mood="o" if v > t_w else "n", face=0.4)
    part(img, 100, 1340, 620, 1400, (150, 100, 60), 1.0, 255, 10)                               # desk
    part(img, 130, 1400, 590, 1620, (130, 85, 50), 1.0, 255, 10)
    for j, (x, y) in enumerate([(300, 450), (520, 600), (760, 480)]):
        t0 = t_w + j * 0.2
        if v > t0:
            tag(img, "✗", x + 120, y, 130, col=(255, 70, 70), glow=(255, 40, 40), sc=back_out((v - t0) / 0.3))
    return img


def sc_pool(v):  # s8
    img = env("pool")
    t_c, t_s, t_g = wt("s8", "cannonball"), wt("s8", "soaked"), wt("s8", "grass")
    wet = v > t_s - 0.1
    finn(img, 230, 1560, 1.5, mood="o" if wet else "happy", face=1)
    k = clamp((v - t_c + 0.3) / 0.8)
    if k < 1:  # shadow balls up and flies into the pool
        bx = 330 + 470 * k
        by = 1250 - 500 * math.sin(k * math.pi)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        if k <= 0:
            shadow(lay, finn, 360, 1500, 1.4, alpha=1.0, arms_up=0.6, face=1, blur=0)
        else:
            ImageDraw.Draw(lay).ellipse((bx - 110, by - 110, bx + 110, by + 110), fill=(18, 16, 34, 255))
        arr = np.asarray(lay).copy()
        arr[..., 3] = (arr[..., 3] * 0.6).astype(np.uint8)
        img.alpha_composite(Image.fromarray(arr).filter(ImageFilter.GaussianBlur(4)))
    d = ImageDraw.Draw(img)
    if v > t_c + 0.5:  # splash arc lands on Finn
        u = clamp((v - t_c - 0.5) / 1.0)
        rng = np.random.default_rng(5)
        for j in range(40):
            px = 800 + (230 - 800) * u * rng.uniform(0.7, 1.1) + rng.normal(0, 30)
            py = 1290 - 600 * math.sin(u * math.pi) * rng.uniform(0.7, 1.1) + 400 * u * u
            r = rng.uniform(8, 18)
            d.ellipse((px - r, py - r, px + r, py + r), fill=(120, 200, 255, int(230 * (1 - u * 0.5))))
    if wet:
        hy0, cx, cy = head_geo(230, 1560, 1.5, face=1)
        for j in range(5):
            u = (v * 1.5 + j / 5) % 1
            px = cx - 70 + j * 35
            py = hy0 + 30 + u * 300
            d.ellipse((px - 8, py - 12, px + 8, py + 12), fill=(120, 200, 255, int(255 * (1 - u))))
    if v > t_g:
        tag(img, "GRASS", 230, 760, 80, glow=(80, 200, 90), sc=back_out((v - t_g) / 0.3))
    return img


def sc_bright(v):  # s9
    img = bg("town")
    t_b = wt("s9", "bright")
    k = smooth((v - t_b + 0.3) / 1.2)
    shadow(img, finn, 600 - 120 * k, GY - 20, 1.55, alpha=0.55 * (1 - 0.6 * k), face=-1)
    finn(img, 450, GY + 60, 1.6, mood="o" if k > 0.3 else "n", arms_up=0.35 * k, face=0)
    return bright(img, k * 0.8)


def sc_noon(v):  # s10 – spotlight rises, low angle reveal
    img = bg("town")
    t_s, t_p = wt("s10", "spotlight"), wt("s10", "professor")
    rise = smooth((v - t_s + 0.3) / 1.4)
    if t_p - 0.3 > v:
        part(img, 340, 700, 740, 1300, (230, 220, 200), 1.0, 255, 20)                          # town hall
        ImageDraw.Draw(img).polygon([(300, 710), (540, 520), (780, 710)], fill=(170, 80, 70, 255))
        spotlight(img, 540, 900 - 540 * rise, 1.2, on=rise)
        if rise > 0.3:
            beam(img, 540, 400, rise)
        return bright(img, 0.4 * rise)
    tilt = smooth((v - t_p) / 2.0)
    beam(img, 540, -50, 1.0, 900)
    noon(img, 540, 1760, 2.5, mood="happy", arms_up=0.5 * tilt)
    img = bright(img, 0.35)
    return push(img, 1.12, 540, 1500 - 450 * tilt)


def sc_noon_line(v):  # s11
    img = bg("town")
    beam(img, 540, -50, 1.0, 900)
    t_n = wt("s11", "noon")
    noon(img, 540, 1660, 3.0, mood="happy", arms_up=smooth((v - wt("s11", "no") + 0.2) / 0.4) * 0.7)
    if v > t_n:
        tag(img, "12:00", 540, 300, 150, col=(255, 222, 40), glow=(255, 140, 30), sc=back_out((v - t_n) / 0.3))
    return bright(img, 0.35)


def sc_shrink(v):  # s12
    img = bg("town")
    t_s = wt("s12", "shrank")
    k = smooth((v - t_s + 0.3) / 1.3)
    xs = [150, 380, 640, 900]
    for i, x in enumerate(xs):
        L = TOWN[(i + 2) % len(TOWN)]
        if k < 0.98:
            shadow(img, lambda im, xx, g, s, **kw: char(im, xx, g, s, L, **kw), x + 90 * (1 - k), GY + 60 - 10 * (1 - k),
                   1.2 * (1 - 0.8 * k) + 0.01, alpha=0.55 * (1 - k))
        char(img, x, GY + 120, 1.2, L, mood="o" if k > 0.3 else "n", face=0)
    beam(img, 540, -50, 1.0, 900)
    return bright(img, 0.45)


def sc_nothing(v):  # s13
    img = bg("town")
    t_d = wt("s13", "dog")
    part(img, 560, 1080, 960, 1400, (180, 110, 70), 1.0, 255, 20)                               # dog house
    ImageDraw.Draw(img).polygon([(520, 1090), (760, 900), (1000, 1090)], fill=(150, 70, 50, 255))
    part(img, 680, 1200, 840, 1400, (30, 25, 30), 1.0, 255, 50, depth=False)
    if v > t_d:
        blink = 0 if (v * 1.3) % 1 < 0.08 else 1
        d = ImageDraw.Draw(img)
        for side in (-1, 1):
            d.ellipse((760 + side * 30 - 12, 1290 - 12 * blink, 760 + side * 30 + 12, 1290 + 12 * blink),
                      fill=(255, 255, 255, 255))
    char(img, 300, GY + 120, 1.5, GRANDPA, mood="sad", face=1, arms_up=0.3)
    beam(img, 540, -50, 1.0, 900)
    return bright(img, 0.45)


def sc_gone(v):  # s14-s15
    img = bg("town")
    t_g, t_m = wt("s14", "gone"), wt("s15", "missed")
    finn(img, 540, 1600, 2.2, mood="sad" if v > t_g else "n", face=0.3 if v < t_g else 0)
    if v > t_m:
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        shadow(lay, finn, 760, 1560, 2.0, alpha=1.0, blur=0, arms_up=0.8)
        a = np.asarray(lay)[..., 3]
        edge = np.asarray(Image.fromarray(a).filter(ImageFilter.FIND_EDGES)) > 40
        arr = np.zeros((H, W, 4), np.uint8)
        arr[edge] = (40, 40, 70, int(200 * smooth((v - t_m) / 0.8)))
        img.alpha_composite(Image.fromarray(arr).filter(ImageFilter.GaussianBlur(1)))
    img = bright(img, 0.35)
    return push(img, 1.0 + 0.12 * smooth((v - S("s14")) / 4), 540, 1000)


def sc_climb(v):  # s16
    img = env("roof")
    k = smooth((v - S("s16")) / 3.5)
    spotlight(img, 860, 700, 1.0, on=1.0)
    beam(img, 860, 700, 0.8, 600)
    finn(img, 300, 1460 + 300 * (1 - k), 1.4, mood="n", face=1, arms_up=0.6, phase=v * 8 if k < 0.95 else None)
    ziggy(img, 480, 1460 + 400 * (1 - k), 1.05, mood="happy", face=1, arms_up=0.6)
    umbrella(img, 200, 1000 + 300 * (1 - k), 0.8, open_=0.0)
    return bright(img, 0.3)


def sc_umbrella(v):  # s17-s18
    img = env("roof")
    t_o = wt("s17", "opened")
    t_s = wt("s18", "shadow")
    op = smooth((v - t_o) / 0.4)
    spotlight(img, 860, 700, 1.0, on=1.0)
    finn(img, 360, 1460, 1.4, mood="o", face=1, arms_up=0.9)
    ziggy(img, 180, 1460, 1.05, mood="o", face=1, arms_up=0.9)
    umbrella(img, 600, 820, 1.0, open_=op)
    if v > t_s - 0.2:
        k = smooth((v - t_s + 0.2) / 0.6)
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(g).polygon([(100, 820), (1100, 820), (W + 600, H), (-600, H)], fill=(10, 10, 25, int(210 * k)))
        img.alpha_composite(g.filter(ImageFilter.GaussianBlur(20)))
        img = bright(img, 0.3 * (1 - k))
    else:
        beam(img, 860, 700, 0.8, 600)
        img = bright(img, 0.3)
    return img


def sc_jump(v):  # s19-s20
    img = env("roof")
    img = dim(img, 0.4, (0.9, 0.9, 1.1))
    t_j, t_p, t_r = wt("s19", "jumped"), wt("s20", "pushed"), wt("s20", "ran")
    off = smooth((v - t_p) / 0.9)
    spotlight(img, 860 + 260 * off, 700 + 700 * off * off, 1.0, on=1.0 - off, angle=-80 * off)
    rng = np.random.default_rng(21)
    for j in range(14):  # shadows leap up from the town
        t0 = t_j - 0.3 + j * 0.12
        u = clamp((v - t0) / 1.0)
        if u <= 0:
            continue
        x0 = rng.uniform(60, 1020)
        x = x0 + (700 - x0) * u * 0.6
        y = 2100 - (2100 - 1000 - rng.uniform(-150, 250)) * math.sin(min(1, u) * math.pi / 2)
        L = TOWN[j % len(TOWN)]
        shadow(img, lambda im, xx, g, s, **kw: char(im, xx, g, s, L, **kw), x + (math.sin(v * 3 + j) * 20 if u >= 1 else 0),
               y, 0.8, alpha=0.85, arms_up=1.0, blur=2)
    if v > t_r - 0.2:  # Professor Noon runs off in the dark
        k = clamp((v - t_r + 0.2) / 1.6)
        noon(img, 150 + 800 * k, 1720, 0.9, mood="o", phase=v * 16)
    umbrella(img, 600, 820, 1.0, open_=1.0)
    finn(img, 360, 1460, 1.4, mood="happy", face=1, arms_up=0.9)
    ziggy(img, 180, 1460, 1.05, mood="happy", face=1, arms_up=0.9)
    return img


def sc_night(v):  # s22
    img = env("bedroom")
    t_t = wt("s22", "tucked")
    tuck = smooth((v - t_t + 0.2) / 0.6)
    shadow(img, finn, 640, 1300, 1.5, alpha=0.5, hug=tuck, face=-1, blur=5)
    part(img, 100, 1300, 820, 1460, (110, 70, 50), 1.0, 255, 14)        # bed
    finn(img, 300, 1340, 1.1, mood="happy", face=1)
    part(img, 140, 1240, 780, 1330, (90, 120, 200), 1.0, 255, 20)       # blanket
    return push(img, 1.0 + 0.06 * smooth((v - S("s22")) / 3), 540, 1100)


def sc_off(v):  # s23 – cliffhanger
    img = env("bedroom")
    t_o = wt("s23", "off")
    t_w = wt("s23", "waving")
    off = v > t_o
    part(img, 100, 1300, 820, 1460, (110, 70, 50), 1.0, 255, 14)
    finn(img, 300, 1340, 1.1, mood="o" if off else "happy", face=1)
    part(img, 140, 1240, 780, 1330, (90, 120, 200), 1.0, 255, 20)
    if off:
        img = dim(img, 0.25, (0.8, 0.85, 1.2))
    wave_ = 0.6 + 0.4 * math.sin(v * 9) if v > t_w - 0.2 else 0.0
    shadow(img, finn, 680, 1300, 1.5, alpha=0.85 if off else 0.5, col=(4, 3, 10), arms_up=wave_, face=-1,
           eyes=smooth((v - t_w + 0.3) / 0.5) if off else 0.0, blur=5)
    z = 1.0 + (0.25 * smooth((v - t_w + 0.3) / 1.5) if off else 0)
    return push(img, z, 680, 900)


def sc_endcard(v):
    img = ep1.bg("dark")
    t0 = TL["duration"]
    shadow(img, finn, 640, 1640, 1.3, alpha=0.6, arms_up=0.5 + 0.5 * math.sin(v * 6 + 2), col=(60, 60, 100), blur=2,
           eyes=1.0)
    finn(img, 380, 1650, 1.25, mood="happy", arms_up=0.5 + 0.5 * math.sin(v * 6))
    ziggy(img, 820, 1650, 1.0, mood="happy", arms_up=0.5 + 0.5 * math.sin(v * 6 + 1))
    number_tag(img, "Follow", 540, 520, 150, color=(255, 255, 255), glow=(255, 80, 80), scale=back_out((v - t0) / 0.45))
    number_tag(img, "for Part 2", 540, 700, 110, color=(255, 222, 50), glow=(255, 140, 30),
               scale=back_out((v - t0 - 0.2) / 0.45))
    return img


SCENES = [
    (0.0, sc_hook, "day"), (S("s3") - 0.1, sc_intro, "day"), (S("s4") - 0.05, ziggy_shout("s4"), "pop"),
    (S("s5") - 0.1, sc_honest, "day"), (S("s6") - 0.1, sc_pancakes, "warm"), (S("s7") - 0.1, sc_school, "warm"),
    (S("s8") - 0.1, sc_pool, "day"), (S("s9") - 0.1, sc_bright, "day"), (S("s10") - 0.1, sc_noon, "villain"),
    (S("s11") - 0.1, sc_noon_line, "villain"), (S("s12") - 0.1, sc_shrink, "day"), (S("s13") - 0.1, sc_nothing, "day"),
    (S("s14") - 0.1, sc_gone, "day"), (S("s16") - 0.1, sc_climb, "pop"), (S("s17") - 0.1, sc_umbrella, "pop"),
    (S("s19") - 0.1, sc_jump, "night"), (S("s21") - 0.05, ziggy_shout("s21"), "pop"), (S("s22") - 0.1, sc_night, "night"),
    (S("s23") - 0.1, sc_off, "night"), (TL["duration"], sc_endcard, "pop"),
]

sz.WORDS = [(w, st, en, seg["catch"]) for seg in TL["segments"] for w, st, en in seg["words"]]
caption = sz.caption


def frame(i):
    v = i / FPS
    fn, light, cut = SCENES[0][1], SCENES[0][2], 0.0
    for st, f, lt in SCENES:
        if v >= st:
            fn, light, cut = f, lt, st
    img = fn(v).convert("RGBA")
    arr = tv.cinematic(np.asarray(img.convert("RGB")).astype(np.float32), light, i)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")
    caption(img, v)
    arr = np.asarray(img.convert("RGB")).astype(np.float32)
    dt = v - cut
    if cut > 0 and 0 <= dt < 0.12:
        arr = arr + (255 - arr) * (0.25 * (1 - dt / 0.12))
    arr *= smooth(v / 0.3) * smooth((DUR - v) / 0.5)
    return np.clip(arr, 0, 255).astype(np.uint8).tobytes()


# ---------------------------------------------------------------- audio (voice + SFX only, no music)
SR = 44100


def make_audio(path):
    n = int(DUR * SR)
    out = np.zeros(n)
    rng = np.random.default_rng(1)

    def add(sig, t0, g):
        i0 = int(t0 * SR)
        if i0 < 0:
            sig, i0 = sig[-i0:], 0
        e = min(n, i0 + len(sig))
        if e > i0:
            out[i0:e] += sig[: e - i0] * g

    def noise(dur, k=1):
        x = rng.normal(0, 1, int(dur * SR))
        return np.convolve(x, np.ones(k) / k, mode="same") if k > 1 else x

    def whoosh(t0, g=0.05):
        ln = int(0.3 * SR)
        add(noise(0.3, 10) * np.sin(np.linspace(0, np.pi, ln)) ** 2, t0 - 0.2, g)

    def thud(t0, g=0.3):
        tt = np.arange(int(0.35 * SR)) / SR
        add(np.sin(2 * np.pi * (90 * np.exp(-tt * 9) + 40) * tt) * np.exp(-tt * 9), t0, g)

    def bell(t0, f=1568, g=0.08):
        add(tone(f, 0.8, "sine", 5), t0, g)
        add(tone(f * 2.76, 0.4, "sine", 9), t0, g * 0.5)

    def pluck(t0, m, g=0.06):                       # sneaky pizzicato for the shadow
        add(tone(hz(m), 0.25, "sine", 18), t0, g)
        add(tone(hz(m + 12), 0.15, "sine", 30), t0, g * 0.3)

    def sneak(t0):
        for j, m in enumerate([62, 65, 62, 69]):
            pluck(t0 + j * 0.16, m)

    for st, _, _ in SCENES[1:]:
        whoosh(st)
    sneak(wt("s1", "whatever"))
    sneak(wt("s2", "menace") + 0.2)
    bell(wt("s3", "finn"), 1318, 0.05)
    bell(wt("s3", "ziggy"), 1568, 0.05)
    tb = S("s4") - 0.5                                                   # vase smash
    add(noise(0.5, 2) * np.exp(-np.arange(int(0.5 * SR)) / SR * 10), tb, 0.12)
    for j in range(5):
        add(tone(3000 + j * 400, 0.1, "sine", 40), tb + j * 0.04, 0.03)
    for sid in ("s4", "s21"):
        thud(S(sid), 0.2)
    sneak(wt("s5", "usually"))
    for j in range(6):                                                   # chomps
        ln = int(0.08 * SR)
        add(noise(0.08, 6) * np.exp(-np.arange(ln) / SR * 40), wt("s6", "ate") + j * 0.25, 0.1)
    for j in range(3):                                                   # wrong-answer buzzers
        add(tone(110, 0.35, "square", 3), wt("s7", "wrong") + j * 0.2, 0.05)
    tc = wt("s8", "cannonball")
    sneak(tc - 0.6)
    ln = int(0.9 * SR)
    add(noise(0.9, 6) * np.exp(-np.arange(ln) / SR * 4), tc + 0.5, 0.25)     # splash
    thud(tc + 0.5, 0.25)
    tb = wt("s9", "bright")                                              # rising brightness hum
    ln = int(1.5 * SR)
    tt = np.arange(ln) / SR
    add(np.sin(2 * np.pi * np.cumsum(300 + 600 * tt / tt[-1]) / SR) * np.sin(np.linspace(0, np.pi, ln)), tb - 0.3, 0.03)
    ts = wt("s10", "spotlight")
    thud(ts, 0.3)
    add(tone(hz(45), 1.4, "saw", 2.5), wt("s10", "professor"), 0.08)      # villain sting
    add(tone(hz(51), 1.4, "saw", 2.5), wt("s10", "professor"), 0.08)
    bell(wt("s11", "noon"), 1046, 0.07)
    bell(wt("s11", "noon") + 0.05, 2093, 0.04)
    ln = int(1.2 * SR)                                                    # shrinking slide
    tt = np.arange(ln) / SR
    add(np.sin(2 * np.pi * np.cumsum(900 - 700 * tt / tt[-1]) / SR) * np.exp(-tt * 1.5), wt("s12", "shrank"), 0.04)
    tt = np.arange(int(0.6 * SR)) / SR                                    # dog whimper
    add(np.sin(2 * np.pi * np.cumsum(1100 - 400 * tt) / SR) * np.sin(np.linspace(0, np.pi, len(tt))), wt("s13", "dog") + 0.5, 0.03)
    for j, m in enumerate([67, 64, 60]):
        add(tone(hz(m), 0.7, "sine", 4), wt("s14", "gone") + j * 0.25, 0.04)
    to = wt("s17", "opened")
    add(noise(0.35, 20) * np.sin(np.linspace(0, np.pi, int(0.35 * SR))) * 3, to, 0.06)   # umbrella fwump
    tsh = wt("s18", "shadow")
    add(tone(45, 2.0, "sine", 1.2), tsh, 0.3)
    add(tone(hz(33), 2.0, "saw", 1.5), tsh, 0.06)
    tj = wt("s19", "jumped")
    for j in range(14):
        whoosh(tj - 0.3 + j * 0.12 + 0.2, 0.03)
    tp = wt("s20", "pushed")
    thud(tp + 0.9, 0.5)
    ln = int(0.8 * SR)
    add(noise(0.8, 2) * np.exp(-np.arange(ln) / SR * 6), tp + 0.9, 0.18)  # crash
    for j in range(8):
        add(tone(hz(60), 0.06, "square", 30), wt("s20", "ran") + j * 0.15, 0.03)   # running feet
    tt = wt("s22", "tucked")
    for j, m in enumerate([76, 72, 69, 64]):
        add(tone(hz(m + 12), 1.2, "sine", 3), tt + j * 0.4, 0.04)
    add(tone(1800, 0.03, "square", 80), wt("s23", "off"), 0.1)          # light switch click
    tw = wt("s23", "waving")
    add(tone(hz(40), 2.4, "saw", 1.2), tw, 0.1)
    add(tone(hz(46), 2.4, "saw", 1.2), tw, 0.08)
    sneak(tw + 0.2)
    for j, m in enumerate([72, 76, 79, 84]):
        add(tone(hz(m), 0.6, "square", 6), TL["duration"] + 0.1 + j * 0.09, 0.05)

    with wave.open(os.path.join(HERE, "voice.wav")) as wf:
        vo = np.frombuffer(wf.readframes(wf.getnframes()), np.int16).astype(np.float64) / 32767
    voice = np.zeros(n)
    voice[:min(n, len(vo))] = vo[:min(n, len(vo))]
    mixd = (out * 0.8 + voice) * np.clip((DUR - np.arange(n) / SR) / 0.6, 0, 1)
    mixd /= max(1.0, np.abs(mixd).max() / 0.95)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes((np.stack([mixd, mixd], 1) * 32767).astype(np.int16).tobytes())


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--still":
        for ts in map(float, sys.argv[2:]):
            Image.frombytes("RGB", (W, H), frame(int(ts * FPS))).save(os.path.join(HERE, f"still_{ts:05.1f}.png"))
        return
    if len(sys.argv) > 1 and sys.argv[1] == "--audio":
        make_audio(os.path.join(HERE, "mix.wav"))
        return
    wav, tmp, mp4 = (os.path.join(HERE, x) for x in ("mix.wav", "tmp.mp4", "shadow_town.mp4"))
    make_audio(wav)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "28",
                           "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac",
                           "-b:a", "160k", "-shortest", "-movflags", "+faststart", tmp], stdin=subprocess.PIPE)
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
