"""In this town... Sneeze Swap  (1080x1920, 30 fps, voice + SFX, no background music)

Original cast (Milo, Bea, Duke Pepper, the Mayor) on the shared blocky renderer from episode1/ep2.
Run:  python3 sneeze.py              -> sneeze_swap.mp4
      python3 sneeze.py --still 3 17 (test frames)
"""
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
sys.path.insert(0, os.path.join(HERE, "..", "episode1"))
import ep1  # noqa: E402
from ep1 import GRANDPA, TEACHER, TOWN, bg, char, char_rot, crowd, gradient, head_geo, hz, part, push, tone  # noqa: E402
from town_video import F_ROUND, back_out, clamp, contact_shadow, font, mix, number_tag, smooth  # noqa: E402
import town_video as tv  # noqa: E402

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
MILO = dict(skin=(241, 194, 150), shirt=(245, 130, 40), pants=(50, 60, 90), hair=(60, 40, 30))
BEA = dict(skin=(198, 140, 100), shirt=(150, 110, 230), pants=(60, 60, 110), hair=(35, 25, 20))
DUKE = dict(skin=(235, 200, 175), shirt=(170, 30, 40), pants=(40, 20, 25), hair=(40, 30, 30), tie=(30, 30, 30),
            tophat=(30, 28, 32))
MAYOR = dict(skin=(240, 205, 175), shirt=(40, 80, 160), pants=(35, 45, 80), hair=(225, 225, 230), tie=(240, 200, 60))
MAIL = dict(skin=(160, 110, 80), shirt=(70, 120, 200), pants=(40, 55, 100), hair=(30, 25, 20), cap=(40, 70, 150))
BABY = dict(skin=(250, 215, 180), shirt=(170, 220, 250), pants=(250, 250, 250), hair=(240, 200, 120))
BABY_MAIL = dict(BABY, cap=(40, 70, 150))
GRANDMA = dict(skin=(240, 205, 175), shirt=(240, 150, 180), pants=(120, 90, 120), hair=(232, 232, 236), bun=True,
               glasses=True)


def milo(img, x, gy, s, **kw):
    """Milo: orange hoodie (hood behind the head + drawstrings)."""
    hy0, cx, cy = head_geo(x, gy, s)
    top = gy - 96 * s - 104 * s
    part(img, x - 62 * s, top - 40 * s, x + 62 * s, top + 22 * s, (225, 110, 30), s, 255, 24 * s)
    out = char(img, x, gy, s, MILO, **kw)
    d = ImageDraw.Draw(img)
    for side in (-1, 1):
        d.line([(x + side * 12 * s, top + 6 * s), (x + side * 14 * s, top + 52 * s)], fill=(250, 245, 235, 255),
               width=max(2, int(4 * s)))
    return out


def bea(img, x, gy, s, **kw):
    """Bea: pigtails + huge round glasses."""
    hy0, cx, cy = head_geo(x, gy, s, face=kw.get("face", 0.0))
    for side in (-1, 1):
        px = x + side * 66 * s
        ImageDraw.Draw(img).ellipse((px - 26 * s, hy0 + 10 * s, px + 26 * s, hy0 + 70 * s), fill=BEA["hair"] + (255,))
        part(img, x + side * 52 * s - 9 * s, hy0 + 18 * s, x + side * 52 * s + 9 * s, hy0 + 34 * s, (255, 90, 150),
             s, 255, 6 * s, depth=False)
    out = char(img, x, gy, s, BEA, **kw)
    d = ImageDraw.Draw(img)
    ex = kw.get("face", 0.0) * 10 * s
    gy_ = hy0 + 104 * s * 0.56
    for side in (-1, 1):
        gx = x + side * 23 * s + ex
        d.ellipse((gx - 24 * s, gy_ - 24 * s, gx + 24 * s, gy_ + 22 * s), outline=(255, 90, 150, 255),
                  width=max(3, int(6 * s)))
        d.ellipse((gx - 18 * s, gy_ - 18 * s, gx - 6 * s, gy_ - 8 * s), fill=(255, 255, 255, 120))
    d.line([(x - 2 * s + ex, gy_ - 4 * s), (x + 2 * s + ex, gy_ - 4 * s)], fill=(255, 90, 150, 255), width=max(2, int(5 * s)))
    return out


def mustache(img, x, gy, s, face=0.0, col=(40, 30, 30)):
    hy0, cx, cy = head_geo(x, gy, s, face=face)
    d = ImageDraw.Draw(img)
    my = cy + 18 * s
    for side in (-1, 1):
        pts = [(cx, my), (cx + side * 22 * s, my - 6 * s), (cx + side * 40 * s, my - 16 * s),
               (cx + side * 36 * s, my + 2 * s), (cx + side * 18 * s, my + 8 * s)]
        d.polygon(pts, fill=col + (255,))


def duke(img, x, gy, s, **kw):
    out = char(img, x, gy, s, DUKE, **kw)
    mustache(img, x, gy, s, kw.get("face", 0.0))
    return out


def beard(img, x, gy, s, face=0.0, col=(240, 240, 245)):
    hy0, cx, cy = head_geo(x, gy, s, face=face)
    d = ImageDraw.Draw(img)
    d.chord((cx - 50 * s, cy + 2 * s, cx + 50 * s, cy + 110 * s), 0, 180, fill=col + (255,))
    d.ellipse((cx - 50 * s, cy + 2 * s, cx + 50 * s, cy + 70 * s), fill=col + (255,))
    d.chord((cx - 14 * s, cy + 20 * s, cx + 14 * s, cy + 40 * s), 0, 180, fill=(120, 30, 40, 255))


def sash(img, x, gy, s):
    top = gy - 96 * s - 104 * s
    ImageDraw.Draw(img).line([(x - 46 * s, top + 8 * s), (x + 46 * s, top + 96 * s)], fill=(250, 210, 60, 255),
                             width=int(18 * s))


def cuffs(img, x, gy, s):
    """Handcuffed arms: both hands meet in front of the belly."""
    top = gy - 96 * s - 104 * s
    d = ImageDraw.Draw(img)
    for side in (-1, 1):
        d.ellipse((x + side * 16 * s - 14 * s, top + 70 * s, x + side * 16 * s + 14 * s, top + 98 * s),
                  outline=(200, 205, 215, 255), width=max(3, int(6 * s)))
    d.line([(x - 4 * s, top + 84 * s), (x + 4 * s, top + 84 * s)], fill=(200, 205, 215, 255), width=max(2, int(5 * s)))


