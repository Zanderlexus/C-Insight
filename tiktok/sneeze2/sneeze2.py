"""In this town... Sneeze Swap  Episode 2  (1080x1920, 30 fps, voice + SFX, no background music)

Reuses the Episode 1 Sneeze Swap cast/helpers. Run:  python3 sneeze2.py  -> sneeze_swap_ep2.mp4
      python3 sneeze2.py --still 3 17  (test frames)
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
import ep1  # noqa: E402  (on sys.path via sz)
from ep1 import TOWN, bg, char, char_rot, head_geo, hz, part, push, tone  # noqa: E402
from town_video import F_ROUND, back_out, clamp, contact_shadow, font, number_tag, smooth  # noqa: E402
import town_video as tv  # noqa: E402

milo, bea, duke, goat, mustache = sz.milo, sz.bea, sz.duke, sz.goat, sz.mustache
tag, swap_tags, sneeze_burst, jolt, pepper_cloud, dim = (sz.tag, sz.swap_tags, sz.sneeze_burst, sz.jolt,
                                                         sz.pepper_cloud, sz.dim)
GRANDMA = sz.GRANDMA

W, H, FPS, GY = 1080, 1920, 30, 1390
TL = json.load(open(os.path.join(HERE, "timeline.json")))
SEG = {s["id"]: s for s in TL["segments"]}
END_CARD = 3.2
DUR = round(TL["duration"] + END_CARD, 2)
N = int(DUR * FPS)
LIBRARIAN = dict(skin=(198, 140, 100), shirt=(120, 90, 160), pants=(60, 50, 70), hair=(70, 45, 35), bun=True,
                 glasses=True)
SCARE = dict(skin=(235, 205, 130), shirt=(200, 60, 50), pants=(70, 90, 140), hair=(230, 190, 90))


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


SWAP_BACK = S("s19")


# ---------------------------------------------------------------- helpers
def kids(img, xm, xb, gy, s, v, mood_m="n", mood_b="n", face_m=0.0, face_b=0.0, arms_m=0.0, arms_b=0.0, tags=True,
         phase=None, hug=0.0):
    """Draw the two friends. Before the swap-back, Milo's mind is in Bea's body (and vice versa):
    xm = where the person *Milo* is, xb = where *Bea* is. Tags show who is inside."""
    swapped = v < SWAP_BACK + 0.4
    kw_m = dict(mood=mood_m, face=face_m, arms_up=arms_m, hug=hug)
    kw_b = dict(mood=mood_b, face=face_b, arms_up=arms_b, hug=hug)
    if phase is not None:
        kw_m["phase"], kw_b["phase"] = phase, phase + 1.5
    if swapped:
        bea(img, xm, gy, s, **kw_m)      # Milo inside Bea's body
        milo(img, xb, gy, s, **kw_b)     # Bea inside Milo's body
    else:
        milo(img, xm, gy, s, **kw_m)
        bea(img, xb, gy, s, **kw_b)
    if tags:
        ty = gy - 380 * s
        tag(img, "MILO", xm, ty, int(34 * s + 20), glow=(255, 140, 30))
        tag(img, "BEA", xb, ty, int(34 * s + 20), glow=(255, 90, 150))


def shout(sid, who):
    def sc(v):
        img = bg("town")
        t0 = S(sid)
        shake = math.sin(v * 70) * 12 if v - t0 < 0.9 else 0
        (milo if who == "milo_body" else bea)(img, 540 + shake, 1500, 2.7, mood="o", arms_up=1.0)
        k = clamp(1 - (v - t0) / 1.2)
        if k > 0:
            d = ImageDraw.Draw(img)
            for j in range(24):
                a = j / 24 * 2 * math.pi
                d.line([(540 + math.cos(a) * 520, 1000 + math.sin(a) * 520),
                        (540 + math.cos(a) * 900, 1000 + math.sin(a) * 900)], fill=(255, 240, 150, int(200 * k)),
                       width=10)
        if who == "milo_body":
            tag(img, "BEA", 540, 330, 90, glow=(255, 90, 150))
        return img
    return sc


def duke_goat(img, x, gy, s, face=-1, chew=0.0, angry=0.0):
    goat(img, x, gy, s, face=face, chew=chew)
    hx, hy = x + face * 100 * s, gy - 230 * s
    part(img, hx - 40 * s, hy - 70 * s, hx + 40 * s, hy - 50 * s, (30, 28, 32), s, 255, 4 * s)          # top hat
    part(img, hx - 26 * s, hy - 140 * s, hx + 26 * s, hy - 66 * s, (30, 28, 32), s, 255, 6 * s)
    ImageDraw.Draw(img).rectangle((hx - 26 * s, hy - 84 * s, hx + 26 * s, hy - 74 * s), fill=(160, 30, 40, 255))
    d = ImageDraw.Draw(img)
    my = hy + 26 * s
    for side in (-1, 1):
        d.polygon([(hx, my), (hx + side * 20 * s, my - 6 * s), (hx + side * 36 * s, my - 14 * s),
                   (hx + side * 32 * s, my + 2 * s), (hx + side * 16 * s, my + 8 * s)], fill=(40, 30, 30, 255))
    if angry > 0:
        for side in (-1, 1):
            d.line([(hx + side * 34 * s, hy - 24 * s), (hx + side * 6 * s, hy - 12 * s)], fill=(30, 26, 34, 255),
                   width=max(2, int(6 * s)))
    return hx, hy


def steam(img, x, y, v, s=1.0):
    d = ImageDraw.Draw(img)
    for k in range(4):
        u = (v * 1.5 + k / 4) % 1
        for side in (-1, 1):
            px, py = x + side * (40 + 30 * u) * s, y - u * 160 * s
            r = (14 + 26 * u) * s
            d.ellipse((px - r, py - r, px + r, py + r), fill=(245, 245, 250, int(200 * (1 - u))))


# ---------------------------------------------------------------- sets
_env = {}


def env(name):
    if name in _env:
        return _env[name].copy()
    if name == "library":
        img = sz.gradient((120, 80, 55), (85, 55, 40)) if hasattr(sz, "gradient") else ep1.gradient((120, 80, 55),
                                                                                                    (85, 55, 40))
        rng = np.random.default_rng(4)
        for row in range(5):
            y = 260 + row * 220
            part(img, 0, y + 180, W, y + 210, (90, 55, 35), 1.0, 255, 6)
            x = 20
            while x < W - 40:
                bw = rng.integers(36, 70)
                bh = rng.integers(120, 175)
                c = tuple(int(c) for c in rng.integers(60, 220, 3))
                part(img, x, y + 180 - bh, x + bw, y + 180, c, 1.0, 255, 6, depth=False)
                x += bw + 6
        ImageDraw.Draw(img).rectangle((0, 1390, W, H), fill=(150, 100, 70, 255))
        img = img.filter(ImageFilter.GaussianBlur(6))
    elif name == "garden":
        img = ep1.gradient((150, 210, 250), (230, 240, 210))
        d = ImageDraw.Draw(img)
        for k in range(6):
            part(img, -60 + k * 220, 900 - (k % 2) * 80, 140 + k * 220, 1180, (70, 150, 80), 1.0, 255, 60)
        part(img, 700, 520, 1000, 900, (250, 230, 220), 1.0, 255, 16)   # Grandma's house
        d.polygon([(680, 530), (850, 380), (1020, 530)], fill=(200, 80, 70, 255))
        d.rectangle((0, 1180, W, H), fill=(110, 180, 90, 255))
        img = img.filter(ImageFilter.GaussianBlur(6))
    elif name == "field":
        img = ep1.gradient((250, 180, 120), (250, 220, 170))
        d = ImageDraw.Draw(img)
        d.ellipse((380, 420, 700, 740), fill=(255, 230, 150, 255))
        d.rectangle((0, 1150, W, H), fill=(200, 170, 80, 255))
        for k in range(40):
            x = k * 28
            d.line([(x, 1150), (x + 10, 1100)], fill=(220, 190, 90, 255), width=6)
        img = img.filter(ImageFilter.GaussianBlur(5))
    elif name == "bedroom":
        img = ep1.gradient((40, 45, 90), (70, 60, 110))
        part(img, 0, 1450, W, H, (90, 70, 90), 1.0, 255, 4, depth=False)
        img = img.filter(ImageFilter.GaussianBlur(4))
    _env[name] = img
    return img.copy()


def flowers(img, v, y=1300, n=7, seed=2):
    rng = np.random.default_rng(seed)
    d = ImageDraw.Draw(img)
    for k in range(n):
        x = 80 + k * (920 / (n - 1))
        h = rng.uniform(140, 220)
        sway = math.sin(v * 2 + k) * 8
        d.line([(x, y), (x + sway, y - h)], fill=(60, 140, 60, 255), width=10)
        c = [(255, 90, 120), (255, 200, 60), (180, 120, 255), (255, 140, 60)][k % 4]
        for j in range(6):
            a = j / 6 * 2 * math.pi + v * 0.5
            px, py = x + sway + math.cos(a) * 30, y - h + math.sin(a) * 30
            d.ellipse((px - 22, py - 22, px + 22, py + 22), fill=c + (255,))
        d.ellipse((x + sway - 16, y - h - 16, x + sway + 16, y - h + 16), fill=(255, 230, 120, 255))


def mop(img, x, gy, s, wiggle=0.0, alive=False, v=0.0):
    d = ImageDraw.Draw(img)
    ang = math.radians(8 + wiggle * 10)
    tx, ty = x + math.sin(ang) * 420 * s, gy - 60 * s - math.cos(ang) * 420 * s
    d.line([(x, gy - 60 * s), (tx, ty)], fill=(170, 120, 70, 255), width=int(18 * s))
    for k in range(13):
        a = math.pi * (0.15 + 0.7 * k / 12)
        sw = math.sin(v * 10 + k) * 10 * s * (1 if alive else 0.2)
        d.line([(x, gy - 70 * s), (x + math.cos(a) * 90 * s + sw, gy + 4 * s)], fill=(200, 200, 210, 255),
               width=int(12 * s))
    part(img, x - 50 * s, gy - 90 * s, x + 50 * s, gy - 56 * s, (120, 140, 200), s, 255, 10 * s)
    if alive:
        for side in (-1, 1):
            d.ellipse((x + side * 22 * s - 12 * s, gy - 150 * s, x + side * 22 * s + 12 * s, gy - 122 * s),
                      fill=(255, 255, 255, 255))
            d.ellipse((x + side * 22 * s - 6 * s, gy - 144 * s, x + side * 22 * s + 6 * s, gy - 128 * s),
                      fill=(30, 26, 34, 255))


def barrel(img, x, y, s, angle=0.0):
    lay = Image.new("RGBA", (int(320 * s), int(380 * s)), (0, 0, 0, 0))
    part(lay, 20 * s, 20 * s, 300 * s, 360 * s, (160, 40, 35), s, 255, 40 * s)
    dl = ImageDraw.Draw(lay)
    for yy in (80, 300):
        dl.rectangle((20 * s, yy * s, 300 * s, (yy + 18) * s), fill=(70, 60, 60, 255))
    f = font(F_ROUND, int(58 * s))
    dl.text((160 * s - f.getlength("PEPPER") / 2, 160 * s), "PEPPER", font=f, fill=(255, 235, 200, 255))
    lay = lay.rotate(angle, expand=True, resample=Image.BILINEAR)
    img.alpha_composite(lay, dest=(int(x - lay.width / 2), int(y - lay.height / 2)))


def scarecrow(img, x, gy, s, frozen=0.0):
    part(img, x - 10 * s, gy - 300 * s, x + 10 * s, gy, (130, 90, 50), s, 255, 4 * s)
    part(img, x - 160 * s, gy - 250 * s, x + 160 * s, gy - 230 * s, (130, 90, 50), s, 255, 4 * s)
    char(img, x, gy - 40 * s, s, SCARE, mood="o" if frozen > 0.5 else "n", arms_up=0.0)
    hy0, cx, cy = head_geo(x, gy - 40 * s, s)
    d = ImageDraw.Draw(img)
    d.ellipse((cx - 110 * s, hy0 - 10 * s, cx + 110 * s, hy0 + 22 * s), fill=(220, 180, 80, 255))
    d.polygon([(cx - 55 * s, hy0 + 2 * s), (cx + 55 * s, hy0 + 2 * s), (cx + 30 * s, hy0 - 70 * s),
               (cx - 30 * s, hy0 - 70 * s)], fill=(210, 170, 70, 255))
    for k in range(5):
        d.line([(cx - 60 * s + k * 30 * s, hy0 + 90 * s), (cx - 66 * s + k * 30 * s, hy0 + 130 * s)],
               fill=(230, 200, 100, 255), width=max(2, int(6 * s)))


# ---------------------------------------------------------------- scenes
def sc_open(v):  # s1-s2
    img = bg("town")
    t_s = wt("s2", "sneezed")
    t_b = wt("s2", "bea")
    if v < t_s + 0.6:  # flashback: Milo in his own body sneezes next to Bea
        j = jolt(v, t_s)
        milo(img, 360, GY + 40 + j, 1.5, face=1, mood="o" if v > t_s - 0.4 else "n")
        bea(img, 720, GY + 40, 1.5, face=-1, mood="happy")
        hy0, cx, cy = head_geo(360, GY + 40 + j, 1.5, face=1)
        sneeze_burst(img, cx + 40, cy + 20, v, t_s, 1.0)
        swap_tags(img, v, t_s + 0.1, (360, 780), (720, 780), "MILO", "BEA", 46)
    else:
        kids(img, 360, 720, GY + 40, 1.5, v, mood_m="o", mood_b="o", face_m=1, face_b=-1)
        if v > t_b:
            tag(img, "?!", 540, 520, 120, glow=(255, 200, 60), sc=back_out((v - t_b) / 0.3))
    return push(img, 1.0 + 0.1 * smooth(v / 6), 540, 1100)


def sc_bodies(v):  # s3
    img = bg("town")
    t_p, t_h = wt("s3", "pigtails"), wt("s3", "hoodie")
    kids(img, 330, 770, 1560, 1.8, v, mood_m="sad" if v > t_p else "n", mood_b="happy" if v > t_h else "n",
         face_m=0.5, face_b=-0.5, arms_m=0.6 if v > t_p else 0, arms_b=0.0, hug=0.0)
    if v > t_h:
        tag(img, "✦", 770, 1100, 80, glow=(255, 140, 30), sc=back_out((v - t_h) / 0.3))
    return img


def sc_rule(v):  # s5
    img = bg("town")
    kids(img, 330, 750, GY + 60, 1.4, v, face_m=1, face_b=-1, mood_m="n", mood_b="n")
    t1, t2 = wt("s5", "together"), wt("s5", "same")
    if v > t1:
        tag(img, "TOGETHER", 540, 420, 110, col=(255, 222, 40), glow=(255, 140, 30), sc=back_out((v - t1) / 0.3))
    if v > t2:
        tag(img, "SAME TIME", 540, 580, 90, glow=(90, 200, 255), sc=back_out((v - t2) / 0.3))
    return img


def sc_feather(v):  # s6-s7
    img = bg("town")
    t_l, t_f = wt("s7", "laughed"), wt("s7", "fell")
    t_ft = wt("s7", "fountain")
    part(img, 760, 1080, 820, 1400, (200, 200, 210), 1.0, 255, 16)   # fountain (back)
    part(img, 560, 1380, 1020, 1430, (90, 170, 230), 1.0, 255, 20)
    # Milo (in Bea's body) tickles Bea (in Milo's body) with a feather
    bea(img, 250, GY + 80, 1.4, face=1, mood="happy", arms_up=0.4)
    tag(img, "MILO", 250, GY + 80 - 530, 66, glow=(255, 140, 30))
    fx, fy = 400 + math.sin(v * 9) * 25, 1020 + math.cos(v * 7) * 20
    d = ImageDraw.Draw(img)
    d.line([(fx - 60, fy + 50), (fx + 50, fy - 60)], fill=(240, 240, 250, 255), width=6)
    d.ellipse((fx - 30, fy - 75, fx + 70, fy - 5), fill=(250, 120, 160, 255))
    fall = smooth((v - t_f) / max(0.3, t_ft - t_f + 0.1)) if v > t_f else 0
    shake = math.sin(v * 40) * 8 if t_l < v < t_f else 0
    gy_f = (GY + 80) * (1 - fall) + 1250 * fall - 260 * math.sin(fall * math.pi)
    if fall < 1:
        char_rot(img, 640 + shake + 150 * fall, gy_f, 1.2 + 0.2 * (1 - fall), sz.MILO, -180 * fall, mood="happy")
    else:
        char_rot(img, 790, 1250, 1.2, sz.MILO, -180 + math.sin(v * 12) * 5, mood="o")
    if fall < 0.5:
        tag(img, "BEA", 640 + 150 * fall, GY + 80 - 530, 66, glow=(255, 90, 150))
        if v > t_l:
            for k in range(3):
                tag(img, "ha", 760 + k * 70, 860 - k * 60 - ((v * 2 + k * 0.3) % 1) * 40, 54, glow=(255, 220, 90))
    part(img, 560, 1410, 1020, 1650, (150, 165, 190), 1.0, 255, 30)   # basin front
    if v > t_ft:
        k = (v - t_ft) / 0.9
        if k < 1:
            for j in range(18):
                a = math.pi + j / 17 * math.pi
                r = 60 + 380 * k
                px, py = 790 + math.cos(a) * r, 1410 + math.sin(a) * r * 0.9 + 600 * k * k
                d.ellipse((px - 14, py - 14, px + 14, py + 14), fill=(120, 200, 255, int(255 * (1 - k))))
    if v > wt("s7", "no"):
        tag(img, "NO SNEEZE", 540, 430, 100, col=(255, 255, 255), glow=(255, 60, 60), sc=back_out((v - wt("s7", "no")) / 0.3))
    return img


def sc_library(v):  # s8-s9
    img = env("library")
    t_d = wt("s8", "dustiest")
    t_s = wt("s9", "sneezed")
    t_m = wt("s9", "mop")
    t_sh = wt("s9", "shh")
    swapped = v > t_m + 0.2
    j = jolt(v, t_s)
    lib_x = 330
    if not swapped:
        char(img, lib_x, 1560 + j, 1.6, LIBRARIAN, face=1, mood="o" if v > t_s - 0.4 else "n")
    else:
        char_rot(img, lib_x, 1560, 1.6, LIBRARIAN, -8, mood="n", face=1)        # stiff like a mop
    mop(img, 720, 1560, 1.4, wiggle=math.sin(v * 6) if swapped else 0, alive=swapped, v=v)
    part(img, 470, 1080, 640, 1130, (120, 70, 50), 1.0, 255, 10)                 # dusty book
    if v > t_d - 0.2:
        rng = np.random.default_rng(6)
        d = ImageDraw.Draw(img)
        for k in range(40):
            u = ((v - t_d) * 0.6 + rng.uniform(0, 1)) % 1
            x = 555 + rng.normal(0, 90) * u
            y = 1060 - u * 300
            d.ellipse((x - 10, y - 10, x + 10, y + 10), fill=(200, 190, 170, int(180 * (1 - u))))
    hy0, cx, cy = head_geo(lib_x, 1560 + j, 1.6, face=1)
    sneeze_burst(img, cx + 40, cy + 20, v, t_s, 1.0)
    if v > t_m - 0.3:
        swap_tags(img, v, t_m - 0.2, (lib_x, 880), (720, 880), "LIBRARIAN", "MOP", 40)
    if v > t_sh:
        tag(img, "shh!", 830, 1000, 110, glow=(120, 200, 255), sc=back_out((v - t_sh) / 0.3))
    return img


def sc_garden(v):  # s10-s11
    img = env("garden")
    t_b = wt("s11", "bee")
    t_n = wt("s11", "nose")
    t_c = wt("s11", "complicated")
    sniff = 0.5 + 0.5 * math.sin(v * 8)
    kids(img, 380, 720, 1560, 1.6, v, face_m=0.3, face_b=-0.3, mood_m="o" if v > t_n else "happy",
         mood_b="happy" if v < t_c else "o")
    flowers(img, v, 1560, 7)
    hy0, cx, cy = head_geo(380, 1560, 1.6, face=0.3)
    if v > t_b - 0.6:  # the bee flies into the nose
        k = smooth((v - t_b + 0.6) / (t_n - t_b + 0.7))
        bx = 900 + (cx - 900) * k + math.sin(v * 25) * 20 * (1 - k)
        by = 700 + (cy + 14 - 700) * k + math.cos(v * 30) * 20 * (1 - k)
        if k < 0.98:
            d = ImageDraw.Draw(img)
            d.ellipse((bx - 30, by - 18, bx + 30, by + 18), fill=(255, 210, 40, 255))
            for xs in (-10, 6):
                d.rectangle((bx + xs, by - 18, bx + xs + 8, by + 18), fill=(30, 26, 30, 255))
            d.ellipse((bx - 20, by - 50, bx + 10, by - 14), fill=(220, 240, 255, 200))
        else:
            tag(img, "!!", cx + 120, hy0 - 40, 100, glow=(255, 60, 60))
    if v > t_c:
        tag(img, "?", 540, 640, 120, glow=(255, 200, 60), sc=back_out((v - t_c) / 0.3))
    if v < t_b - 0.3:
        tag(img, "*sniff*", 540, 640, 70, glow=(255, 150, 200), a=sniff)
    return img


def sc_clop(v):  # s12 – empty dusk street, hoof steps
    img = bg("town_dusk")
    img = dim(img, 0.8, (1.0, 0.85, 1.05))
    steps = [wt("s12", "clip", 0), wt("s12", "clop", 0), wt("s12", "clip", 1), wt("s12", "clop", 1)]
    d = ImageDraw.Draw(img)
    for i, t0 in enumerate(steps):
        if v > t0:
            x = 900 - i * 170
            d.ellipse((x - 34, 1560, x + 34, 1600), fill=(60, 50, 60, 255))
            k = clamp((v - t0) / 0.6)
            for j in range(6):
                a = math.pi + j / 5 * math.pi
                d.ellipse((x + math.cos(a) * 80 * k - 14, 1570 + math.sin(a) * 40 * k - 14,
                           x + math.cos(a) * 80 * k + 14, 1570 + math.sin(a) * 40 * k + 14),
                          fill=(220, 200, 180, int(200 * (1 - k))))
    if v > steps[-1] + 0.2:  # long shadow creeps in
        k = smooth((v - steps[-1] - 0.2) / 0.8)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        goat(lay, 1250 - 250 * k, 1500, 1.4, face=-1)
        arr = np.asarray(lay).copy()
        arr[..., :3] = 20
        img.alpha_composite(Image.fromarray(arr))
    return img


def sc_goat(v):  # s13 – low angle reveal
    img = bg("town_dusk")
    t_f = wt("s13", "furious")
    hx, hy = duke_goat(img, 560, 1700, 2.2, face=-1, chew=0, angry=1.0 if v > wt("s13", "duke") else 0.0)
    if v > t_f:
        steam(img, hx, hy - 150, v, 1.5)
    tag(img, "DUKE", 560, 520, 90, glow=(255, 60, 60), sc=back_out((v - wt("s13", "duke")) / 0.3))
    img = dim(img, 0.88, (1.0, 0.88, 1.08))
    return push(img, 1.1, 540, 1500 - 400 * smooth((v - S("s13")) / 2.5))


def sc_goat_line(v):  # s14
    img = bg("town_dusk")
    hx, hy = duke_goat(img, 620, 1900, 3.0, face=-1, chew=math.sin(v * 14) * 0.5, angry=1.0)
    steam(img, hx, hy - 220, v, 2.0)
    return dim(img, 0.85, (1.0, 0.85, 1.1))


def sc_barrel(v):  # s15
    img = bg("town")
    t_k = wt("s15", "kicked")
    tip = smooth((v - t_k) / 0.5)
    duke_goat(img, 300, GY + 80, 1.1, face=1, angry=1.0)
    barrel(img, 680 + 80 * tip, 1260 + 80 * tip, 1.0, angle=-90 * tip)
    if tip > 0.5:
        k = smooth((v - t_k - 0.3) / 1.6)
        d = ImageDraw.Draw(img)
        rng = np.random.default_rng(9)
        for j in range(160):
            x = 800 + rng.uniform(0, 1) * 500 * k + rng.normal(0, 20)
            y = 1340 + rng.normal(0, 25) - rng.uniform(0, 1) * 200 * k
            r = rng.uniform(4, 10)
            d.ellipse((x - r, y - r, x + r, y + r), fill=(150, 60, 40, 230))
    return img


def sc_wind(v):  # s16
    img = bg("town")
    t_w = wt("s16", "wind")
    k = smooth((v - t_w) / 2.4)
    kids(img, 330, 750, GY + 220, 1.5, v, face_m=1, face_b=-1, mood_m="o", mood_b="o", tags=True)
    pepper_cloud(img, 540, 700 + 300 * k, 0.4 + 0.9 * k, 1.2, seed=11)
    d = ImageDraw.Draw(img)
    for j in range(8):  # wind lines
        u = (v * 1.3 + j / 8) % 1
        y = 400 + j * 90
        x = -200 + u * 1500
        d.arc((x - 150, y - 40, x + 150, y + 40), 200, 340, fill=(255, 255, 255, int(160 * math.sin(u * math.pi))),
              width=8)
    return img


def sc_run(v):  # s17
    img = bg("town")
    t_r = wt("s17", "ran")
    k = smooth((v - t_r + 0.2) / 2.0)
    x0 = 220 + 480 * k
    kids(img, x0, x0 + 230, GY + 80, 1.3, v, face_m=1, face_b=1, mood_m="o", mood_b="o", hug=0.4,
         phase=v * 12 if v > t_r - 0.2 else None)
    pepper_cloud(img, 950, 1100, 1.0, 0.9, seed=12)
    if v > t_r:
        img = dim(img, 1.0 - 0.15 * k)
    return img


def sc_count(v):  # s18
    img = bg("town")
    img = Image.alpha_composite(img, Image.new("RGBA", (W, H), (150, 70, 50, 90)))
    kids(img, 330, 750, 1640, 2.0, v, face_m=1, face_b=-1, mood_m="o", mood_b="o")
    for word, num in (("three", "3"), ("two", "2"), ("one", "1")):
        t0 = wt("s18", word)
        if t0 <= v < t0 + 0.9:
            tag(img, num, 540, 520, 300, col=(255, 222, 40), glow=(255, 100, 30), sc=back_out((v - t0) / 0.25),
                a=1 - clamp((v - t0 - 0.6) / 0.3))
    pepper_cloud(img, 540, 900, 1.0, 1.4, seed=13)
    return push(img, 1.0 + 0.15 * smooth((v - S("s18")) / 2.5), 540, 1000)


def sc_achoo(v):  # s19
    img = bg("town")
    t_a = S("s19")
    j = jolt(v, t_a, 40)
    kids(img, 330, 750, 1640 + j, 2.0, v, face_m=1, face_b=-1, mood_m="o", mood_b="o", tags=False)
    for x, f in ((330, 1), (750, -1)):
        hy0, cx, cy = head_geo(x, 1640 + j, 2.0, face=f)
        sneeze_burst(img, cx, cy + 20, v, t_a, 1.2)
    swap_tags(img, v, t_a + 0.15, (330, 860), (750, 860), "MILO", "BEA", 60)
    flash = clamp(1 - (v - t_a) / 0.25) if v > t_a else 0
    if flash > 0:
        img = Image.blend(img, Image.new("RGBA", (W, H), (255, 255, 255, 255)), flash * 0.5)
    return img


def sc_back(v):  # s20
    img = bg("town")
    t_g = wt("s20", "goat")
    t_p = wt("s20", "pepper")
    kids(img, 260, 520, GY + 60, 1.3, v, face_m=0, face_b=0, mood_m="happy", mood_b="happy",
         arms_m=0.8 if v < t_p else 0.2, arms_b=0.8 if v < t_p else 0.2)
    hx, hy = duke_goat(img, 880, GY + 60, 1.0, face=-1, angry=1.0)
    if v > t_p - 0.2:
        k = smooth((v - t_p + 0.2) / max(0.4, t_g - t_p + 0.4))
        d = ImageDraw.Draw(img)
        rng = np.random.default_rng(14)
        for j in range(70):
            u = rng.uniform(0, 1)
            x = 100 + (hx - 100) * k * u + rng.normal(0, 20)
            y = 700 + (hy - 700) * k * u + rng.normal(0, 30)
            r = rng.uniform(4, 10)
            d.ellipse((x - r, y - r, x + r, y + r), fill=(150, 60, 40, 220))
    return img


def sc_scarecrow(v):  # s21
    img = env("field")
    t_s = wt("s21", "sneezed")
    t_sc = wt("s21", "scarecrow")
    t_m = wt("s21", "move")
    j = jolt(v, t_s)
    swapped = v > t_sc + 0.3
    scarecrow(img, 760, 1600, 1.3, frozen=1.0 if swapped else 0.0)
    hx, hy = duke_goat(img, 330, 1600 + j, 1.2, face=1, angry=0.0 if swapped else 1.0,
                       chew=math.sin(v * 10) if swapped else 0)
    sneeze_burst(img, hx + 40, hy + 20, v, t_s, 0.9)
    if v > t_s + 0.1:
        swap_tags(img, v, t_s + 0.3, (330, 1050), (760, 930), "DUKE", "SCARECROW", 40)
    if v > t_m:
        tag(img, "...", 760, 760, 110, glow=(255, 60, 60), sc=back_out((v - t_m) / 0.3))
    return img


def sc_mirror(v):  # s23
    img = env("bedroom")
    part(img, 520, 520, 980, 1460, (200, 170, 110), 1.0, 255, 20)       # mirror frame
    part(img, 550, 550, 950, 1430, (170, 200, 230), 1.0, 255, 14, depth=False)
    bea(img, 330, 1650, 1.6, face=1, mood="happy")
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bea(lay, 750, 1460, 1.3, face=-1, mood="happy")
    lay = Image.fromarray((np.asarray(lay) * np.array([1, 1, 1, 0.75])).astype(np.uint8))
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rectangle((550, 550, 950, 1430), fill=255)
    img.paste(Image.alpha_composite(img.crop((0, 0, W, H)), lay), (0, 0), mask)
    return push(img, 1.0 + 0.1 * smooth((v - S("s23")) / 3), 650, 1100)


def sc_mustache(v):  # s24 – cliffhanger close-up on the reflection
    img = env("bedroom")
    part(img, 60, 200, 1020, 1700, (200, 170, 110), 1.0, 255, 30)
    part(img, 110, 250, 970, 1650, (170, 200, 230), 1.0, 255, 20, depth=False)
    t_m = wt("s24", "mustache")
    bea(img, 540, 1900, 3.2, mood="o" if v > t_m else "n")
    if v > t_m - 0.1:
        k = back_out((v - t_m + 0.1) / 0.3)
        if k > 0.05:
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            mustache(lay, 540, 1900, 3.2)
            lay = lay.resize((int(W * k), int(H * k)))
            hy0, cx, cy = head_geo(540, 1900, 3.2)
            img.alpha_composite(lay, dest=(int(cx - cx * k), int(cy + 18 * 3.2 - (cy + 18 * 3.2) * k)))
        flash = clamp(1 - (v - t_m) / 0.3)
        if flash > 0:
            img = Image.blend(img, Image.new("RGBA", (W, H), (255, 255, 255, 255)), flash * 0.4)
    return push(img, 1.0 + 0.12 * smooth((v - S("s24")) / 2), 540, 900)


def sc_endcard(v):
    img = ep1.bg("dark")
    t0 = TL["duration"]
    milo(img, 380, 1650, 1.25, mood="happy", arms_up=0.5 + 0.5 * math.sin(v * 6))
    bea(img, 700, 1650, 1.15, mood="o", arms_up=0.5 + 0.5 * math.sin(v * 6 + 1))
    mustache(img, 700, 1650, 1.15)
    number_tag(img, "Follow", 540, 520, 150, color=(255, 255, 255), glow=(255, 80, 80), scale=back_out((v - t0) / 0.45))
    number_tag(img, "for Episode 3", 540, 700, 110, color=(255, 222, 50), glow=(255, 140, 30),
               scale=back_out((v - t0 - 0.2) / 0.45))
    return img


SCENES = [
    (0.0, sc_open, "day"), (S("s3") - 0.1, sc_bodies, "pop"), (S("s4") - 0.05, shout("s4", "milo_body"), "pop"),
    (S("s5") - 0.1, sc_rule, "day"), (S("s6") - 0.1, sc_feather, "day"), (S("s8") - 0.1, sc_library, "warm"),
    (S("s10") - 0.1, sc_garden, "day"), (S("s12") - 0.1, sc_clop, "villain"), (S("s13") - 0.1, sc_goat, "villain"),
    (S("s14") - 0.1, sc_goat_line, "villain"), (S("s15") - 0.1, sc_barrel, "villain"), (S("s16") - 0.1, sc_wind, "day"),
    (S("s17") - 0.1, sc_run, "day"), (S("s18") - 0.1, sc_count, "pop"), (S("s19") - 0.1, sc_achoo, "pop"),
    (S("s20") - 0.1, sc_back, "day"), (S("s21") - 0.1, sc_scarecrow, "warm"), (S("s22") - 0.05, shout("s22", "bea"), "pop"),
    (S("s23") - 0.1, sc_mirror, "night"), (S("s24") - 0.05, sc_mustache, "night"), (TL["duration"], sc_endcard, "pop"),
]

WORDS = [(w, st, en, seg["catch"]) for seg in TL["segments"] for w, st, en in seg["words"]]
sz.WORDS = WORDS          # reuse Episode 1's caption renderer with this episode's words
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

    def achoo(t0, g=0.25):
        ln = int(0.35 * SR)
        add(noise(0.35, 30) * np.linspace(0, 1, ln) ** 2, t0 - 0.38, g * 0.25)
        ln = int(0.4 * SR)
        tt = np.arange(ln) / SR
        add(noise(0.4, 4) * np.exp(-tt * 9) * np.clip(tt / 0.006, 0, 1)
            + np.sin(2 * np.pi * (260 * np.exp(-tt * 6) + 120) * tt) * np.exp(-tt * 12) * 0.6, t0, g)

    def swap_sfx(t0, g=0.06):
        ln = int(0.7 * SR)
        tt = np.arange(ln) / SR
        f = 400 + 1400 * (tt / tt[-1]) ** 2
        add(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.linspace(0, np.pi, ln)), t0, g)
        for j in range(4):
            bell(t0 + 0.12 * j, 1568 * 2 ** (j * 3 / 12), g * 0.7)

    def clop(t0, g=0.15):
        tt = np.arange(int(0.12 * SR)) / SR
        add((np.sin(2 * np.pi * 900 * tt) + noise(0.12, 2)[:len(tt)] * 0.5) * np.exp(-tt * 60), t0, g)
        add(np.sin(2 * np.pi * 180 * tt) * np.exp(-tt * 30), t0, g)

    for st, _, _ in SCENES[1:]:
        whoosh(st)
    achoo(wt("s2", "sneezed"))
    swap_sfx(wt("s2", "sneezed") + 0.1)
    for sid in ("s4", "s22"):
        thud(S(sid), 0.2)
    bell(wt("s5", "together"), 1318, 0.05)
    bell(wt("s5", "same"), 1568, 0.05)
    for k in range(6):                                                   # feather tickle sparkles
        add(tone(hz(88 + (k % 3) * 2), 0.1, "sine", 20), S("s6") + 0.6 + k * 0.12, 0.03)
    tf = wt("s7", "fountain")
    ln = int(0.8 * SR)
    add(noise(0.8, 6) * np.exp(-np.arange(ln) / SR * 4), tf, 0.25)       # splash
    add(tone(hz(50), 0.5, "square", 4), wt("s7", "no"), 0.04)            # wah
    add(noise(1.2, 40) * np.sin(np.linspace(0, np.pi, int(1.2 * SR))), wt("s8", "dustiest"), 0.05)
    achoo(wt("s9", "sneezed"))
    swap_sfx(wt("s9", "mop") - 0.2)
    ln = int(0.6 * SR)                                                   # shh
    add(np.diff(noise(0.6), prepend=0) * np.sin(np.linspace(0, np.pi, ln)) * 0.4, wt("s9", "shh"), 0.08)
    tb = wt("s11", "bee") - 0.6                                          # bee buzz
    ln = int((wt("s11", "nose") - tb + 0.2) * SR)
    tt = np.arange(ln) / SR
    add((2 * ((220 * tt + 0.02 * np.sin(tt * 40)) % 1) - 1) * np.sin(np.linspace(0, np.pi, ln)) * 0.3, tb, 0.06)
    thud(wt("s11", "nose"), 0.15)
    for word, nth in (("clip", 0), ("clop", 0), ("clip", 1), ("clop", 1)):
        clop(wt("s12", word, nth))
    add(tone(hz(45), 1.4, "saw", 2.5), wt("s13", "goat"), 0.08)        # sting
    add(tone(hz(51), 1.4, "saw", 2.5), wt("s13", "goat"), 0.08)
    add(tone(hz(44), 1.6, "saw", 2.0), wt("s14", "nobody"), 0.07)
    tk = wt("s15", "kicked")
    thud(tk, 0.5)
    add(noise(1.2, 20) * np.exp(-np.arange(int(1.2 * SR)) / SR * 2), tk + 0.3, 0.06)
    tw = wt("s16", "wind")
    ln = int(3.0 * SR)
    add(noise(3.0, 80) * 6 * np.sin(np.linspace(0, np.pi, ln)), tw - 0.3, 0.06)
    for word in ("three", "two", "one"):
        add(tone(880 if word != "one" else 1320, 0.15, "square", 8), wt("s18", word), 0.05)
    t_a = S("s19")
    achoo(t_a, 0.35)
    achoo(t_a + 0.02, 0.3)
    swap_sfx(t_a + 0.15, 0.08)
    for j in range(4):
        bell(wt("s20", "me") + j * 0.07, 1046 * 2 ** (j * 4 / 12), 0.05)
    whoosh(wt("s20", "pepper"), 0.08)
    achoo(wt("s21", "sneezed"), 0.25)
    swap_sfx(wt("s21", "sneezed") + 0.3)
    tb = wt("s21", "move") + 0.4                                          # goat "meh"
    tt = np.arange(int(0.6 * SR)) / SR
    add(np.sign(np.sin(2 * np.pi * (330 + 40 * np.sin(tt * 45)) * tt)) * 0.4 * np.exp(-tt * 3) * np.clip(tt / 0.02, 0, 1),
        tb, 0.03)
    tm = wt("s24", "mustache")
    add(tone(hz(40), 2.0, "saw", 1.5), tm, 0.1)
    add(tone(hz(46), 2.0, "saw", 1.5), tm, 0.08)
    thud(tm, 0.3)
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
    wav, tmp, mp4 = (os.path.join(HERE, x) for x in ("mix.wav", "tmp.mp4", "sneeze_swap_ep2.mp4"))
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
