"""In this town... Episode 1: The Honk  (1080x1920, 30 fps)

Original world and cast, glossy blocky 3D look drawn with PIL/numpy, synthesized music + SFX,
multi-voice narration from ElevenLabs (gen_voice.py -> voice.wav + timeline.json).
Run:  python3 ep1.py                -> episode1.mp4
      python3 ep1.py --still 3 17   (test frames)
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
sys.path.insert(0, os.path.join(HERE, "..", "town"))
import town_video as tv  # noqa: E402  shared renderer: shaded parts, characters, glow numbers, fonts
from town_video import (F_ROUND, back_out, clamp, contact_shadow, draw_char, font, mix, number_tag,  # noqa: E402
                        part, smooth)

W, H, FPS = 1080, 1920, 30
TL = json.load(open(os.path.join(HERE, "timeline.json")))
SEG = {s["id"]: s for s in TL["segments"]}
END_CARD = 3.2
DUR = round(TL["duration"] + END_CARD, 2)
N = int(DUR * FPS)
GY = 1390


def S(sid):
    return SEG[sid]["start"]


def E(sid):
    return SEG[sid]["end"]


def word_t(sid, word, nth=0):
    """Start time of the nth word in segment sid that starts with `word` (case-insensitive)."""
    k = 0
    for w, st, en in SEG[sid]["words"]:
        if w.lower().strip('".,!?…').startswith(word.lower()):
            if k == nth:
                return st
            k += 1
    raise KeyError((sid, word, nth))


# ---------------------------------------------------------------- cast
LEO = dict(skin=(241, 194, 150), shirt=(30, 175, 170), pants=(40, 55, 85), hair=(115, 72, 40))
PIP = dict(skin=(250, 215, 180), shirt=(255, 205, 40), pants=(70, 95, 170), hair=(225, 125, 60))
VICTOR = dict(skin=(235, 200, 175), shirt=(115, 40, 160), pants=(85, 25, 115), hair=(205, 205, 215),
              tie=(235, 235, 245))
MOM = dict(skin=(198, 140, 100), shirt=(240, 120, 150), pants=(95, 70, 115), hair=(45, 28, 22), bun=True)
TEACHER = dict(skin=(160, 110, 80), shirt=(95, 165, 105), pants=(60, 55, 50), hair=(40, 30, 25), glasses=True)
GRANDPA = dict(skin=(240, 205, 175), shirt=(160, 125, 90), pants=(95, 85, 75), hair=(232, 232, 236), glasses=True)
TOWN = tv.NPCS


def head_geo(x, gy, s, phase=None, face=0.0):
    bob = abs(math.sin(phase)) * 6 * s if phase is not None else 0.0
    hy0 = gy - 306 * s - bob
    cx = x + face * 10 * s
    cy = hy0 + 58.2 * s
    return hy0, cx, cy


def char(img, x, gy, s, L, nose=0.0, clip=False, spiky=False, propeller=None, **kw):
    """draw_char + nose (glows red while honking), optional nose clip, spiky hair, propeller beanie."""
    phase, face = kw.get("phase"), kw.get("face", 0.0)
    top = draw_char(img, x, gy, s, L, **kw)
    hy0, cx, cy = head_geo(x, gy, s, phase, face)
    d = ImageDraw.Draw(img)
    if spiky:
        for k in range(6):
            bx = x - 50 * s + k * 20 * s
            d.polygon([(bx - 12 * s, hy0 - 4 * s), (bx + 4 * s, hy0 - 52 * s - (k % 2) * 18 * s), (bx + 14 * s, hy0 - 4 * s)],
                      fill=L["hair"] + (255,))
    if propeller is not None:
        part(img, x - 44 * s, hy0 - 30 * s, x + 44 * s, hy0 + 6 * s, (230, 60, 70), s, 255, 18 * s)
        d.rectangle((x - 3 * s, hy0 - 52 * s, x + 3 * s, hy0 - 28 * s), fill=(60, 60, 70, 255))
        span = 46 * s * abs(math.cos(propeller))
        d.rounded_rectangle((x - span, hy0 - 58 * s, x + span, hy0 - 48 * s), 4 * s, fill=(70, 150, 255, 255))
    ny = cy + 8 * s
    base = tuple(int(v * 0.9) for v in L["skin"])
    col = mix(base, (255, 40, 50), clamp(nose))
    if nose > 0.05:
        glow = Image.new("RGBA", (int(120 * s) + 2, int(120 * s) + 2), (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse((20 * s, 20 * s, 100 * s, 100 * s), fill=(255, 60, 60, int(200 * nose)))
        img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(14 * s)), dest=(int(cx - 60 * s), int(ny - 60 * s)))
    part(img, cx - 9 * s, ny - 7 * s, cx + 9 * s, ny + 8 * s, col, s, 255, 6 * s, depth=False)
    if clip:
        part(img, cx - 14 * s, ny - 4 * s, cx + 14 * s, ny + 5 * s, (200, 205, 215), s, 255, 3 * s)
        d.line([(cx - 10 * s, ny - 3 * s), (cx + 2 * s, ny - 3 * s)], fill=(255, 255, 255, 255), width=max(1, int(2 * s)))
    return top


def char_rot(img, x, gy, s, L, angle, **kw):
    if abs(angle) < 0.5:
        return char(img, x, gy, s, L, **kw)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    top = char(lay, x, gy, s, L, **kw)
    img.alpha_composite(lay.rotate(angle, center=(x, gy), resample=Image.BILINEAR))
    return top


def honk_amount(v, times, length=0.45):
    a = 0.0
    for t0 in times:
        if t0 <= v < t0 + length:
            a = max(a, 1 - (v - t0) / length)
    return a


def honk_ring(img, cx, cy, v, t0, s=1.0, col=(255, 80, 80)):
    dt = v - t0
    if 0 <= dt < 0.5:
        d = ImageDraw.Draw(img)
        for k in range(2):
            r = (40 + 500 * (dt - k * 0.08)) * s
            if r > 0:
                a = int(220 * (1 - dt / 0.5))
                d.ellipse((cx - r, cy - r * 0.8, cx + r, cy + r * 0.8), outline=col + (a,), width=max(2, int(10 * s)))


# ---------------------------------------------------------------- environments (static, blurred, cached)
_env = {}


def gradient(top, bot):
    ys = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    a = np.array(top, np.float32) + (np.array(bot, np.float32) - np.array(top, np.float32)) * ys
    return Image.fromarray(np.repeat(a, W, 1).astype(np.uint8)).convert("RGBA")


def env(name):
    if name in _env:
        return _env[name]
    if name in ("town", "town_dusk"):
        img, _, _ = tv.town_view(1700 if name == "town" else 2500)
        if name == "town_dusk":
            arr = np.asarray(img).astype(np.float32)
            arr[..., :3] *= np.array([0.95, 0.85, 1.0], np.float32)
            img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
        _env[name] = img
        return img
    if name == "kitchen":
        img = gradient((250, 225, 190), (235, 200, 160))
        d = ImageDraw.Draw(img)
        part(img, 40, 300, 1040, 700, (150, 200, 210), 1.0, 255, 20)          # upper cabinets
        for x in range(60, 1040, 245):
            part(img, x, 320, x + 225, 680, (165, 215, 222), 1.0, 255, 16)
            d.rounded_rectangle((x + 100, 600, x + 125, 640), 6, fill=(230, 230, 235, 255))
        part(img, 740, 760, 1040, 1390, (235, 235, 240), 1.0, 255, 24)         # fridge
        d.line([(760, 1000), (1020, 1000)], fill=(190, 190, 200, 255), width=6)
        part(img, 0, 1080, 740, 1390, (190, 140, 100), 1.0, 255, 16)          # counter
        part(img, 0, 1050, 740, 1100, (240, 235, 225), 1.0, 255, 10)
        d.rectangle((0, 1390, W, H), fill=(205, 165, 125, 255))
        for x in range(0, W, 160):
            d.line([(x, 1390), (x - 120, H)], fill=(185, 145, 108, 255), width=5)
        part(img, 120, 820, 360, 1040, (255, 250, 220), 1.0, 255, 10)          # window
        img = img.filter(ImageFilter.GaussianBlur(6))
    elif name == "class":
        img = gradient((235, 215, 175), (215, 190, 150))
        d = ImageDraw.Draw(img)
        part(img, 140, 330, 940, 820, (60, 110, 85), 1.0, 255, 14)           # chalkboard
        d.rectangle((140, 820, 940, 850), fill=(150, 110, 70, 255))
        for k, txt in enumerate(["2 + 2 = ?", "quiz today"]):
            d.text((210, 420 + k * 130), txt, font=font(F_ROUND, 80), fill=(235, 240, 235, 220))
        d.rectangle((0, 1240, W, H), fill=(170, 120, 80, 255))
        for x in range(0, W, 140):
            d.line([(x, 1240), (x - 90, H)], fill=(150, 104, 68, 255), width=5)
        img = img.filter(ImageFilter.GaussianBlur(5))
    elif name == "porch":
        img = gradient((190, 210, 230), (250, 230, 200))
        d = ImageDraw.Draw(img)
        for x in range(0, W, 90):
            part(img, x, 200, x + 86, 1300, (175, 120, 80) if (x // 90) % 2 else (185, 128, 86), 1.0, 255, 4,
                 depth=False)
        part(img, 560, 420, 920, 820, (255, 240, 190), 1.0, 255, 10)          # window
        d.line([(740, 420), (740, 820)], fill=(120, 80, 50, 255), width=16)
        d.rectangle((0, 1300, W, H), fill=(140, 95, 60, 255))
        for k in range(4):
            part(img, 60 + k * 30, 1120 - k * 40, 140 + k * 30, 1300, (90, 160, 90), 1.0, 255, 20)
        img = img.filter(ImageFilter.GaussianBlur(5))
    elif name == "road":
        img = gradient((120, 70, 140), (250, 170, 120))
        d = ImageDraw.Draw(img)
        d.polygon([(0, 1100), (W, 1100), (W, H), (0, H)], fill=(90, 120, 80, 255))
        d.polygon([(470, 1100), (610, 1100), (W + 500, H), (-500, H)], fill=(60, 60, 70, 255))
        for k in range(8):
            y0 = 1100 + (k / 8) ** 1.8 * 820
            y1 = 1100 + ((k + 0.5) / 8) ** 1.8 * 820
            wd = 4 + 30 * (k / 8)
            d.polygon([(540 - wd, y0), (540 + wd, y0), (540 + wd * 1.3, y1), (540 - wd * 1.3, y1)],
                      fill=(240, 210, 90, 255))
        for side in (-1, 1):
            for k in range(5):
                tx = 540 + side * (300 + k * 160)
                ty = 1120 + k * 60
                sz = 90 + k * 50
                part(img, tx - sz * 0.15, ty - sz * 1.4, tx + sz * 0.15, ty, (90, 60, 40), 1.0, 255, 6)
                part(img, tx - sz / 2, ty - sz * 2.4, tx + sz / 2, ty - sz * 1.2, (60, 130, 70), 1.0, 255, 20)
        img = img.filter(ImageFilter.GaussianBlur(5))
    elif name == "night":
        img = gradient((8, 10, 35), (40, 40, 90))
        d = ImageDraw.Draw(img)
        rng = np.random.default_rng(3)
        for _ in range(160):
            x, y, r = rng.uniform(0, W), rng.uniform(0, 1500), rng.uniform(1, 3.5)
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 240, int(rng.uniform(120, 255))))
        d.ellipse((700, 260, 900, 460), fill=(250, 245, 220, 255))
        for k in range(5):
            cx, cy = 100 + k * 230, 1450 + (k % 2) * 80
            for j in range(4):
                d.rounded_rectangle((cx + j * 60 - 90, cy - 50 - (j % 2) * 30, cx + j * 60 + 90, cy + 60), 30,
                                    fill=(70, 75, 130, 255))
        img = img.filter(ImageFilter.GaussianBlur(2))
    elif name == "dark":
        img = gradient((30, 20, 45), (12, 10, 20))
    _env[name] = img
    return img


def bg(name):
    return env(name).copy()


def push(img, z, fx=540, fy=1100):
    if z <= 1.001:
        return img
    cw, ch = W / z, H / z
    x0 = min(max(0, fx - cw / 2), W - cw)
    y0 = min(max(0, fy - ch / 2), H - ch)
    return img.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((W, H), Image.BICUBIC)


def big_text(img, txt, y, size, col, a=1.0, sc=1.0):
    number_tag(img, txt, 540, y, size, color=col, glow=(0, 0, 0), alpha=a, scale=sc)


# ---------------------------------------------------------------- shared timing helpers
HONK_SFX = []  # filled at import below: (time, kind)


def crowd(img, xs, gy, s, people, v, cheer=0.0, face=0.0, start=0):
    for i, x in enumerate(xs):
        L = people[(i + start) % len(people)]
        jump = abs(math.sin(v * 9 + i)) * 30 * cheer
        char(img, x, gy - jump, s, L, face=face, mood="happy" if cheer > 0.3 else "n", arms_up=cheer)


# ---------------------------------------------------------------- scenes
def sc_square(v):  # s1
    img = bg("town")
    t_h = word_t("s1", "honks")
    crowd(img, [150, 330, 750, 930], GY + 20, 1.0, TOWN, v)
    honk = honk_amount(v, [t_h])
    top = char(img, 540, GY, 1.25, TOWN[5], nose=honk, mood="o" if v > t_h else "n")
    hy0, cx, cy = head_geo(540, GY, 1.25)
    honk_ring(img, cx, cy + 10, v, t_h, 1.25)
    return push(img, 1.0 + 0.12 * smooth((v - S("s1")) / 3), 540, 1150)


def sc_nose(v):  # s2
    img = bg("town")
    s = 3.6
    gy = 1720
    t_h = word_t("s2", "horn")
    honk = max(0.35, honk_amount(v, [t_h, word_t("s2", "time")]))
    char(img, 540, gy, s, TOWN[5], nose=honk, mood="sad")
    hy0, cx, cy = head_geo(540, gy, s)
    honk_ring(img, cx, cy + 30, v, t_h, 1.6)
    honk_ring(img, cx, cy + 30, v, word_t("s2", "time"), 1.6)
    return img


def sc_leo(v):  # s3
    img = bg("town")
    s = 1.9
    gy = 1520
    top = char(img, 540, gy, s, LEO, mood="happy" if v > word_t("s3", "never") else "n",
               arms_up=0.0)
    t_o = word_t("s3", "once")
    if v > t_o - 0.1:
        k = back_out((v - t_o) / 0.35)
        for j in range(6):
            a = j / 6 * 2 * math.pi + v
            number_tag(img, "✦", 540 + math.cos(a) * 230, 900 + math.sin(a) * 180, 60, color=(255, 255, 220),
                       glow=(255, 220, 90), scale=k)
    return push(img, 1.0 + 0.06 * smooth((v - S("s3")) / 3), 540, 1200)


def sc_pip_intro(v):  # s4-s5
    img = bg("town")
    char(img, 330, GY + 60, 1.45, LEO, face=1, mood="happy")
    t_p = word_t("s4", "pip")
    pop = back_out((v - t_p + 0.15) / 0.45)
    y = GY + 60 + (1 - pop) * 700
    tiny = v > word_t("s4", "tiny") - 0.05
    char(img, 760, y, 0.95, PIP, propeller=v * 25, mood="happy" if v < word_t("s4", "loud") else "o",
         arms_up=0.8 if v > word_t("s4", "loud") else 0.0, face=-1)
    if tiny and v < word_t("s4", "loud"):
        number_tag(img, "↓", 760, y - 420, 80, color=(255, 255, 255), glow=(255, 200, 60))
    return img


def pip_shout(v, sid, bgname):
    img = bg(bgname)
    s = 2.7
    gy = 1500
    t0 = S(sid)
    shake = math.sin(v * 70) * 12 if v - t0 < 0.9 else 0
    jump = abs(math.sin((v - t0) * 8)) * 40 if v - t0 < 0.8 else 0
    char(img, 540 + shake, gy - jump, s, PIP, propeller=v * 40, mood="o", arms_up=1.0)
    # speed lines
    d = ImageDraw.Draw(img)
    k = clamp(1 - (v - t0) / 1.2)
    if k > 0:
        for j in range(24):
            a = j / 24 * 2 * math.pi
            r0, r1 = 520, 900
            d.line([(540 + math.cos(a) * r0, 1000 + math.sin(a) * r0), (540 + math.cos(a) * r1, 1000 + math.sin(a) * r1)],
                   fill=(255, 240, 150, int(200 * k)), width=10)
    return img


def sc_pip6(v):
    return pip_shout(v, "s6", "town")


def sc_kitchen(v):  # s7-s8
    img = bg("kitchen")
    char(img, 300, 1500, 1.5, LEO, spiky=True, face=1, mood="o" if v < S("s8") else "happy")
    t_l = word_t("s8", "love")
    char(img, 760, 1460, 1.7, MOM, face=-1, mood="happy" if v > S("s8") - 0.3 else "n")
    if v > t_l:
        d = ImageDraw.Draw(img)
        hy0, cx, cy = head_geo(760, 1460, 1.7, face=-1)
        d.line([(cx - 60, cy - 70), (cx - 30, cy - 50)], fill=(80, 160, 230, 255), width=8)  # sweat drop
        d.ellipse((cx - 72, cy - 60, cx - 52, cy - 30), fill=(120, 190, 250, 255))
    return push(img, 1.0 + 0.08 * smooth((v - S("s7")) / 4), 560, 1150)


def sc_mom_nose(v):  # s9
    img = bg("kitchen")
    s = 3.4
    gy = 1660
    t_h = S("s9")
    char(img, 540, gy, s, MOM, nose=honk_amount(v, [t_h], 0.6), mood="happy")
    hy0, cx, cy = head_geo(540, gy, s)
    honk_ring(img, cx, cy + 30, v, t_h, 1.6)
    return img


def sc_pip10(v):
    return pip_shout(v, "s10", "kitchen")


def sc_class(v):  # s11-s12
    img = bg("class")
    t_e = word_t("s12", "easy")
    top = char(img, 540, 1400, 1.55, TEACHER, mood="happy", arms_up=0.5 if v > S("s12") else 0)
    if v > S("s12") - 0.2:  # test paper
        part(img, 640, 980, 800, 1180, (250, 250, 245), 1.0, 255, 6)
        d = ImageDraw.Draw(img)
        for k in range(5):
            d.line([(660, 1010 + k * 30), (780, 1010 + k * 30)], fill=(120, 120, 140, 255), width=5)
        d.text((660, 1120), "A+", font=font(F_ROUND, 44), fill=(220, 40, 40, 255))
    for i, x in enumerate([150, 930]):
        char(img, x, 1800, 1.3, TOWN[i + 2], face=0)
    if v > t_e:
        number_tag(img, "✓", 700, 900, 90, color=(255, 255, 255), glow=(90, 220, 120), scale=back_out((v - t_e) / 0.3))
    return img


def sc_class_honk(v):  # s13
    t_f = word_t("s13", "fainted")
    honks = [word_t("s13", "honk", 0), word_t("s13", "honk", 1), word_t("s13", "honk", 2)]
    if v < word_t("s13", "half") - 0.1:
        img = bg("class")
        s = 2.9
        gy = 1510
        char(img, 540, gy, s, TEACHER, nose=honk_amount(v, honks, 0.5), mood="happy")
        hy0, cx, cy = head_geo(540, gy, s)
        for t0 in honks:
            honk_ring(img, cx, cy + 25, v, t0, 1.4)
        return img
    img = bg("class")
    for i, x in enumerate([170, 420, 670, 920]):
        fall = smooth((v - t_f - i * 0.12) / 0.35)
        char_rot(img, x, 1650, 1.15, TOWN[(i + 4) % len(TOWN)], 88 * fall * (1 if i % 2 else -1),
                 mood="o" if fall < 0.5 else "sad")
    return img


def sc_porch(v):  # s14-s15
    img = bg("porch")
    rock = math.sin(v * 2.2) * 5
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    part(lay, 320, 1150, 760, 1250, (120, 75, 45), 1.0, 255, 10)        # seat
    part(lay, 600, 800, 700, 1250, (120, 75, 45), 1.0, 255, 10)         # back
    ImageDraw.Draw(lay).arc((280, 1240, 800, 1400), 200, 340, fill=(100, 60, 35, 255), width=22)
    char(lay, 500, 1450, 1.5, GRANDPA, face=-0.5, mood="happy" if v < S("s15") + 0.3 else "n")
    hy0, cx, cy = head_geo(500, 1450, 1.5, face=-0.5)
    d = ImageDraw.Draw(lay)
    eyes_t = word_t("s15", "eyes")
    if v < word_t("s15", "resting"):  # snoring Zs
        for k in range(3):
            age = (v * 0.8 + k / 3) % 1
            d.text((cx + 70 + age * 120, cy - 120 - age * 260), "z", font=font(F_ROUND, int(50 + 40 * age)),
                   fill=(255, 255, 255, int(255 * (1 - age))))
    img.alpha_composite(lay.rotate(rock, center=(540, 1400), resample=Image.BILINEAR))
    return push(img, 1.0 + 0.1 * smooth((v - S("s14")) / 4), 520, 1050)


def sc_street(v):  # s16
    img = bg("town")
    t_l = word_t("s16", "loud")
    t_s = word_t("s16", "street")
    shake = math.sin(v * 80) * 14 * honk_amount(v, [t_l], 1.2)
    # cars with flashing lights
    for i, x in enumerate([80, 560, 1020]):
        col = [(220, 70, 70), (70, 140, 230), (240, 200, 70)][i]
        part(img, x - 170, 1500, x + 170, 1640, col, 1.0, 255, 30)
        part(img, x - 110, 1420, x + 100, 1510, mix(col, (255, 255, 255), 0.25), 1.0, 255, 26)
        d = ImageDraw.Draw(img)
        for wx in (x - 110, x + 110):
            d.ellipse((wx - 40, 1600, wx + 40, 1680), fill=(30, 30, 35, 255))
        if v > t_s - 0.3 and int(v * 8 + i) % 2 == 0:
            for hx in (x - 160, x + 160):
                number_tag(img, "●", hx, 1550, 50, color=(255, 240, 150), glow=(255, 160, 40))
    char(img, 540, 1390, 1.1, GRANDPA, nose=honk_amount(v, [t_l], 1.0), mood="happy")
    hy0, cx, cy = head_geo(540, 1390, 1.1)
    for k in range(3):
        honk_ring(img, cx, cy, v, t_l + k * 0.15, 3.0)
    if shake:
        img = img.transform(img.size, Image.AFFINE, (1, 0, shake, 0, 1, shake * 0.5), resample=Image.BILINEAR)
    return img


def sc_pip17(v):
    return pip_shout(v, "s17", "town")


def sc_road(v):  # s18 – low angle, purple car rolls in
    img = bg("road")
    t_c = word_t("s18", "car")
    k = smooth((v - t_c + 0.4) / 2.6)
    sc = 0.35 + 1.4 * k
    cx, cy = 540, 1100 + 520 * k
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    w, h = 520 * sc, 150 * sc
    part(lay, cx - w / 2, cy - h, cx + w / 2, cy, (110, 40, 160), sc, 255, 30 * sc)
    part(lay, cx - w * 0.33, cy - h * 1.7, cx + w * 0.33, cy - h * 0.9, (90, 30, 135), sc, 255, 26 * sc)
    d = ImageDraw.Draw(lay)
    d.rectangle((cx - w * 0.28, cy - h * 1.6, cx + w * 0.28, cy - h * 1.05), fill=(40, 40, 60, 255))
    for side in (-1, 1):
        d.ellipse((cx + side * w * 0.38 - 26 * sc, cy - h * 0.7, cx + side * w * 0.38 + 26 * sc, cy - h * 0.3),
                  fill=(255, 250, 210, 255))
        d.ellipse((cx + side * w * 0.36 - 50 * sc, cy - 40 * sc, cx + side * w * 0.36 + 50 * sc, cy + 50 * sc),
                  fill=(25, 25, 30, 255))
    contact_shadow(img, cx, cy + 20 * sc, 2.4 * sc)
    img.alpha_composite(lay)
    # headlight glow
    if k > 0.05:
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        for side in (-1, 1):
            ImageDraw.Draw(g).ellipse((cx + side * w * 0.38 - 120 * sc, cy - h * 0.5 - 120 * sc,
                                       cx + side * w * 0.38 + 120 * sc, cy - h * 0.5 + 120 * sc),
                                      fill=(255, 240, 200, 90))
        img.alpha_composite(g.filter(ImageFilter.GaussianBlur(40)))
    return img


def sc_victor(v):  # s19 – low angle tilt up
    img = bg("town_dusk")
    s = 2.6
    gy = 1720
    tilt = smooth((v - S("s19")) / 2.5)
    t_c = word_t("s19", "clip")
    t_b = word_t("s19", "big")
    mood = "happy" if v > t_b - 0.4 else "n"
    char(img, 540, gy, s, VICTOR, clip=True, mood=mood)
    hy0, cx, cy = head_geo(540, gy, s)
    if v > t_c - 0.05:
        number_tag(img, "✦", cx + 40, cy + 15, 80, color=(255, 255, 255), glow=(200, 220, 255),
                   alpha=1 - smooth((v - t_c - 0.4) / 0.4), scale=back_out((v - t_c) / 0.3))
    fy = 1500 - 560 * tilt
    return push(img, 1.12, 540, fy)


def sc_victor_promise(v):  # s20
    img = bg("town_dusk")
    t_f = word_t("s20", "forever")
    if v > word_t("s20", "free") - 0.1:  # ice cream rain
        rng = np.random.default_rng(2)
        for k in range(26):
            x = rng.uniform(0, W)
            sp = rng.uniform(500, 900)
            y = ((v - word_t("s20", "free")) * sp + rng.uniform(-1600, 0))
            if -100 < y < H:
                part(img, x - 22, y, x + 22, y + 44, [(255, 180, 200), (250, 240, 200), (170, 120, 80)][k % 3], 1.0,
                     255, 20)
                ImageDraw.Draw(img).polygon([(x - 20, y + 40), (x + 20, y + 40), (x, y + 100)], fill=(230, 180, 110, 255))
    char(img, 540, 1480, 2.3, VICTOR, clip=True, mood="happy", arms_up=smooth((v - t_f + 0.3) / 0.4))
    return img


def sc_clip(v):  # s21 – silence
    img = bg("town_dusk")
    s = 4.0
    gy = 1860
    char(img, 540, gy, s, VICTOR, clip=True, mood="happy")
    return img


def sc_cheer(v):  # s22
    img = bg("town")
    t_s = word_t("s22", "sniffing")
    cheer = 1.0 if v < word_t("s22", "except") + 0.2 else 0.6
    crowd(img, [100, 280, 800, 980], GY, 1.05, TOWN, v, cheer=cheer)
    char(img, 640, GY + 40, 1.2, VICTOR, clip=True, mood="happy", arms_up=0.5)
    char(img, 380, GY + 120, 0.9, PIP, propeller=v * 20, face=1, mood="n")
    if v > t_s - 0.2:
        for k in range(3):
            age = (v * 1.3 + k / 3) % 1
            number_tag(img, "~", 470 + age * 80, 1060 - age * 60, 60, color=(255, 255, 255), glow=(160, 220, 120),
                       alpha=1 - age)
    # confetti
    rng = np.random.default_rng(6)
    d = ImageDraw.Draw(img)
    for k in range(70):
        x = (rng.uniform(0, W) + math.sin(v * 2 + k) * 30)
        y = (rng.uniform(0, H) + v * 300 * rng.uniform(0.6, 1.2)) % H
        c = [(255, 90, 90), (90, 180, 255), (255, 220, 60), (120, 220, 120)][k % 4]
        d.rectangle((x, y, x + 14, y + 22), fill=c + (255,))
    return img


def sc_whisper(v):  # s23
    img = bg("town_dusk")
    char(img, 300, 1520, 2.0, LEO, face=1, mood="o")
    char(img, 790, 1540, 1.55, PIP, face=-1, propeller=v * 6, mood="n")
    return push(img, 1.0 + 0.08 * smooth((v - S("s23")) / 2), 560, 1100)


def sc_pepper(v):  # s24
    img = bg("town")
    t_g = word_t("s24", "grabbed")
    t_b = word_t("s24", "blew")
    t_f = word_t("s24", "face")
    # hot dog stand
    part(img, 60, 1120, 520, 1390, (235, 235, 240), 1.0, 255, 16)
    d = ImageDraw.Draw(img)
    for k in range(6):
        d.polygon([(40 + k * 80, 980), (120 + k * 80, 980), (120 + k * 80, 1060), (40 + k * 80, 1060)],
                  fill=((230, 60, 60) if k % 2 == 0 else (250, 250, 250)) + (255,))
    d.text((120, 1170), "HOT DOGS", font=font(F_ROUND, 64), fill=(220, 60, 60, 255))
    char(img, 980, GY, 1.3, VICTOR, clip=True, mood="happy" if v < t_f + 0.2 else "o", face=-1)
    lx = 560 + 120 * smooth((v - t_g) / 0.6)
    char(img, 380, GY + 40, 1.2, LEO, face=1, arms_up=0.6 if v > t_g else 0)
    if v > t_g:  # pepper shaker in hand
        part(img, 440, 1020, 480, 1100, (60, 60, 70), 1.0, 255, 10)
    char(img, 700, GY + 60, 0.95, PIP, face=1, propeller=v * 30, mood="o" if v > t_b else "n")
    if v > t_b:  # pepper cloud
        k = smooth((v - t_b) / max(0.2, t_f - t_b + 0.3))
        rng = np.random.default_rng(1)
        for j in range(60):
            px = 760 + (870 - 760) * k * rng.uniform(0.6, 1.3) + rng.normal(0, 30)
            py = 1000 + rng.normal(0, 40) - 30 * k
            r = rng.uniform(4, 12)
            d.ellipse((px - r, py - r, px + r, py + r), fill=(70, 60, 55, int(220 * min(1, k * 2))))
    return img


def sc_sneeze(v):  # s25
    img = bg("town_dusk")
    t_s = word_t("s25", "sneezed")
    t_o = word_t("s25", "off")
    s = 3.2
    gy = 1600
    jolt = 30 * math.sin(clamp((v - t_s) / 0.3) * math.pi) if v > t_s else 0
    char(img, 540, gy + jolt, s, VICTOR, clip=v < t_o - 0.05, mood="o" if v > t_s - 0.2 else "n")
    hy0, cx, cy = head_geo(540, gy + jolt, s)
    if v > t_o - 0.05:  # clip flies off spinning
        f = clamp((v - t_o) / 1.4)
        x = cx + 700 * f
        y = cy + 8 * s - 900 * f + 900 * f * f
        lay = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
        part(lay, 40, 85, 160, 115, (205, 210, 220), 2.0, 255, 10)
        lay = lay.rotate(v * 900 % 360, resample=Image.BILINEAR)
        img.alpha_composite(lay, dest=(int(x - 100), int(y - 100)))
    if t_s - 0.1 < v < t_s + 0.6:  # sneeze burst
        k = (v - t_s + 0.1) / 0.7
        d = ImageDraw.Draw(img)
        for j in range(16):
            a = j / 16 * 2 * math.pi
            r0, r1 = 300 + 400 * k, 380 + 500 * k
            d.line([(cx + math.cos(a) * r0, cy + math.sin(a) * r0), (cx + math.cos(a) * r1, cy + math.sin(a) * r1)],
                   fill=(255, 255, 255, int(220 * (1 - k))), width=12)
    return img


def sc_rocket(v):  # s26
    img = bg("town")
    t_e = S("s26")
    t_r = word_t("s26", "rocket")
    t_b = word_t("s26", "blasted")
    lift = smooth((v - t_b) / 1.4) ** 2
    y = GY - 1700 * lift
    honks = [t_e + 0.25 * k for k in range(int((t_r - t_e) / 0.25))]
    nose = 1.0 if v > t_e else 0.0
    if lift > 0.02:  # smoke trail
        d = ImageDraw.Draw(img)
        rng = np.random.default_rng(4)
        for j in range(40):
            yy = y + rng.uniform(0, GY - y + 50)
            r = 30 + rng.uniform(0, 50)
            xx = 540 + rng.normal(0, 30)
            d.ellipse((xx - r, yy - r, xx + r, yy + r), fill=(235, 235, 240, 180))
    shake = math.sin(v * 70) * 10 if v > t_e and lift < 0.1 else 0
    char(img, 540 + shake, y, 1.3, VICTOR, nose=nose, mood="o", arms_up=1.0 if lift > 0 else 0.3)
    hy0, cx, cy = head_geo(540 + shake, y, 1.3)
    for t0 in honks:
        honk_ring(img, cx, cy, v, t0, 1.0)
    if lift > 0.02:
        number_tag(img, "▲", 540, y + 60, 80, color=(255, 200, 80), glow=(255, 100, 30))
    crowd(img, [120, 300, 780, 960], GY + 160, 1.0, TOWN, v, cheer=0.4 if v > t_r else 0.0, face=0)
    return img


def sc_finale(v):  # s27-s28
    img = bg("town")
    t0 = S("s28")
    lift = smooth((v - t0 + 0.2) / 0.5)
    crowd(img, [100, 280, 800, 980], GY + 80, 1.0, TOWN, v, cheer=1.0 if v > t0 - 0.2 else 0.3)
    char(img, 430, GY - 160 * lift, 1.3, LEO, mood="happy", arms_up=lift)
    char(img, 650, GY - 220 * lift, 1.0, PIP, propeller=v * 40, mood="happy", arms_up=lift)
    rng = np.random.default_rng(8)
    d = ImageDraw.Draw(img)
    for k in range(80):
        x = rng.uniform(0, W) + math.sin(v * 2 + k) * 30
        y = (rng.uniform(0, H) + (v - S("s27")) * 350 * rng.uniform(0.6, 1.2)) % H
        c = [(255, 90, 90), (90, 180, 255), (255, 220, 60), (120, 220, 120)][k % 4]
        d.rectangle((x, y, x + 14, y + 22), fill=c + (255,))
    return img


def sc_night(v):  # s29
    img = bg("night")
    t_b = word_t("s29", "back")
    tw = 0.5 + 0.5 * math.sin(v * 5)
    number_tag(img, "✦", 300, 520, 70, color=(255, 255, 255), glow=(160, 180, 255), alpha=0.5 + 0.5 * tw)
    if v > t_b - 0.05:
        k = smooth((v - t_b) / 0.25)
        number_tag(img, "●", 300, 520, 60, color=(255, 120, 120), glow=(255, 40, 40), alpha=k * (1 - smooth((v - t_b - 1.2) / 0.6)))
        honk_ring(img, 300, 520, v, t_b, 0.8)
    return push(img, 1.0 + 0.15 * smooth((v - S("s29")) / 4), 400, 700)


def sc_endcard(v):
    img = bg("dark")
    t0 = TL["duration"]
    k = back_out((v - t0) / 0.45)
    char(img, 380, 1650, 1.25, LEO, mood="happy", arms_up=0.5 + 0.5 * math.sin(v * 6))
    char(img, 700, 1650, 1.0, PIP, propeller=v * 30, mood="happy", arms_up=0.5 + 0.5 * math.sin(v * 6 + 1))
    number_tag(img, "Follow", 540, 520, 150, color=(255, 255, 255), glow=(255, 80, 80), scale=k)
    number_tag(img, "for Episode 2", 540, 700, 110, color=(255, 222, 50), glow=(255, 140, 30),
               scale=back_out((v - t0 - 0.2) / 0.45))
    return img


# scene table: (start time, function, light preset)
SCENES = [
    (0.0, sc_square, "day"), (S("s2") - 0.1, sc_nose, "day"), (S("s3") - 0.1, sc_leo, "day"),
    (S("s4") - 0.1, sc_pip_intro, "day"), (S("s6") - 0.05, sc_pip6, "pop"),
    (S("s7") - 0.15, sc_kitchen, "warm"), (S("s9") - 0.05, sc_mom_nose, "warm"), (S("s10") - 0.05, sc_pip10, "pop"),
    (S("s11") - 0.15, sc_class, "warm"), (S("s13") - 0.1, sc_class_honk, "warm"),
    (S("s14") - 0.15, sc_porch, "warm"), (S("s16") - 0.1, sc_street, "day"), (S("s17") - 0.05, sc_pip17, "pop"),
    (S("s18") - 0.2, sc_road, "villain"), (S("s19") - 0.1, sc_victor, "villain"),
    (S("s20") - 0.1, sc_victor_promise, "villain"), (S("s21") - 0.1, sc_clip, "villain"),
    (S("s22") - 0.15, sc_cheer, "day"), (S("s23") - 0.1, sc_whisper, "villain"), (S("s24") - 0.1, sc_pepper, "day"),
    (S("s25") - 0.1, sc_sneeze, "villain"), (S("s26") - 0.1, sc_rocket, "day"), (S("s27") - 0.1, sc_finale, "pop"),
    (S("s29") - 0.2, sc_night, "night"), (TL["duration"], sc_endcard, "pop"),
]
LIGHT_SET = dict(day=(780, 650, 950, (1.1, 1.02, 0.9), 0.7), warm=(700, 600, 900, (1.12, 1.0, 0.85), 0.62),
                 pop=(540, 800, 900, (1.08, 1.04, 0.95), 0.7), villain=(540, 700, 800, (1.0, 0.88, 1.1), 0.5),
                 night=(800, 360, 700, (0.95, 0.95, 1.1), 0.55))
tv.LIGHTS.update(LIGHT_SET)


# ---------------------------------------------------------------- captions
WORDS = []
for seg in TL["segments"]:
    for w, st, en in seg["words"]:
        WORDS.append((w, st, en, seg["catch"]))


def clean(w):
    w = w.replace('"', "").replace("...", "…")
    if not w.endswith(("?", "!", "…")):
        w = w.rstrip(".,:")
    return w.lower()


_cap = {}


def caption(img, v):
    for i, (w, st, en, catch) in enumerate(WORDS):
        nxt = WORDS[i + 1][1] if i + 1 < len(WORDS) else en + 1.0
        if st - 0.03 <= v < min(nxt, en + 0.35):
            txt = clean(w)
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


# ---------------------------------------------------------------- frame
def frame(i):
    t = i / FPS
    v = t
    fn, light = SCENES[0][1], SCENES[0][2]
    cut = 0.0
    for st, f, lt in SCENES:
        if v >= st:
            fn, light, cut = f, lt, st
    img = fn(v).convert("RGBA")
    if light in ("day", "pop"):
        tv.camera.__globals__  # keep import used
    arr = tv.cinematic(np.asarray(img.convert("RGB")).astype(np.float32), light, i)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")
    caption(img, v)
    arr = np.asarray(img.convert("RGB")).astype(np.float32)
    dt = v - cut
    if cut > 0 and 0 <= dt < 0.12:  # whip flash on cuts
        arr = arr + (255 - arr) * (0.25 * (1 - dt / 0.12))
    arr *= smooth(t / 0.3) * smooth((DUR - t) / 0.5)
    return np.clip(arr, 0, 255).astype(np.uint8).tobytes()


# ---------------------------------------------------------------- audio: music + sfx + voice
SR = 44100


def hz(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def tone(f, dur, kind="sine", decay=6.0):
    t = np.arange(int(dur * SR)) / SR
    if kind == "sine":
        w = np.sin(2 * np.pi * f * t)
    elif kind == "square":
        w = np.sign(np.sin(2 * np.pi * f * t)) * 0.6
    elif kind == "saw":
        w = 2 * ((f * t) % 1) - 1
    env = np.exp(-t * decay) * np.clip(t / 0.004, 0, 1)
    return w * env


def honk(dur=0.32, f=330, gain=1.0):
    """Clown-horn honk: nasal buzzy tone with a pitch dip."""
    t = np.arange(int(dur * SR)) / SR
    freq = f * (1 + 0.06 * np.exp(-t * 20)) * (1 - 0.04 * t / dur)
    ph = 2 * np.pi * np.cumsum(freq) / SR
    w = np.sign(np.sin(ph)) * 0.5 + 0.5 * np.sin(2 * ph) + 0.3 * np.sin(3 * ph + 0.5)
    w = np.convolve(w, np.ones(6) / 6, mode="same")
    env = np.clip(t / 0.01, 0, 1) * np.clip((dur - t) / 0.04, 0, 1)
    return w * env * gain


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

    # ---- music: bouncy I-V-vi-IV in C at 116 bpm, gated by sections
    bpm = 116
    beat = 60 / bpm
    prog = [(48, 52, 55), (55, 59, 62), (57, 60, 64), (53, 57, 60)]
    villain_start, villain_end = S("s18") - 0.2, word_t("s26", "blasted")
    music_off = [(word_t("s1", "honks") - 0.05, word_t("s1", "honks") + 0.5),
                 (word_t("s16", "loud") - 0.05, word_t("s16", "street") + 0.3),
                 (S("s29") - 0.2, TL["duration"])]
    mus = np.zeros(n)

    def madd(sig, t0, g):
        i0 = int(t0 * SR)
        e = min(n, i0 + len(sig))
        if 0 <= i0 < e:
            mus[i0:e] += sig[: e - i0] * g

    tb = 0.0
    k = 0
    while tb < DUR:
        ch = prog[(k // 4) % 4]
        in_villain = villain_start <= tb < villain_end
        if not in_villain:
            madd(tone(hz(ch[0] - 24), beat * 0.9, "saw", 5), tb, 0.10)                  # bass
            if k % 2 == 1:
                madd(tone(hz(ch[0] - 12), beat * 0.5, "saw", 9), tb + beat * 0.5, 0.06)
            for m in ch:                                                                 # stab chords
                madd(tone(hz(m + 12), beat * 0.4, "square", 12), tb + beat * 0.5, 0.025)
            madd(rng.normal(0, 1, int(0.04 * SR)) * np.exp(-np.arange(int(0.04 * SR)) / 300), tb + beat * 0.5, 0.05)
            if k % 2 == 0:
                madd(tone(55, 0.25, "sine", 18) * 2, tb, 0.12)                           # kick
            mel = [72, 74, 76, 79, 76, 74, 72, 67][k % 8]
            if k % 4 in (0, 2):
                madd(tone(hz(mel), beat * 0.8, "sine", 7), tb, 0.05)
        else:                                                                           # villain theme
            if k % 2 == 0:
                vm = [45, 44, 43, 44][(k // 2) % 4]
                madd(tone(hz(vm - 12), beat * 1.9, "saw", 1.5), tb, 0.09)
                madd(tone(hz(vm + 3), beat * 0.6, "sine", 5), tb + beat, 0.05)
        tb += beat
        k += 1
    gate = np.ones(n)
    for a, b in music_off:
        gate[int(a * SR):int(b * SR)] = 0
    gate[int(S("s21") * SR):int(E("s21") * SR + 0.4 * SR)] = 0                         # "No honk." silence
    gate = np.convolve(gate, np.ones(int(0.08 * SR)) / (0.08 * SR), mode="same")
    out += mus * gate

    # ---- sfx
    def whoosh(t0, g=0.06):
        ln = int(0.3 * SR)
        nz = np.convolve(rng.normal(0, 1, ln), np.ones(10) / 10, mode="same")
        add(nz * np.sin(np.linspace(0, np.pi, ln)) ** 2, t0 - 0.2, g)

    def thud(t0, g=0.3):
        tt = np.arange(int(0.35 * SR)) / SR
        add(np.sin(2 * np.pi * (90 * np.exp(-tt * 9) + 40) * tt) * np.exp(-tt * 9), t0, g)

    def bell(t0, f=1568, g=0.08):
        add(tone(f, 0.8, "sine", 5), t0, g)
        add(tone(f * 2.76, 0.4, "sine", 9), t0, g * 0.5)

    def squeak(t0, g=0.12):
        tt = np.arange(int(0.18 * SR)) / SR
        add(np.sin(2 * np.pi * (700 + 2200 * tt / 0.18) * tt) * np.sin(np.pi * tt / 0.18), t0, g)

    for st, _, _ in SCENES[1:]:
        whoosh(st)
    add(honk(), word_t("s1", "honks"), 0.35)
    add(honk(f=300), word_t("s2", "horn"), 0.3)
    add(honk(f=300), word_t("s2", "time"), 0.3)
    for j in range(4):
        bell(word_t("s3", "once") + j * 0.07, 1568 * 2 ** (j * 3 / 12), 0.05)
    squeak(word_t("s4", "pip") - 0.1)
    squeak(word_t("s4", "loud"), 0.1)
    for sid in ("s6", "s10", "s17"):
        squeak(S(sid), 0.1)
        thud(S(sid), 0.2)
    add(honk(0.45, 280), S("s9"), 0.4)
    bell(word_t("s12", "easy"), 1318, 0.06)
    for j in range(3):
        add(honk(0.35, 340 - j * 20), word_t("s13", "honk", j), 0.35)
    for j in range(4):
        thud(word_t("s13", "fainted") + j * 0.12, 0.28)
    add(honk(1.1, 170, 1.6), word_t("s16", "loud"), 0.45)                              # mega honk
    ts = word_t("s16", "street") - 0.2
    for j in range(10):                                                                # car alarms
        add(tone(900 if j % 2 == 0 else 1250, 0.17, "square", 1.0), ts + j * 0.18, 0.05)
    ln = int(2.5 * SR)                                                                 # engine rumble
    rum = np.convolve(rng.normal(0, 1, ln), np.ones(200) / 200, mode="same") * 8
    add(rum * np.clip(np.arange(ln) / SR / 1.0, 0, 1) * np.clip((2.5 - np.arange(ln) / SR) / 0.6, 0, 1),
        word_t("s18", "car") - 0.6, 0.12)
    bell(word_t("s19", "clip"), 2093, 0.08)
    for j in range(3):                                                                 # cricket in the silence
        for c in range(3):
            add(tone(4600, 0.03, "sine", 40), S("s21") + 0.6 + j * 0.55 + c * 0.05, 0.04)
    add(tone(hz(45), 1.2, "saw", 2.5) + tone(hz(51), 1.2, "saw", 2.5), word_t("s23", "liar"), 0.08)  # sting
    whoosh(word_t("s24", "face"), 0.12)
    thud(word_t("s25", "sneezed"), 0.3)
    bell(word_t("s25", "off"), 1760, 0.06)
    for j in range(int((word_t("s26", "rocket") - S("s26")) / 0.25)):
        add(honk(0.2, 300 + (j % 3) * 40), S("s26") + j * 0.25, 0.22)
    ln = int(1.8 * SR)                                                                 # rocket launch
    tt = np.arange(ln) / SR
    add(np.convolve(rng.normal(0, 1, ln), np.ones(4) / 4, mode="same") * np.clip(tt / 0.2, 0, 1) * np.exp(-tt * 1.2),
        word_t("s26", "blasted"), 0.12)
    for j in range(4):
        bell(S("s28") + j * 0.06, 1046 * 2 ** (j * 4 / 12), 0.06)
    add(honk(0.9, 200, 1.0) * np.exp(-np.arange(int(0.9 * SR)) / SR * 2), word_t("s29", "back"), 0.25)  # distant honk
    thud(word_t("s29", "back"), 0.35)
    # end card sting
    for j, m in enumerate([72, 76, 79, 84]):
        add(tone(hz(m), 0.6, "square", 6), TL["duration"] + 0.1 + j * 0.09, 0.05)

    # ---- voice + ducking
    with wave.open(os.path.join(HERE, "voice.wav")) as wf:
        vo = np.frombuffer(wf.readframes(wf.getnframes()), np.int16).astype(np.float64) / 32767
    voice = np.zeros(n)
    m = min(n, len(vo))
    voice[:m] = vo[:m]
    lvl = np.convolve(np.abs(voice), np.ones(int(0.25 * SR)) / (0.25 * SR), mode="same")
    duck = 1 - 0.5 * np.clip(lvl / 0.05, 0, 1)
    env = np.clip((DUR - np.arange(n) / SR) / 0.6, 0, 1)
    mixd = (out * duck * 0.8 + voice) * env
    mixd /= max(1.0, np.abs(mixd).max() / 0.95)
    st = np.stack([mixd, mixd], 1)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes((st * 32767).astype(np.int16).tobytes())


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--still":
        for ts in map(float, sys.argv[2:]):
            Image.frombytes("RGB", (W, H), frame(int(ts * FPS))).save(os.path.join(HERE, f"still_{ts:05.1f}.png"))
        return
    if len(sys.argv) > 1 and sys.argv[1] == "--audio":
        make_audio(os.path.join(HERE, "mix.wav"))
        return
    wav = os.path.join(HERE, "mix.wav")
    tmp = os.path.join(HERE, "tmp.mp4")
    mp4 = os.path.join(HERE, "episode1.mp4")
    make_audio(wav)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "26",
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