def cat(img, x, gy, s, swipe=0.0, label_face=1):
    """Blocky orange cat sitting, facing right."""
    contact_shadow(img, x, gy, s * 0.8)
    o = (245, 160, 60)
    part(img, x - 70 * s, gy - 110 * s, x + 50 * s, gy, o, s, 255, 30 * s)               # body
    d = ImageDraw.Draw(img)
    tail = [(x - 70 * s + math.cos(a) * 40 * s, gy - 30 * s - math.sin(a) * 70 * s) for a in np.linspace(0, 2.4, 10)]
    d.line(tail, fill=o + (255,), width=int(18 * s), joint="curve")
    hx, hy = x + 30 * s, gy - 170 * s
    for side in (-1, 1):
        ex = hx + side * 30 * s
        d.polygon([(ex - 22 * s, hy - 30 * s), (ex + 22 * s, hy - 30 * s), (ex + side * 14 * s, hy - 74 * s)],
                  fill=o + (255,))
    part(img, hx - 55 * s, hy - 45 * s, hx + 55 * s, hy + 50 * s, o, s, 255, 30 * s)
    for side in (-1, 1):
        ex = hx + side * 22 * s + 6 * s
        d.ellipse((ex - 10 * s, hy - 10 * s, ex + 10 * s, hy + 12 * s), fill=(40, 160, 80, 255))
        d.ellipse((ex - 3 * s, hy - 8 * s, ex + 3 * s, hy + 10 * s), fill=(20, 20, 20, 255))
    d.polygon([(hx + 1 * s, hy + 18 * s), (hx + 13 * s, hy + 18 * s), (hx + 7 * s, hy + 26 * s)], fill=(240, 110, 130, 255))
    for side in (-1, 1):
        for k in (-1, 1):
            d.line([(hx + 7 * s + side * 16 * s, hy + 24 * s), (hx + 7 * s + side * 50 * s, hy + 24 * s + k * 8 * s)],
                   fill=(255, 255, 255, 200), width=max(1, int(2 * s)))
    pa = -0.5 + swipe * 1.4                                                               # paw
    px, py = x + 40 * s + math.cos(pa) * 50 * s, gy - 70 * s + math.sin(pa) * 50 * s
    d.line([(x + 30 * s, gy - 70 * s), (px, py)], fill=o + (255,), width=int(22 * s))


def goat(img, x, gy, s, face=-1, chew=0.0):
    """Blocky white goat with horns and a little beard, facing left."""
    contact_shadow(img, x, gy, s)
    wc = (238, 236, 228)
    d = ImageDraw.Draw(img)
    for k in (-60, -20, 30, 70):
        part(img, x + k * s - 10 * s, gy - 90 * s, x + k * s + 10 * s, gy, (200, 196, 186), s, 255, 6 * s)
    part(img, x - 90 * s, gy - 200 * s, x + 90 * s, gy - 80 * s, wc, s, 255, 40 * s)
    hx, hy = x + face * 100 * s, gy - 230 * s
    for side in (-1, 1):
        d.arc((hx + side * 18 * s - 30 * s, hy - 90 * s, hx + side * 18 * s + 30 * s, hy - 10 * s), 180, 300 if side < 0 else 360,
              fill=(150, 130, 100, 255), width=int(12 * s))
    part(img, hx - 45 * s, hy - 45 * s, hx + 45 * s, hy + 55 * s, wc, s, 255, 26 * s)
    for side in (-1, 1):
        d.ellipse((hx + side * 20 * s - 9 * s, hy - 10 * s, hx + side * 20 * s + 9 * s, hy + 6 * s), fill=(30, 26, 34, 255))
    my = hy + 40 * s + chew * 5 * s
    d.polygon([(hx - 14 * s, my), (hx + 14 * s, my), (hx, my + 50 * s)], fill=(220, 215, 205, 255))
    d.line([(hx - 12 * s, hy + 34 * s), (hx + 12 * s, hy + 34 * s)], fill=(60, 50, 50, 255), width=max(2, int(4 * s)))


# ---------------------------------------------------------------- effects
def tag(img, text, x, y, size=46, col=(255, 255, 255), glow=(90, 200, 255), a=1.0, sc=1.0):
    number_tag(img, text, x, y, size, color=col, glow=glow, alpha=a, scale=sc)


def swap_tags(img, v, t0, a, b, la, lb, size=46, dur=0.8):
    """Name tags float above two characters and trade places along an arc at t0 (the 'souls' swap)."""
    k = smooth((v - t0) / dur)
    size = int(size * 1.35)
    for (p0, p1, txt, g) in ((a, b, la, (255, 120, 90)), (b, a, lb, (90, 200, 255))):
        x = p0[0] + (p1[0] - p0[0]) * k
        y = p0[1] + (p1[1] - p0[1]) * k - math.sin(k * math.pi) * 220
        tag(img, txt, x, y, size, glow=g)
    if 0 < v - t0 < dur + 0.3:
        d = ImageDraw.Draw(img)
        rng = np.random.default_rng(int(t0 * 10))
        for j in range(26):
            u = rng.uniform(0, 1)
            x = a[0] + (b[0] - a[0]) * u + rng.normal(0, 40)
            y = a[1] + (b[1] - a[1]) * u - math.sin(u * math.pi) * 220 + rng.normal(0, 40)
            r = rng.uniform(4, 10) * (1 - clamp((v - t0) / (dur + 0.3)))
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 250, 200, 230))


