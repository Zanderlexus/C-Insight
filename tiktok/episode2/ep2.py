"""In this town... Episode 2: The Lie Cloud  (1080x1920, 30 fps)

Reuses the Episode 1 cast and renderer. Run:  python3 ep2.py  -> episode2.mp4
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
from ep1 import (GRANDPA, LEO, MOM, PIP, TOWN, VICTOR, bg, char, char_rot, crowd, gradient, head_geo,  # noqa: E402
                 honk, honk_amount, honk_ring, hz, part, push, tone)
from town_video import F_ROUND, back_out, clamp, font, mix, number_tag, smooth  # noqa: E402
import town_video as tv  # noqa: E402

W, H, FPS, GY = 1080, 1920, 30, 1390
TL = json.load(open(os.path.join(HERE, "timeline.json")))
SEG = {s["id"]: s for s in TL["segments"]}
END_CARD = 3.2
DUR = round(TL["duration"] + END_CARD, 2)
N = int(DUR * FPS)

BAKER = dict(skin=(250, 215, 180), shirt=(245, 245, 245), pants=(110, 90, 70), hair=(120, 70, 40), cap=(250, 250, 250))
WEATHER = dict(skin=(198, 140, 100), shirt=(40, 70, 140), pants=(30, 40, 70), hair=(25, 20, 20), tie=(240, 200, 60))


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


# ---------------------------------------------------------------- extra sets
_env2 = {}


def env2(name):
    if name in _env2:
        return _env2[name].copy()
    if name == "bakery":
        img = gradient((250, 220, 180), (230, 190, 150))
        d = ImageDraw.Draw(img)
        for row in range(3):
            y = 420 + row * 240
            part(img, 60, y + 150, 1020, y + 180, (150, 100, 60), 1.0, 255, 8)
            for k in range(7):
                x = 100 + k * 130
                part(img, x, y + 90, x + 110, y + 150, (215, 150, 80), 1.0, 255, 26)
        part(img, 0, 1150, W, 1390, (180, 120, 80), 1.0, 255, 14)
        part(img, 0, 1120, W, 1170, (245, 235, 220), 1.0, 255, 10)
        d.rectangle((0, 1390, W, H), fill=(200, 160, 120, 255))
        img = img.filter(ImageFilter.GaussianBlur(6))
    elif name == "studio":
        img = gradient((40, 120, 220), (20, 70, 160))
        d = ImageDraw.Draw(img)
        d.ellipse((620, 300, 900, 580), fill=(255, 215, 60, 255))
        for k in range(12):
            a = k / 12 * 2 * math.pi
            d.line([(760 + math.cos(a) * 170, 440 + math.sin(a) * 170), (760 + math.cos(a) * 230, 440 + math.sin(a) * 230)],
                   fill=(255, 215, 60, 255), width=16)
        d.text((120, 700), "SUNNY", font=font(F_ROUND, 140), fill=(255, 255, 255, 255))
        d.rectangle((0, 1390, W, H), fill=(35, 40, 60, 255))
        img = img.filter(ImageFilter.GaussianBlur(4))
    elif name == "bedroom":
        img = gradient((25, 30, 70), (45, 40, 90))
        d = ImageDraw.Draw(img)
        part(img, 620, 320, 960, 720, (30, 40, 90), 1.0, 255, 14)
        d.ellipse((760, 400, 860, 500), fill=(250, 245, 210, 255))
        d.line([(790, 320), (790, 720)], fill=(90, 70, 60, 255), width=14)
        d.rectangle((0, 1450, W, H), fill=(60, 45, 70, 255))
        img = img.filter(ImageFilter.GaussianBlur(5))
    _env2[name] = img
    return img.copy()


def lie_cloud(img, cx, cy, s, v, hose=True, crack=0.0):
    """Giant gray blocky cloud with a vacuum hose; crack opens it up."""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    blobs = [(-300, 0, 260), (-120, -80, 300), (90, -60, 280), (280, 10, 240), (0, 60, 320), (-220, 70, 220),
             (220, 80, 220)]
    for bx, by, r in blobs:
        off = crack * (1 if bx > 0 else -1) * 120 * s
        part(lay, cx + (bx - r / 2) * s + off, cy + (by - r / 2) * s, cx + (bx + r / 2) * s + off,
             cy + (by + r / 2) * s, (125, 125, 140), s, 255, 70 * s)
    d = ImageDraw.Draw(lay)
    for k in (-1, 1):  # angry eyes
        ex = cx + k * 90 * s + crack * k * 120 * s
        d.polygon([(ex - 45 * s, cy - 20 * s), (ex + 45 * s, cy - 20 * s + k * 18 * s), (ex, cy + 25 * s)],
                  fill=(40, 40, 55, 255))
    if hose and crack < 0.3:
        pts = []
        for j in range(30):
            u = j / 29
            pts.append((cx + 60 * s + math.sin(u * 3 + v * 2) * 80 * s * u, cy + 150 * s + u * 520 * s))
        d.line(pts, fill=(90, 90, 100, 255), width=int(48 * s), joint="curve")
        d.line(pts, fill=(140, 140, 155, 255), width=int(20 * s), joint="curve")
        nx, ny = pts[-1]
        part(lay, nx - 60 * s, ny - 10 * s, nx + 60 * s, ny + 40 * s, (70, 70, 80), s, 255, 12 * s)
    img.alpha_composite(lay)
    return (pts[-1] if hose and crack < 0.3 else (cx, cy))


def suck_rings(img, nx, ny, v, rate=2.5, src=(540, 1250)):
    d = ImageDraw.Draw(img)
    for k in range(4):
        u = (v * rate / 4 + k / 4) % 1
        x = src[0] + (nx - src[0]) * u
        y = src[1] + (ny - src[1]) * u
        r = 70 * (1 - u) + 10
        d.ellipse((x - r, y - r * 0.8, x + r, y + r * 0.8), outline=(255, 90, 90, int(200 * (1 - u * 0.6))), width=8)


def pip_shout(v, sid, bgimg, muted=False, puff=0.0):
    img = bgimg
    s, gy = 2.7, 1500
    t0 = S(sid)
    shake = math.sin(v * 70) * 12 if v - t0 < 0.9 and not muted else 0
    char(img, 540 + shake, gy, s, PIP, propeller=v * 40, mood="o", arms_up=1.0)
    d = ImageDraw.Draw(img)
    k = clamp(1 - (v - t0) / 1.2)
    if k > 0 and not muted:
        for j in range(24):
            a = j / 24 * 2 * math.pi
            d.line([(540 + math.cos(a) * 520, 1000 + math.sin(a) * 520), (540 + math.cos(a) * 900, 1000 + math.sin(a) * 900)],
                   fill=(255, 240, 150, int(200 * k)), width=10)
    return img


# ---------------------------------------------------------------- scenes
def sc_morning_sky(v):  # s1-s2
    img = bg("town")
    honks = [wt("s1", "honked"), wt("s2", "once"), wt("s2", "twice")] + [wt("s2", "seconds") + 0.5 * k for k in range(3)]
    crowd(img, [200, 420, 660, 880], GY, 1.0, TOWN, v, face=0)
    for t0 in honks:
        honk_ring(img, 540, 300, v, t0, 1.4, col=(255, 120, 120))
    for i, x in enumerate([200, 420, 660, 880]):  # everyone looks up
        if v > wt("s1", "honked"):
            number_tag(img, "!", x, 980, 70, color=(255, 255, 255), glow=(255, 90, 90),
                       scale=back_out((v - wt("s1", "honked") - i * 0.08) / 0.3))
    return push(img, 1.0 + 0.1 * smooth((v - S("s1")) / 5), 540, 900)


def sc_pip4(v):
    return pip_shout(v, "s4", bg("town"))


def sc_cloud(v):  # s5-s6
    img = bg("town")
    arr = np.asarray(img).astype(np.float32)
    arr[..., :3] *= 0.8
    img = Image.fromarray(arr.astype(np.uint8), "RGBA")
    reveal = smooth((v - wt("s5", "cloud") + 0.3) / 0.8)
    nx, ny = lie_cloud(img, 540, -300 + 650 * reveal, 1.0, v, hose=v > wt("s5", "hose") - 0.3)
    if v > wt("s6", "sucking") - 0.2:
        for src in [(180, 1100), (540, 1150), (900, 1080)]:
            suck_rings(img, nx, ny, v, 2.5, src)
    return img


def sc_liars(v):  # s7
    img = bg("town")
    crowd(img, [160, 360, 720, 920], GY, 1.1, TOWN, v, cheer=0.5 if v > wt("s7", "lying") else 0.0)
    char(img, 540, GY + 30, 1.3, GRANDPA, mood="happy")
    if v > wt("s7", "lying"):
        for i, x in enumerate([160, 360, 540, 720, 920]):
            number_tag(img, "😏" if False else "~", x, 900, 60, color=(255, 255, 255), glow=(180, 120, 255),
                       scale=back_out((v - wt("s7", "lying") - i * 0.06) / 0.3))
    return img


def sc_bakery(v):  # s8
    img = env2("bakery")
    char(img, 380, 1500, 1.6, BAKER, mood="happy", face=1, arms_up=0.4)
    t_s = wt("s8", "summer")
    moldy = smooth((v - t_s) / 0.4)
    col = mix((220, 160, 80), (120, 160, 90), moldy)
    part(img, 520, 1030, 840, 1140, col, 1.4, 255, 40)
    d = ImageDraw.Draw(img)
    if moldy > 0.1:
        rng = np.random.default_rng(2)
        for k in range(14):
            x, y = rng.uniform(540, 820), rng.uniform(1040, 1120)
            d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=(80, 130, 60, int(255 * moldy)))
        for k in range(3):  # stink lines
            age = (v * 1.2 + k / 3) % 1
            x = 600 + k * 90
            d.line([(x, 1010 - age * 200), (x + 20, 960 - age * 200)], fill=(120, 170, 90, int(255 * (1 - age))),
                   width=8)
    if wt("s8", "fresh") <= v < t_s:
        number_tag(img, "✦", 820, 1000, 70, color=(255, 255, 255), glow=(255, 220, 120))
    return img


def sc_weather(v):  # s9-s11
    img = env2("studio")
    char(img, 380, 1600, 1.8, WEATHER, mood="happy", arms_up=0.6 if v > S("s10") else 0.0, face=0.5)
    t_s = wt("s11", "snowing")
    if v > t_s - 0.4:
        d = ImageDraw.Draw(img)
        rng = np.random.default_rng(5)
        k = v - t_s + 0.4
        for j in range(80):
            x = rng.uniform(150, 620)
            y = (rng.uniform(0, 900) + k * rng.uniform(250, 450)) % 900 + 0
            r = rng.uniform(5, 11)
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 230))
        pile = clamp(k / 2.0)
        hy0, cx, cy = head_geo(380, 1600, 1.8)
        d.ellipse((cx - 110, hy0 - 70 * pile - 20, cx + 110, hy0 + 30), fill=(250, 250, 255, 255))
    return img


def sc_mom(v):  # s12-s13
    img = ep1.bg("kitchen")
    char(img, 620, 1520, 1.9, MOM, mood="happy", face=-0.5)
    t_b = wt("s13", "broccoli")
    if v > t_b - 0.2:
        x, y = 360, 1120
        part(img, x - 14, y, x + 14, y + 90, (110, 170, 80), 1.0, 255, 8)
        d = ImageDraw.Draw(img)
        for k in range(5):
            a = -math.pi / 2 + (k - 2) * 0.5
            d.ellipse((x + math.cos(a) * 45 - 40, y + math.sin(a) * 45 - 40, x + math.cos(a) * 45 + 40,
                       y + math.sin(a) * 45 + 40), fill=(70, 150, 70, 255))
    if v > wt("s13", "candy"):
        number_tag(img, "♥", 780, 820, 70, color=(255, 150, 180), glow=(255, 90, 140),
                   scale=back_out((v - wt("s13", "candy")) / 0.3))
    return img


def sc_muted(v):  # s14-s15: Pip shouts, the sound gets sucked away
    img = ep1.bg("kitchen")
    img = pip_shout(v, "s14", img, muted=True)
    nx, ny = lie_cloud(img, 760, -260, 0.9, v, hose=True)
    suck_rings(img, nx, ny, v, 3.0, (540, 1080))
    if v > wt("s15", "squeak"):
        number_tag(img, "…", 540, 560, 120, color=(255, 255, 255), glow=(140, 140, 160),
                   scale=back_out((v - wt("s15", "squeak")) / 0.3))
    return img


def sc_descend(v):  # s16 – the cloud comes down, Victor on top (low angle)
    img = bg("town_dusk")
    k = smooth((v - wt("s16", "cloud") + 0.3) / 2.2)
    cy = -400 + 1150 * k
    top_y = cy - 150
    if v > wt("s16", "victor") - 0.4:
        char(img, 540, top_y + 20, 1.5, VICTOR, mood="happy", arms_up=0.6 if v > wt("s16", "top") else 0)
    lie_cloud(img, 540, cy, 1.0, v, hose=False)
    crowd(img, [130, 330, 750, 950], GY + 250, 1.2, TOWN, v, face=0)
    return img


def sc_law(v):  # s17
    img = bg("town_dusk")
    lie_cloud(img, 540, 1650, 1.3, v, hose=False)
    char(img, 540, 1460, 2.4, VICTOR, mood="happy", arms_up=smooth((v - wt("s17", "law") + 0.2) / 0.4))
    arr = np.asarray(img).astype(np.float32)
    arr[..., :3] *= np.array([0.9, 0.8, 1.05], np.float32)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")


def sc_silent(v):  # s18
    img = bg("town_dusk")
    crowd(img, [160, 360, 720, 920], GY, 1.1, TOWN, v)
    char(img, 540, GY + 30, 1.2, LEO, mood="sad")
    t_b = wt("s18", "birds")
    d = ImageDraw.Draw(img)
    for k in range(3):
        bx = 250 + k * 280
        fall = smooth((v - t_b - k * 0.15) / 0.6)
        by = 420 + fall * 120
        col = (60, 60, 80, 255)
        d.line([(bx - 24, by), (bx, by + 12 * (1 - fall)), (bx + 24, by)], fill=col, width=7)
        if fall > 0.5:
            d.text((bx + 20, by - 50), "♪", font=font(tv.F_BLACK, 40), fill=(255, 255, 255, int(255 * (1 - fall))))
    return img


def puffed_pip(img, x, gy, s, v, puff, shake=0.0):
    char(img, x + shake, gy, s, PIP, propeller=v * 10, mood="n")
    hy0, cx, cy = head_geo(x + shake, gy, s)
    d = ImageDraw.Draw(img)
    r = (18 + 52 * puff) * s
    for side in (-1, 1):
        ccx = cx + side * (30 + 20 * puff) * s
        ccy = cy + 26 * s
        d.ellipse((ccx - r, ccy - r * 0.9, ccx + r, ccy + r * 0.9), fill=PIP["skin"] + (255,))
        d.ellipse((ccx - r * 0.5, ccy - r * 0.2, ccx + r * 0.5, ccy + r * 0.4), fill=(255, 130, 130, 160))
    d.line([(cx - 8 * s, cy + 26 * s), (cx + 8 * s, cy + 26 * s)], fill=(30, 26, 34, 255), width=max(2, int(4 * s)))


def sc_cheeks(v):  # s19-s20
    img = bg("town_dusk")
    puff = smooth((v - wt("s19", "cheeks") + 0.2) / 3.5)
    shake = math.sin(v * 60) * 6 * smooth((v - S("s20")) / 1.5)
    puffed_pip(img, 540, 1500, 2.6, v, puff, shake)
    return img


def sc_ears(v):  # s21
    img = bg("town_dusk")
    char(img, 300, 1520, 1.9, LEO, face=1, mood="o", arms_up=smooth((v - wt("s21", "ears") + 0.1) / 0.3) * 0.7)
    puffed_pip(img, 790, 1540, 1.55, v, 1.0, math.sin(v * 60) * 5)
    return img


def sc_mega(v):  # s22
    img = bg("town_dusk")
    t_h = wt("s22", "honker")
    if v < t_h - 0.05:
        puffed_pip(img, 540, 1500, 2.7, v, 1.0, math.sin(v * 70) * 8)
        return img
    img = pip_shout(v, "s22", img)
    for k in range(4):
        honk_ring(img, 540, 900, v, t_h + k * 0.12, 3.0, col=(255, 230, 80))
    return img


def sc_crack(v):  # s23
    img = bg("town")
    t_c = wt("s23", "cracked")
    t_o = wt("s23", "once")
    crack = smooth((v - t_c) / 0.5)
    lie_cloud(img, 540, 650, 1.1, v, hose=False, crack=crack)
    if crack > 0:
        d = ImageDraw.Draw(img)
        d.line([(540, 400), (510, 560), (570, 650), (520, 800), (560, 900)], fill=(255, 240, 120, 255),
               width=int(4 + 14 * crack))
    if v > t_o - 0.2:
        for k in range(10):
            honk_ring(img, 540 + (k - 5) * 80, 650, v, t_o - 0.2 + k * 0.08, 1.6, col=(255, 90, 90))
    return img


def sc_fountain(v):  # s24
    img = bg("town")
    rng = np.random.default_rng(7)
    d = ImageDraw.Draw(img)
    for k in range(22):  # honk rain
        x = rng.uniform(0, W)
        y = (rng.uniform(0, H) + (v - S("s24")) * rng.uniform(500, 800)) % (H + 200) - 100
        d.ellipse((x - 26, y - 20, x + 26, y + 20), outline=(255, 90, 90, 220), width=7)
    # fountain (back), Victor, then the basin front so he ends up legs-up in the water
    part(img, 500, 1180, 580, 1420, (200, 200, 210), 1.0, 255, 16)
    part(img, 230, 1390, 850, 1440, (90, 170, 230), 1.0, 255, 20)
    t_f = wt("s24", "fountain")
    t_fell = wt("s24", "fell")
    fall = smooth((v - t_fell) / max(0.3, t_f - t_fell + 0.15)) ** 2
    if fall < 1:
        char_rot(img, 540, -250 + (1300 + 250) * fall, 1.0, VICTOR, 180 * fall, mood="o")
    else:
        wig = math.sin(v * 14) * 6
        char_rot(img, 540, 1300, 1.0, VICTOR, 180 + wig, mood="o")
    part(img, 230, 1420, 850, 1720, (190, 190, 200), 1.0, 255, 30)
    if v > t_f:
        k = (v - t_f) / 0.9
        if k < 1:
            for j in range(18):
                a = math.pi + j / 17 * math.pi
                r = 60 + 380 * k
                px, py = 540 + math.cos(a) * r, 1410 + math.sin(a) * r * 0.9 + 600 * k * k
                d.ellipse((px - 14, py - 14, px + 14, py + 14), fill=(120, 200, 255, int(255 * (1 - k))))
    return img


def sc_finale(v):  # s25-s26
    img = bg("town")
    t0 = S("s26")
    lift = smooth((v - t0 + 0.2) / 0.5)
    crowd(img, [100, 280, 800, 980], GY + 80, 1.0, TOWN, v, cheer=1.0)
    char(img, 430, GY - 160 * lift, 1.3, LEO, mood="happy", arms_up=lift)
    char(img, 650, GY - 220 * lift, 1.0, PIP, propeller=v * 40, mood="happy", arms_up=lift)
    rng = np.random.default_rng(8)
    d = ImageDraw.Draw(img)
    for k in range(80):
        x = rng.uniform(0, W) + math.sin(v * 2 + k) * 30
        y = (rng.uniform(0, H) + (v - S("s25")) * 350 * rng.uniform(0.6, 1.2)) % H
        c = [(255, 90, 90), (90, 180, 255), (255, 220, 60), (120, 220, 120)][k % 4]
        d.rectangle((x, y, x + 14, y + 22), fill=c + (255,))
    return img


def sc_bedroom(v):  # s27
    img = env2("bedroom")
    part(img, 80, 1300, 760, 1450, (110, 70, 50), 1.0, 255, 14)        # bed
    part(img, 120, 1240, 720, 1320, (90, 120, 200), 1.0, 255, 20)      # blanket
    char(img, 300, 1330, 1.1, LEO, mood="n", face=1)
    part(img, 120, 1240, 720, 1320, (90, 120, 200), 1.0, 255, 20)      # blanket over Leo
    char(img, 820, 1520, 1.5, MOM, mood="n", face=-1)
    return push(img, 1.0 + 0.06 * smooth((v - S("s27")) / 2), 540, 1100)


def sc_secret(v):  # s28
    img = env2("bedroom")
    t_n = wt("s28", "nose")
    s = 3.2
    char(img, 540, 1600, s, MOM, mood="sad" if v > wt("s28", "never") else "n")
    arr = np.asarray(img).astype(np.float32)
    dim = 1 - 0.25 * smooth((v - t_n) / 0.6)
    arr[..., :3] *= dim
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    if v > t_n:  # Leo's nose glows faintly in the corner
        k = smooth((v - t_n) / 0.6)
        number_tag(img, "●", 150, 300, 50, color=(255, 210, 120), glow=(255, 170, 40), alpha=k * (0.6 + 0.4 * math.sin(v * 6)))
    return push(img, 1.0 + 0.12 * smooth((v - S("s28")) / 3), 540, 900)


def sc_endcard(v):
    img = ep1.bg("dark")
    t0 = TL["duration"]
    char(img, 380, 1650, 1.25, LEO, mood="happy", arms_up=0.5 + 0.5 * math.sin(v * 6))
    char(img, 700, 1650, 1.0, PIP, propeller=v * 30, mood="happy", arms_up=0.5 + 0.5 * math.sin(v * 6 + 1))
    number_tag(img, "Follow", 540, 520, 150, color=(255, 255, 255), glow=(255, 80, 80), scale=back_out((v - t0) / 0.45))
    number_tag(img, "for Episode 3", 540, 700, 110, color=(255, 222, 50), glow=(255, 140, 30),
               scale=back_out((v - t0 - 0.2) / 0.45))
    return img


SCENES = [
    (0.0, sc_morning_sky, "day"), (S("s4") - 0.05, sc_pip4, "pop"), (S("s5") - 0.15, sc_cloud, "villain"),
    (S("s7") - 0.15, sc_liars, "day"), (S("s8") - 0.15, sc_bakery, "warm"), (S("s9") - 0.15, sc_weather, "pop"),
    (S("s12") - 0.15, sc_mom, "warm"), (S("s14") - 0.05, sc_muted, "warm"), (S("s16") - 0.15, sc_descend, "villain"),
    (S("s17") - 0.1, sc_law, "villain"), (S("s18") - 0.15, sc_silent, "villain"), (S("s19") - 0.15, sc_cheeks, "pop"),
    (S("s21") - 0.1, sc_ears, "villain"), (S("s22") - 0.05, sc_mega, "pop"), (S("s23") - 0.1, sc_crack, "day"),
    (S("s24") - 0.1, sc_fountain, "day"), (S("s25") - 0.1, sc_finale, "pop"), (S("s27") - 0.2, sc_bedroom, "night"),
    (S("s28") - 0.1, sc_secret, "night"), (TL["duration"], sc_endcard, "pop"),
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


# ---------------------------------------------------------------- audio
SR = 44100
MUSIC = os.environ.get("MUSIC", "bouncy")   # bouncy | slowed | none


def reverb(x, seconds=2.8, wet=0.55, seed=3):
    """Simple FFT convolution reverb with a decaying-noise impulse response."""
    rng = np.random.default_rng(seed)
    ln = int(seconds * SR)
    ir = rng.normal(0, 1, ln) * np.exp(-np.arange(ln) / SR * (6.9 / seconds))
    ir = np.convolve(ir, np.ones(8) / 8, mode="same")          # darker tail
    ir /= np.sqrt((ir ** 2).sum())
    m = len(x) + ln
    nfft = 1 << (m - 1).bit_length()
    y = np.fft.irfft(np.fft.rfft(x, nfft) * np.fft.rfft(ir, nfft), nfft)[:len(x)]
    return x * (1 - wet) + y * wet * 1.6


def slowed_bed(n):
    """Original slowed + reverb style bed: slow dreamy chords, sub bass, soft beat, crackle."""
    rng = np.random.default_rng(11)
    bed = np.zeros(n)
    bpm = 68
    beat = 60 / bpm
    chords = [(57, 60, 64, 67), (53, 57, 60, 64), (48, 52, 55, 59), (52, 55, 59, 62)]  # Am7 Fmaj7 Cmaj7 Em7

    def put(sig, t0, g):
        i0 = int(t0 * SR)
        e = min(n, i0 + len(sig))
        if 0 <= i0 < e:
            bed[i0:e] += sig[: e - i0] * g

    def keys(f, dur):
        t = np.arange(int(dur * SR)) / SR
        w = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t) * np.exp(-t * 3) + 0.1 * np.sin(6 * np.pi * f * t)
        return w * np.exp(-t * 0.9) * np.clip(t / 0.03, 0, 1) * (1 + 0.004 * np.sin(2 * np.pi * 5 * t))

    t, k = 0.0, 0
    while t < n / SR:
        ch = chords[k % 4]
        for j, m in enumerate(ch):
            put(keys(hz(m - 2), beat * 8), t + j * 0.03, 0.05)     # a whole tone down = "slowed" feel
        put(tone(hz(ch[0] - 26), beat * 7.5, "sine", 0.4), t, 0.12)
        for b in range(8):
            tb = t + b * beat
            if b % 4 == 0:
                put(tone(50, 0.4, "sine", 9) * 2, tb, 0.10)
            if b % 4 == 2:
                ln = int(0.25 * SR)
                put(np.convolve(rng.normal(0, 1, ln), np.ones(25) / 25, mode="same") * np.exp(-np.arange(ln) / SR * 14) * 3,
                    tb, 0.05)
            if b in (1, 3, 5, 7):
                put(keys(hz(ch[(b // 2) % 4] + 10), beat * 1.5), tb + beat * 0.5, 0.018)
        t += beat * 8
        k += 1
    crackle = (rng.random(n) > 0.9993) * rng.normal(0, 1, n) * 0.25 + rng.normal(0, 0.004, n)
    bed = np.convolve(bed, np.ones(6) / 6, mode="same")                                  # soften the highs
    return reverb(bed) + crackle * 0.4


def make_audio(path):
    n = int(DUR * SR)
    out = np.zeros(n)
    rng = np.random.default_rng(1)

    def add(sig, t0, g, buf=None):
        b = out if buf is None else buf
        i0 = int(t0 * SR)
        if i0 < 0:
            sig, i0 = sig[-i0:], 0
        e = min(n, i0 + len(sig))
        if e > i0:
            b[i0:e] += sig[: e - i0] * g

    beat = 60 / 116
    prog = [(48, 52, 55), (55, 59, 62), (57, 60, 64), (53, 57, 60)]
    villain = (S("s16") - 0.2, S("s19") - 0.1)
    tension = (S("s19") - 0.1, wt("s22", "honker"))
    mus = np.zeros(n)
    tb, k = 0.0, 0
    while tb < DUR:
        ch = prog[(k // 4) % 4]
        if villain[0] <= tb < villain[1]:
            if k % 2 == 0:
                vm = [45, 44, 43, 44][(k // 2) % 4]
                add(tone(hz(vm - 12), beat * 1.9, "saw", 1.5), tb, 0.09, mus)
        elif tension[0] <= tb < tension[1]:
            add(tone(55, 0.2, "sine", 14) * 2, tb, 0.14, mus)                           # heartbeat
            add(tone(hz(57 + int((tb - tension[0]) * 2)), beat * 0.9, "square", 4), tb, 0.02, mus)
        else:
            add(tone(hz(ch[0] - 24), beat * 0.9, "saw", 5), tb, 0.10, mus)
            if k % 2 == 1:
                add(tone(hz(ch[0] - 12), beat * 0.5, "saw", 9), tb + beat * 0.5, 0.06, mus)
            for m in ch:
                add(tone(hz(m + 12), beat * 0.4, "square", 12), tb + beat * 0.5, 0.025, mus)
            add(rng.normal(0, 1, int(0.04 * SR)) * np.exp(-np.arange(int(0.04 * SR)) / 300), tb + beat * 0.5, 0.05, mus)
            if k % 2 == 0:
                add(tone(55, 0.25, "sine", 18) * 2, tb, 0.12, mus)
            if k % 4 in (0, 2):
                add(tone(hz([72, 74, 76, 79, 76, 74, 72, 67][k % 8]), beat * 0.8, "sine", 7), tb, 0.05, mus)
        tb += beat
        k += 1
    gate = np.ones(n)
    for a, b in [(wt("s1", "honked") - 0.05, wt("s1", "honked") + 0.6), (S("s18"), E("s18") + 0.3),
                 (wt("s22", "honker") - 0.4, wt("s22", "honker") + 0.6), (S("s27") - 0.2, TL["duration"])]:
        gate[int(a * SR):int(b * SR)] = 0
    gate = np.convolve(gate, np.ones(int(0.08 * SR)) / (0.08 * SR), mode="same")
    if MUSIC == "slowed":
        mus = slowed_bed(n) * 0.9
    if MUSIC != "none":
        out += mus * gate

    def whoosh(t0, g=0.06):
        ln = int(0.3 * SR)
        add(np.convolve(rng.normal(0, 1, ln), np.ones(10) / 10, mode="same") * np.sin(np.linspace(0, np.pi, ln)) ** 2,
            t0 - 0.2, g)

    def thud(t0, g=0.3):
        tt = np.arange(int(0.35 * SR)) / SR
        add(np.sin(2 * np.pi * (90 * np.exp(-tt * 9) + 40) * tt) * np.exp(-tt * 9), t0, g)

    def bell(t0, f=1568, g=0.08):
        add(tone(f, 0.8, "sine", 5), t0, g)
        add(tone(f * 2.76, 0.4, "sine", 9), t0, g * 0.5)

    for st, _, _ in SCENES[1:]:
        whoosh(st)
    for t0 in [wt("s1", "honked"), wt("s2", "once"), wt("s2", "twice")] + [wt("s2", "seconds") + 0.5 * j for j in range(3)]:
        add(honk(0.4, 250), t0, 0.3)
    for sid in ("s4", "s26"):
        thud(S(sid), 0.2)
    ln = int((E("s6") - wt("s6", "sucking") + 0.6) * SR)                                # vacuum
    vac = np.convolve(rng.normal(0, 1, ln), np.ones(30) / 30, mode="same") * 3
    add(vac * np.clip(np.arange(ln) / SR / 0.3, 0, 1), wt("s6", "sucking") - 0.2, 0.06)
    add(honk(0.5, 220), wt("s8", "summer"), 0.0)
    thud(wt("s8", "summer"), 0.15)
    bell(wt("s10", "sunny"), 1318, 0.06)
    bell(wt("s11", "snowing"), 2093, 0.05)
    bell(wt("s13", "candy"), 1568, 0.05)
    add(tone(hz(45), 1.4, "saw", 2.5), wt("s17", "law"), 0.08)                         # sting
    add(tone(hz(51), 1.4, "saw", 2.5), wt("s17", "law"), 0.08)
    for j in range(3):
        thud(wt("s18", "birds") + 0.3 + j * 0.15, 0.08)
    ln = int((S("s21") - wt("s19", "cheeks")) * SR)                                    # inflating balloon squeak
    tt = np.arange(ln) / SR
    add(np.sin(2 * np.pi * (300 + 500 * tt / tt[-1]) * tt) * 0.4 * (0.5 + 0.5 * np.sin(tt * 30)), wt("s19", "cheeks"), 0.03)
    th = wt("s22", "honker")
    add(honk(1.4, 150, 1.8), th, 0.5)                                                  # mega shout boost
    thud(th, 0.5)
    tc = wt("s23", "cracked")
    ln = int(0.6 * SR)
    add(rng.normal(0, 1, ln) * np.exp(-np.arange(ln) / SR * 6), tc, 0.2)               # crack
    for j in range(16):
        add(honk(0.25, 260 + (j % 5) * 40), wt("s23", "once") + j * 0.12, 0.2)
    for j in range(10):
        add(honk(0.2, 300 + (j % 4) * 30), S("s24") + j * 0.3, 0.08)
    tf = wt("s24", "fountain")
    ln = int(0.8 * SR)
    add(np.convolve(rng.normal(0, 1, ln), np.ones(6) / 6, mode="same") * np.exp(-np.arange(ln) / SR * 4), tf, 0.25)
    for j in range(4):
        bell(S("s26") + j * 0.06, 1046 * 2 ** (j * 4 / 12), 0.06)
    for j, m in enumerate([76, 72, 69, 64]):                                           # music-box ending
        add(tone(hz(m + 12), 1.2, "sine", 3), S("s27") + j * 0.6, 0.05)
    add(tone(hz(40), 2.0, "saw", 1.5), wt("s28", "nose"), 0.1)
    bell(wt("s28", "nose") + 0.1, 880, 0.08)
    for j, m in enumerate([72, 76, 79, 84]):
        add(tone(hz(m), 0.6, "square", 6), TL["duration"] + 0.1 + j * 0.09, 0.05)

    with wave.open(os.path.join(HERE, "voice.wav")) as wf:
        vo = np.frombuffer(wf.readframes(wf.getnframes()), np.int16).astype(np.float64) / 32767
    voice = np.zeros(n)
    voice[:min(n, len(vo))] = vo[:min(n, len(vo))]
    a, b = int(S("s14") * SR), int((E("s14") + 0.1) * SR)                               # muffled Pip (sucked away)
    voice[a:b] = np.convolve(voice[a:b], np.ones(40) / 40, mode="same") * 0.45
    lvl = np.convolve(np.abs(voice), np.ones(int(0.25 * SR)) / (0.25 * SR), mode="same")
    duck = 1 - 0.5 * np.clip(lvl / 0.05, 0, 1)
    mixd = (out * duck * 0.8 + voice) * np.clip((DUR - np.arange(n) / SR) / 0.6, 0, 1)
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
    wav, tmp, mp4 = (os.path.join(HERE, x) for x in ("mix.wav", "tmp.mp4", "episode2.mp4"))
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