def sneeze_burst(img, cx, cy, v, t0, s=1.0):
    if t0 - 0.05 < v < t0 + 0.6:
        k = (v - t0 + 0.05) / 0.65
        d = ImageDraw.Draw(img)
        for j in range(16):
            a = j / 16 * 2 * math.pi
            r0, r1 = (120 + 300 * k) * s, (180 + 380 * k) * s
            d.line([(cx + math.cos(a) * r0, cy + math.sin(a) * r0), (cx + math.cos(a) * r1, cy + math.sin(a) * r1)],
                   fill=(255, 255, 255, int(220 * (1 - k))), width=max(3, int(10 * s)))
        rng = np.random.default_rng(int(t0 * 100))
        for j in range(30):
            a = rng.uniform(-0.6, 0.6)
            r = (60 + 500 * k * rng.uniform(0.5, 1.2)) * s
            x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
            rr = rng.uniform(3, 8) * s
            d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=(220, 240, 255, int(200 * (1 - k))))


def jolt(v, t0, amt=24):
    return amt * math.sin(clamp((v - t0) / 0.3) * math.pi) if v > t0 else 0.0


def pepper_cloud(img, cx, cy, k, spread=1.0, seed=1):
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(seed)
    for j in range(140):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(0, 1) ** 0.5 * 600 * spread * k
        x, y = cx + math.cos(a) * r, cy + math.sin(a) * r * 0.7
        rr = rng.uniform(5, 16)
        d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=(150, 60, 40, int(210 * clamp(1.6 - k))))


def dim(img, f, tint=(1, 1, 1)):
    arr = np.asarray(img).astype(np.float32)
    arr[..., :3] *= np.array(tint, np.float32) * f
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")


# ---------------------------------------------------------------- scenes
def sc_hook(v):  # s1-s2
    img = bg("town")
    t_s, t_w = wt("s1", "sneeze"), wt("s1", "swap")
    A, B = TOWN[2], TOWN[5]
    j = jolt(v, t_s)
    char(img, 380, GY + j, 1.6, A, face=1, mood="o" if t_s - 0.4 < v < t_s + 0.8 else ("o" if v > t_w + 0.6 else "n"))
    char(img, 720, GY, 1.6, B, face=-1, mood="o" if v > t_w + 0.6 else "happy")
    hy0, cx, cy = head_geo(380, GY + j, 1.6, face=1)
    sneeze_burst(img, cx + 40, cy + 20, v, t_s, 1.0)
    if v > t_w - 0.1:
        swap_tags(img, v, t_w, (380, 700), (720, 700), "ME", "YOU", 52)
    if v > wt("s2", "problem"):
        for i, x in enumerate((380, 720)):
            tag(img, "?", x, 520, 110, glow=(255, 200, 60), sc=back_out((v - wt("s2", "problem") - i * 0.1) / 0.3))
    return push(img, 1.0 + 0.12 * smooth(v / 5), 540, 1100)


def sc_milo(v):  # s3
    img = bg("town")
    s = 2.6
    t_3 = wt("s3", "three")
    milo(img, 540, 1560, s, mood="happy" if v < wt("s3", "haven") else "n", face=0.3,
         arms_up=0.35 * smooth((v - wt("s3", "haven")) / 0.3))
    if v > t_3 - 0.05:
        tag(img, "3 YEARS", 540, 330, 120, col=(255, 222, 40), glow=(255, 140, 30), sc=back_out((v - t_3) / 0.35))
        tag(img, "no sneeze", 540, 470, 70, glow=(255, 90, 90), sc=back_out((v - t_3 - 0.25) / 0.35))
    return push(img, 1.0 + 0.06 * smooth((v - S("s3")) / 2.5), 540, 1000)


def sc_bea_intro(v):  # s4
    img = bg("town")
    t_b = wt("s4", "bea")
    milo(img, 330, GY + 40, 1.5, face=1, mood="happy")
    pop = back_out((v - t_b + 0.1) / 0.35)
    bea(img, 760, GY + 40 + 300 * (1 - min(1, pop)), 1.5, face=-1, mood="happy",
        arms_up=0.7 * (0.5 + 0.5 * math.sin(v * 10)) if v > t_b else 0)
    if v > t_b:
        tag(img, "BEA", 760, 640, 70, col=(255, 255, 255), glow=(255, 90, 150), sc=back_out((v - t_b) / 0.3))
    return img


def bea_shout(sid):
    def sc(v):
        img = bg("town")
        t0 = S(sid)
        shake = math.sin(v * 70) * 12 if v - t0 < 0.9 else 0
        bea(img, 540 + shake, 1500, 2.7, mood="o", arms_up=1.0)
        k = clamp(1 - (v - t0) / 1.2)
        if k > 0:
            d = ImageDraw.Draw(img)
            for j in range(24):
                a = j / 24 * 2 * math.pi
                d.line([(540 + math.cos(a) * 520, 1000 + math.sin(a) * 520),
                        (540 + math.cos(a) * 900, 1000 + math.sin(a) * 900)], fill=(255, 240, 150, int(200 * k)),
                       width=10)
        return img
    return sc


def stroller(img, x, gy, s):
    d = ImageDraw.Draw(img)
    part(img, x - 90 * s, gy - 170 * s, x + 90 * s, gy - 60 * s, (240, 120, 160), s, 255, 30 * s)
    d.pieslice((x - 100 * s, gy - 260 * s, x + 80 * s, gy - 80 * s), 180, 270, fill=(220, 90, 140, 255))
    for side in (-1, 1):
        d.ellipse((x + side * 60 * s - 28 * s, gy - 56 * s, x + side * 60 * s + 28 * s, gy), fill=(40, 40, 50, 255))


def mailbag(img, x, y, s):
    part(img, x - 40 * s, y, x + 40 * s, y + 60 * s, (150, 100, 60), s, 255, 12 * s)
    d = ImageDraw.Draw(img)
    d.rectangle((x - 28 * s, y - 14 * s, x + 20 * s, y + 6 * s), fill=(250, 250, 250, 255))


def bottle(img, x, y, s):
    part(img, x - 16 * s, y, x + 16 * s, y + 60 * s, (240, 245, 250), s, 255, 10 * s)
    part(img, x - 8 * s, y - 22 * s, x + 8 * s, y + 2 * s, (255, 200, 120), s, 255, 6 * s, depth=False)


def sc_mail(v):  # s6-s7
    img = bg("town")
    t_s = wt("s6", "sneezed")
    t_w = t_s + 0.55
    swapped = v > t_w + 0.4
    t_m = wt("s7", "mailman")
    if not swapped:
        j = jolt(v, t_s)
        char(img, 330, GY + 60 + j, 1.6, MAIL, face=1, mood="o" if v > t_s - 0.35 else "happy")
        mailbag(img, 400, 1050, 1.3)
        stroller(img, 760, GY + 60, 1.3)
        char(img, 760, GY - 75, 0.55, BABY, face=-1, mood="happy")
        hy0, cx, cy = head_geo(330, GY + 60 + j, 1.6, face=1)
        sneeze_burst(img, cx + 40, cy + 20, v, t_s, 1.0)
    else:
        # baby (now the mailman) delivers mail; mailman (now the baby) cries with a bottle
        cry = v > t_m
        char(img, 330, GY + 60, 1.6, MAIL, face=1, mood="sad" if cry else "o", arms_up=0.4 if cry else 0)
        if cry:
            bottle(img, 300, 980, 1.3)
            hy0, cx, cy = head_geo(330, GY + 60, 1.6, face=1)
            d = ImageDraw.Draw(img)
            for side in (-1, 1):
                for k in range(3):
                    u = (v * 1.8 + k / 3) % 1
                    tx = cx + side * (36 + 30 * u) * 1.6
                    ty = cy + 10 + u * 160
                    d.ellipse((tx - 9, ty - 12, tx + 9, ty + 12), fill=(120, 200, 255, int(255 * (1 - u))))
        bx = 760 + 60 * math.sin(v * 3)
        char(img, bx, GY + 60, 0.75, BABY_MAIL, face=-1, mood="happy", phase=v * 10)
        mailbag(img, bx + 28, GY - 110, 0.6)
        if v > wt("s7", "mail") - 0.1:
            k = smooth((v - wt("s7", "mail")) / 0.5)
            part(img, bx - 90 - 40 * k, GY - 140 - 60 * k, bx - 30 - 40 * k, GY - 100 - 60 * k, (250, 250, 250), 1.0,
                 255, 4)
    if v > t_w - 0.1:
        swap_tags(img, v, t_w, (330, 700), (760, 980), "MAILMAN", "BABY", 46)
    return img


def sc_class(v):  # s9-s10
    img = bg("class")
    t_s = wt("s9", "sneezed")
    t_w = t_s + 0.55
    swapped = v > t_w + 0.4
    part(img, 520, 1230, 1060, 1290, (150, 100, 60), 1.0, 255, 10)      # desk
    part(img, 560, 1290, 600, 1500, (120, 80, 50), 1.0, 255, 6)
    part(img, 980, 1290, 1020, 1500, (120, 80, 50), 1.0, 255, 6)
    j = jolt(v, t_s)
    swipe = 0.0
    if not swapped:
        char(img, 300, 1500 + j, 1.7, TEACHER, face=1, mood="o" if v > t_s - 0.35 else "happy")
        cat(img, 800, 1230, 1.0)
        hy0, cx, cy = head_geo(300, 1500 + j, 1.7, face=1)
        sneeze_burst(img, cx + 40, cy + 20, v, t_s, 1.0)
    else:
        # teacher-body acts like a cat: crouched at the desk, swatting pencils
        swipe = 0.5 + 0.5 * math.sin(v * 7)
        char(img, 300, 1500, 1.7, TEACHER, face=1, mood="happy", arms_up=0.3 + 0.4 * swipe)
        hy0, cx, cy = head_geo(300, 1500, 1.7, face=1)
        d = ImageDraw.Draw(img)
        for side in (-1, 1):                                          # cat ears on the teacher
            ex = cx + side * 40
            d.polygon([(ex - 30, hy0 + 10), (ex + 30, hy0 + 10), (ex + side * 18, hy0 - 60)], fill=(245, 160, 60, 255))
        cat(img, 800, 1230, 1.0)
        tag(img, "x", 820, 1010, 60, glow=(255, 200, 60), sc=1.0)
    # pencils on the desk; after the swap they get knocked off one by one
    t_k = wt("s10", "knocking") if "knocking" in json.dumps(SEG["s10"]["words"]) else S("s10")
    for k in range(5):
        px = 600 + k * 80
        tk = t_k + k * 0.45
        f = clamp((v - tk) / 0.6) if swapped else 0
        y = 1220 + 900 * f * f
        lay = Image.new("RGBA", (120, 120), (0, 0, 0, 0))
        part(lay, 10, 52, 110, 68, (250, 200, 50), 1.0, 255, 4)
        ImageDraw.Draw(lay).polygon([(110, 52), (110, 68), (118, 60)], fill=(60, 50, 40, 255))
        if f > 0:
            lay = lay.rotate(f * 400, resample=Image.BILINEAR)
        if y < H:
            img.alpha_composite(lay, dest=(int(px - 60 - 120 * f), int(y - 60)))
    if v > t_w - 0.1:
        swap_tags(img, v, t_w, (300, 780), (820, 860), "TEACHER", "CAT", 46)
    return img


def purse(img, x, y, s, sparkle=0.0, v=0.0):
    d = ImageDraw.Draw(img)
    d.arc((x - 30 * s, y - 40 * s, x + 30 * s, y + 20 * s), 180, 360, fill=(180, 40, 90, 255), width=int(7 * s))
    part(img, x - 45 * s, y - 10 * s, x + 45 * s, y + 55 * s, (230, 60, 120), s, 255, 14 * s)
    if sparkle > 0:
        for k in range(3):
            a = v * 3 + k * 2.1
            tag(img, "✦", x + math.cos(a) * 80 * s, y + math.sin(a) * 50 * s, 40, glow=(255, 220, 120), a=sparkle)


def cake(img, x, y, lit=True):
    part(img, x - 120, y - 90, x + 120, y, (250, 230, 240), 1.0, 255, 20)
    part(img, x - 130, y - 110, x + 130, y - 80, (255, 150, 190), 1.0, 255, 14)
    d = ImageDraw.Draw(img)
    for k in range(5):
        cx = x - 80 + k * 40
        d.rectangle((cx - 5, y - 160, cx + 5, y - 110), fill=(120, 180, 255, 255))
        if lit:
            d.ellipse((cx - 8, y - 190, cx + 8, y - 160), fill=(255, 200, 60, 255))


def sc_party(v):  # s11-s12
    img = bg("porch")
    t_s = wt("s11", "sneezed")
    t_w = t_s + 0.55
    swapped = v > t_w + 0.4
    d = ImageDraw.Draw(img)
    for k in range(6):                                                   # bunting
        x = 80 + k * 170
        d.polygon([(x, 260), (x + 120, 260), (x + 60, 360)], fill=[(255, 90, 90), (90, 180, 255), (255, 220, 60)][k % 3] + (255,))
    part(img, 380, 1250, 700, 1290, (190, 140, 100), 1.0, 255, 10)     # table
    cake(img, 540, 1250, lit=v < t_s)
    j = jolt(v, t_s)
    if v > t_s:                                                          # candle smoke
        for k in range(5):
            u = (v * 0.8 + k * 0.2) % 1
            d.ellipse((460 + k * 40 - 8 + 20 * u, 1050 - 220 * u - 8, 460 + k * 40 + 8 + 20 * u, 1050 - 220 * u + 8),
                      fill=(200, 200, 210, int(150 * (1 - u))))
    char(img, 230, 1560 + (0 if swapped else j), 1.5, GRANDPA, face=1,
         mood="happy" if swapped else ("o" if v > t_s - 0.35 else "happy"))
    beard(img, 230, 1560 + (0 if swapped else j), 1.5, face=1)
    char(img, 850, 1560, 1.5, GRANDMA, face=-1, mood="happy")
    purse(img, 935, 1360, 1.2, sparkle=smooth((v - wt("s12", "purse")) / 0.4) if v > wt("s12", "purse") else 0, v=v)
    if swapped and v > wt("s12", "beard") - 0.1:                         # bow on the bearded one = Grandma now
        hy0, cx, cy = head_geo(230, 1560, 1.5, face=1)
        part(img, cx - 40, hy0 - 40, cx + 40, hy0 + 4, (255, 90, 150), 1.0, 255, 16)
    if not swapped:
        hy0, cx, cy = head_geo(230, 1560 + j, 1.5, face=1)
        sneeze_burst(img, cx + 40, cy + 20, v, t_s, 1.0)
    if v > t_w - 0.1:
        swap_tags(img, v, t_w, (230, 960), (850, 960), "GRANDPA", "GRANDMA", 44)
    return img


def truck(img, cx, cy, sc):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    w, h = 640 * sc, 260 * sc
    part(lay, cx - w / 2, cy - h, cx + w * 0.25, cy, (30, 30, 36), sc, 255, 20 * sc)
    part(lay, cx + w * 0.25, cy - h * 0.72, cx + w / 2, cy, (40, 40, 48), sc, 255, 24 * sc)
    d = ImageDraw.Draw(lay)
    d.rectangle((cx + w * 0.3, cy - h * 0.65, cx + w * 0.46, cy - h * 0.38), fill=(80, 90, 110, 255))
    f = font(F_ROUND, max(10, int(92 * sc)))
    tw = f.getlength("PEPPER")
    d.text((cx - w * 0.125 - tw / 2, cy - h * 0.72), "PEPPER", font=f, fill=(230, 40, 40, 255))
    for wx in (-0.32, 0.05, 0.38):
        d.ellipse((cx + wx * w - 52 * sc, cy - 46 * sc, cx + wx * w + 52 * sc, cy + 58 * sc), fill=(18, 18, 22, 255))
        d.ellipse((cx + wx * w - 20 * sc, cy - 14 * sc, cx + wx * w + 20 * sc, cy + 26 * sc), fill=(120, 120, 130, 255))
    contact_shadow(img, cx, cy + 40 * sc, 3.0 * sc)
    img.alpha_composite(lay)


def sc_truck(v):  # s14
    img = bg("road")
    k = smooth((v - wt("s14", "truck") + 0.6) / 2.6)
    sc = 0.3 + 1.25 * k
    truck(img, 540 - 200 * (1 - k), 1100 + 560 * k, sc)
    return dim(img, 0.92, (1.0, 0.9, 1.05))


def cannon(img, x, y, s, angle=0.0, flip=False):
    """Pepper cannon: dark tube with a red pepper painted on, held at (x, y)."""
    lay = Image.new("RGBA", (int(420 * s), int(200 * s)), (0, 0, 0, 0))
    part(lay, 20 * s, 60 * s, 380 * s, 140 * s, (60, 60, 70), s, 255, 30 * s)
    part(lay, 360 * s, 50 * s, 410 * s, 150 * s, (40, 40, 48), s, 255, 16 * s)
    d = ImageDraw.Draw(lay)
    d.ellipse((140 * s, 75 * s, 230 * s, 125 * s), fill=(230, 40, 40, 255))
    d.rectangle((222 * s, 92 * s, 250 * s, 106 * s), fill=(60, 160, 60, 255))
    if flip:
        lay = lay.transpose(Image.FLIP_LEFT_RIGHT)
    lay = lay.rotate(angle, expand=True, resample=Image.BILINEAR)
    img.alpha_composite(lay, dest=(int(x - lay.width / 2), int(y - lay.height / 2)))


def sc_duke(v):  # s15 – low angle tilt up
    img = bg("town_dusk")
    s, gy = 2.5, 1760
    tilt = smooth((v - S("s15")) / 2.4)
    t_c = wt("s15", "cannon")
    duke(img, 540, gy, s, mood="happy" if v > wt("s15", "bad") - 0.2 else "n")
    if v > t_c - 0.1:
        cannon(img, 760, 1380, 1.4 * back_out((v - t_c + 0.1) / 0.35), angle=15)
    img = dim(img, 0.9, (1.0, 0.88, 1.08))
    return push(img, 1.12, 540, 1500 - 520 * tilt)


def sc_duke_line(v):  # s16 – close-up
    img = bg("town_dusk")
    duke(img, 540, 1640, 3.0, mood="happy", arms_up=smooth((v - wt("s16", "mayor") + 0.2) / 0.4) * 0.6)
    return dim(img, 0.85, (1.0, 0.85, 1.1))


def sc_fire(v):  # s17
    img = bg("town")
    t_f, t_s = wt("s17", "fired"), wt("s17", "sneezed")
    xs = [140, 330, 540, 750, 940]
    sneezing = v > t_s - 0.15
    for i, x in enumerate(xs):
        L = MAYOR if i == 2 else TOWN[(i + 3) % len(TOWN)]
        j = jolt(v, t_s + i * 0.05, 30)
        char(img, x, GY + 120 + j, 1.2, L, face=0, mood="o" if sneezing else "n")
        if i == 2:
            sash(img, x, GY + 120 + j, 1.2)
        hy0, cx, cy = head_geo(x, GY + 120 + j, 1.2)
        sneeze_burst(img, cx, cy + 20, v, t_s + i * 0.05, 0.6)
    duke(img, 900, 900, 0.9, face=-1, mood="happy")
    cannon(img, 760, 760, 1.0, angle=-20, flip=True)
    if v > t_f:
        pepper_cloud(img, 540, 1000, smooth((v - t_f) / 0.9), 1.1)
    return img


def sc_mayor_duke(v):  # s18-s19
    img = bg("town")
    t_d = wt("s18", "dust")
    clear = smooth((v - t_d) / 1.0)
    t_r = wt("s19", "real")
    # left: the mayor's body with Duke inside (crooked smile + twirling hand); right: Duke's body, cuffed
    char(img, 300, 1540, 1.7, MAYOR, face=1, mood="happy", arms_up=0.3 + 0.2 * math.sin(v * 5))
    sash(img, 300, 1540, 1.7)
    hy0, cx, cy = head_geo(300, 1540, 1.7, face=1)
    d = ImageDraw.Draw(img)
    d.line([(cx - 20, cy + 50), (cx + 40, cy + 30)], fill=(30, 26, 34, 255), width=7)        # crooked smile
    if v > t_r - 0.3:
        duke(img, 790, 1540, 1.7, face=-1, mood="sad")
        if v > wt("s19", "handcuffs") - 0.1:
            cuffs(img, 790, 1540, 1.7)
    tag(img, "DUKE", 300, 760, 60, glow=(255, 60, 60), sc=back_out((v - S("s18") - 1.5) / 0.4))
    if v > t_r - 0.3:
        tag(img, "MAYOR", 790, 760, 60, glow=(90, 200, 255), sc=back_out((v - t_r + 0.3) / 0.4))
    if clear < 1:
        pepper_cloud(img, 540, 1100, 1.0 + clear, 1.3, seed=3)
        img = dim(img, 0.75 + 0.25 * clear)
    return img


def sc_grab(v):  # s20 – hero low angle
    img = bg("town")
    t_g, t_t = wt("s20", "grabbed"), wt("s20", "turned")
    s, gy = 2.4, 1760
    milo(img, 540, gy, s, mood="n" if v < t_t else "happy", arms_up=0.5 if v > t_g else 0.0)
    if v > t_g - 0.05:
        ang = 180 * smooth((v - t_t) / 0.6)
        cannon(img, 540, 1360, 1.5, angle=ang, flip=True)
    return push(img, 1.1, 540, 1300 - 250 * smooth((v - S("s20")) / 2))


def sc_push(v):  # s21
    img = bg("town")
    k = smooth((v - wt("s21", "pushed")) / 0.7)
    char(img, 300, GY + 60, 1.3, MAYOR, face=1, mood="happy")                 # Duke inside
    sash(img, 300, GY + 60, 1.3)
    tag(img, "DUKE", 300, 840, 50, glow=(255, 60, 60))
    mx = 900 - 420 * k
    duke(img, mx, GY + 60, 1.3, face=-1, mood="o")
    cuffs(img, mx, GY + 60, 1.3)
    tag(img, "MAYOR", mx, 840, 50, glow=(90, 200, 255))
    bea(img, mx + 190, GY + 60, 1.2, face=-1, mood="o", arms_up=0.5 * k)
    milo(img, 120, GY + 140, 1.0, face=1, mood="n")
    cannon(img, 140, 1260, 0.7, angle=0)
    return img


def sc_swapback(v):  # s22
    img = bg("town")
    t_a = S("s22")
    t_b = wt("s22", "swapped")
    t_g = wt("s22", "goat")
    t_s2 = wt("s22", "sneezed")
    back = v > t_b + 0.3
    gx = 1250 - 340 * smooth((v - t_s2 + 1.0) / 1.0)
    goat_tag = v > t_g + 0.1
    if not back:
        j = jolt(v, t_a)
        char(img, 330, GY + 60 + j, 1.3, MAYOR, face=1, mood="o")
        sash(img, 330, GY + 60 + j, 1.3)
        duke(img, 640, GY + 60, 1.3, face=-1, mood="o")
        cuffs(img, 640, GY + 60, 1.3)
        hy0, cx, cy = head_geo(330, GY + 60 + j, 1.3, face=1)
        sneeze_burst(img, cx + 30, cy + 20, v, t_a, 0.9)
        pepper_cloud(img, 330, 1000, 0.35, 0.3, seed=5)
        swap_tags(img, v, t_a + 0.4, (330, 840), (640, 840), "DUKE", "MAYOR", 50)
    else:
        char(img, 330, GY + 60, 1.3, MAYOR, face=1, mood="happy")
        sash(img, 330, GY + 60, 1.3)
        tag(img, "MAYOR", 330, 840, 50, glow=(90, 200, 255))
        j = jolt(v, t_s2)
        duke(img, 640, GY + 60 + j, 1.3, face=1, mood="o")
        cuffs(img, 640, GY + 60 + j, 1.3)
        goat(img, gx, GY + 60, 1.0, face=-1, chew=math.sin(v * 12))
        hy0, cx, cy = head_geo(640, GY + 60 + j, 1.3, face=1)
        sneeze_burst(img, cx + 30, cy + 20, v, t_s2, 0.9)
        if not goat_tag:
            tag(img, "DUKE", 640, 840, 50, glow=(255, 60, 60))
        else:
            swap_tags(img, v, t_g + 0.1, (640, 840), (gx, 900), "DUKE", "GOAT", 50)
    return img


def sc_goat(v):  # s23 – Bea shouts, Duke is a goat now (goat in cuffs? no: Duke-goat bleats)
    return bea_shout("s23")(v)


def sc_cheer(v):  # s24
    img = bg("town")
    t_t = wt("s24", "tickle")
    crowd(img, [100, 280, 800, 980], GY + 80, 1.0, TOWN, v, cheer=1.0 if v < t_t else 0.3)
    char(img, 540, GY + 100, 1.0, MAYOR, mood="happy", arms_up=1.0)
    sash(img, 540, GY + 100, 1.0)
    milo(img, 400, GY + 20, 1.3, mood="happy" if v < t_t else "o", arms_up=1.0 if v < t_t else 0.2)
    bea(img, 680, GY + 20, 1.2, mood="happy", arms_up=1.0 if v < t_t else 0.4, face=-0.5)
    rng = np.random.default_rng(8)
    d = ImageDraw.Draw(img)
    for k in range(80):
        x = rng.uniform(0, W) + math.sin(v * 2 + k) * 30
        y = (rng.uniform(0, H) + (v - S("s24")) * 350 * rng.uniform(0.6, 1.2)) % H
        c = [(255, 90, 90), (90, 180, 255), (255, 222, 60), (120, 220, 120)][k % 4]
        d.rectangle((x, y, x + 14, y + 22), fill=c + (255,))
    z = 1.0 + 0.9 * smooth((v - t_t + 0.2) / 1.2)
    return push(img, z, 400, 900)


def sc_final(v):  # s25 – cliffhanger
    img = bg("town")
    t_f = wt("s25", "first")
    t_s = wt("s25", "sneezed")
    s, gy = 3.0, 1680
    pre = smooth((v - t_f) / max(0.3, t_s - t_f))
    shake = math.sin(v * 50) * 8 * pre if v < t_s else 0
    j = jolt(v, t_s, 40)
    milo(img, 540 + shake, gy - pre * 40 + j, s, mood="o", face=0.0)
    hy0, cx, cy = head_geo(540 + shake, gy - pre * 40 + j, s)
    sneeze_burst(img, cx, cy + 30, v, t_s, 1.6)
    if v > t_s + 0.25:                                                   # Milo's tag flies off... to who?
        k = smooth((v - t_s - 0.25) / 0.8)
        tag(img, "MILO", 540 + 600 * k, 520 - 260 * math.sin(k * math.pi), 70, glow=(255, 140, 30))
        tag(img, "?", 540, 460, 140, glow=(255, 200, 60), sc=back_out((v - t_s - 0.6) / 0.4))
    flash = clamp(1 - (v - t_s) / 0.25) if v > t_s else 0
    if flash > 0:
        img = Image.blend(img, Image.new("RGBA", (W, H), (255, 255, 255, 255)), flash * 0.6)
    return push(img, 1.0 + 0.15 * pre, 540, 900)


def sc_endcard(v):
    img = ep1.bg("dark")
    t0 = TL["duration"]
    milo(img, 380, 1650, 1.25, mood="happy", arms_up=0.5 + 0.5 * math.sin(v * 6))
    bea(img, 700, 1650, 1.15, mood="happy", arms_up=0.5 + 0.5 * math.sin(v * 6 + 1))
    number_tag(img, "Follow", 540, 520, 150, color=(255, 255, 255), glow=(255, 80, 80), scale=back_out((v - t0) / 0.45))
    number_tag(img, "for Episode 2", 540, 700, 110, color=(255, 222, 50), glow=(255, 140, 30),
               scale=back_out((v - t0 - 0.2) / 0.45))
    return img


SCENES = [
    (0.0, sc_hook, "day"), (S("s3") - 0.1, sc_milo, "pop"), (S("s4") - 0.1, sc_bea_intro, "day"),
    (S("s5") - 0.05, bea_shout("s5"), "pop"), (S("s6") - 0.15, sc_mail, "day"), (S("s8") - 0.05, bea_shout("s8"), "pop"),
    (S("s9") - 0.15, sc_class, "warm"), (S("s11") - 0.15, sc_party, "warm"), (S("s13") - 0.05, bea_shout("s13"), "pop"),
    (S("s14") - 0.15, sc_truck, "villain"), (S("s15") - 0.1, sc_duke, "villain"), (S("s16") - 0.1, sc_duke_line, "villain"),
    (S("s17") - 0.1, sc_fire, "day"), (S("s18") - 0.15, sc_mayor_duke, "villain"), (S("s20") - 0.1, sc_grab, "pop"),
    (S("s21") - 0.1, sc_push, "day"), (S("s22") - 0.1, sc_swapback, "day"), (S("s23") - 0.05, bea_shout("s23"), "pop"),
    (S("s24") - 0.1, sc_cheer, "pop"), (S("s25") - 0.1, sc_final, "pop"), (TL["duration"], sc_endcard, "pop"),
]

WORDS = [(w, st, en, seg["catch"]) for seg in TL["segments"] for w, st, en in seg["words"]]
_cap = {}


def caption(img, v):
    for i, (w, st, en, catch) in enumerate(WORDS):
        nxt = WORDS[i + 1][1] if i + 1 < len(WORDS) else en + 1.0
        if st - 0.03 <= v < min(nxt, en + 0.35):
            txt = ep1.clean(w)
            size = 200 if catch else 140
            col = (255, 222, 40) if catch else (255, 255, 255)
            f = font(F_ROUND, size)
            while f.getlength(txt) > 960 and size > 80:
                size -= 10
                f = font(F_ROUND, size)
            key = (txt, size, col)
            if key not in _cap:
                tw = int(f.getlength(txt)) + 70
                lay = Image.new("RGBA", (tw, int(size * 1.7)), (0, 0, 0, 0))
                ImageDraw.Draw(lay).text((35, size * 0.3 + 9), txt, font=f, fill=(0, 0, 0, 150), stroke_width=13,
                                         stroke_fill=(0, 0, 0, 150))
                lay = lay.filter(ImageFilter.GaussianBlur(6))
                ImageDraw.Draw(lay).text((35, size * 0.3), txt, font=f, fill=col + (255,), stroke_width=12,
                                         stroke_fill=(10, 10, 14, 255))
                _cap[key] = lay
            lay = _cap[key]
            sc = 0.65 + 0.35 * back_out((v - st) / 0.16)
            if sc < 0.99:
                lay = lay.resize((max(2, int(lay.width * sc)), max(2, int(lay.height * sc))))
            img.alpha_composite(lay, dest=(int(540 - lay.width / 2), int(1580 - lay.height / 2)))
            return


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

    def noise(dur, smooth_n=1):
        x = rng.normal(0, 1, int(dur * SR))
        return np.convolve(x, np.ones(smooth_n) / smooth_n, mode="same") if smooth_n > 1 else x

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
        """Cartoon sneeze: short breathy inhale, then a sharp filtered noise burst."""
        ln = int(0.35 * SR)
        inh = noise(0.35, 30) * np.linspace(0, 1, ln) ** 2
        add(inh, t0 - 0.38, g * 0.25)
        ln = int(0.4 * SR)
        tt = np.arange(ln) / SR
        burst = noise(0.4, 4) * np.exp(-tt * 9) * np.clip(tt / 0.006, 0, 1)
        add(burst + np.sin(2 * np.pi * (260 * np.exp(-tt * 6) + 120) * tt) * np.exp(-tt * 12) * 0.6, t0, g)

    def swap_sfx(t0, g=0.06):
        """Magical swap: rising glissando + sparkle bells."""
        ln = int(0.7 * SR)
        tt = np.arange(ln) / SR
        f = 400 + 1400 * (tt / tt[-1]) ** 2
        add(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.linspace(0, np.pi, ln)), t0, g)
        for j in range(4):
            bell(t0 + 0.12 * j, 1568 * 2 ** (j * 3 / 12), g * 0.7)

    def clink(t0, g=0.05):
        add(tone(2600 + rng.uniform(-300, 300), 0.12, "sine", 30), t0, g)
        add(tone(4100, 0.08, "sine", 40), t0, g * 0.5)

    for st, _, _ in SCENES[1:]:
        whoosh(st)
    # hook
    achoo(wt("s1", "sneeze"))
    swap_sfx(wt("s1", "swap"))
    bell(wt("s3", "three"), 1318, 0.05)
    bell(wt("s4", "bea"), 1568, 0.05)
    for sid in ("s5", "s8", "s13", "s23"):
        thud(S(sid), 0.2)
    # three escalating swaps
    for sid in ("s6", "s9", "s11"):
        t_s = wt(sid, "sneezed")
        achoo(t_s, 0.28)
        swap_sfx(t_s + 0.55)
    for k in range(4):                                                   # baby cry wobble
        t0 = wt("s7", "cries") + k * 0.35
        tt = np.arange(int(0.3 * SR)) / SR
        add(np.sin(2 * np.pi * (520 + 80 * np.sin(tt * 30)) * tt) * np.exp(-tt * 4), t0, 0.02)
    t_k = wt("s10", "knocking")
    for k in range(5):                                                   # pencils hitting the floor
        clink(t_k + k * 0.45 + 0.5, 0.06)
    add(tone(hz(60), 0.18, "square", 10), wt("s12", "purse"), 0.03)
    bell(wt("s12", "purse") + 0.05, 2093, 0.05)
    # truck + villain
    t_tr = wt("s14", "truck")
    ln = int((E("s14") - t_tr + 1.0) * SR)
    tt = np.arange(ln) / SR
    rumble = noise(ln / SR, 60) * 4 + np.sin(2 * np.pi * 45 * tt) * 0.6
    add(rumble * np.clip(tt / 1.5, 0, 1) * np.clip((tt[-1] - tt) / 0.5, 0, 1), t_tr - 0.4, 0.05)
    add(tone(hz(45), 1.4, "saw", 2.5), wt("s15", "duke"), 0.08)        # sting
    add(tone(hz(51), 1.4, "saw", 2.5), wt("s15", "duke"), 0.08)
    add(tone(hz(44), 1.6, "saw", 2.0), wt("s16", "mayor"), 0.07)
    # cannon + crowd sneeze
    t_f = wt("s17", "fired")
    thud(t_f, 0.55)
    add(noise(0.8, 3) * np.exp(-np.arange(int(0.8 * SR)) / SR * 5), t_f, 0.18)
    t_s = wt("s17", "sneezed")
    for k in range(5):
        achoo(t_s + k * 0.05 + rng.uniform(0, 0.04), 0.14)
    swap_sfx(t_s + 0.5, 0.05)
    add(tone(hz(43), 1.8, "saw", 1.8), wt("s19", "handcuffs"), 0.06)
    clink(wt("s19", "handcuffs"), 0.08)
    # comeback
    add(tone(hz(55), 0.5, "saw", 4), wt("s20", "grabbed"), 0.05)
    t_t = wt("s20", "turned")
    ln = int(0.6 * SR)
    add(np.sin(2 * np.pi * np.cumsum(np.linspace(200, 600, ln)) / SR) * np.sin(np.linspace(0, np.pi, ln)), t_t, 0.04)
    whoosh(wt("s21", "pushed") + 0.2, 0.08)
    achoo(S("s22"), 0.3)
    swap_sfx(S("s22") + 0.4)
    achoo(wt("s22", "sneezed"), 0.28)
    swap_sfx(wt("s22", "goat") + 0.1)
    tb = wt("s22", "goat") + 0.6                                          # goat "meh"
    tt = np.arange(int(0.6 * SR)) / SR
    add(np.sign(np.sin(2 * np.pi * (330 + 40 * np.sin(tt * 45)) * tt)) * 0.4 * np.exp(-tt * 3) * np.clip(tt / 0.02, 0, 1),
        tb, 0.03)
    # cheer + cliffhanger
    t_c = wt("s24", "cheered")
    ln = int(2.2 * SR)
    add(noise(2.2, 8) * np.sin(np.linspace(0, np.pi, ln)) ** 0.5, t_c - 0.2, 0.05)
    for j in range(4):
        bell(t_c + j * 0.07, 1046 * 2 ** (j * 4 / 12), 0.05)
    tk = wt("s24", "tickle")
    for j in range(5):
        add(tone(hz(84 + j), 0.08, "sine", 20), tk + 0.15 + j * 0.1, 0.03)
    t_fin = wt("s25", "sneezed")
    achoo(t_fin, 0.4)
    thud(t_fin, 0.35)
    swap_sfx(t_fin + 0.25, 0.07)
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
    wav, tmp, mp4 = (os.path.join(HERE, x) for x in ("mix.wav", "tmp.mp4", "sneeze_swap.mp4"))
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
