"""Mary Celeste – storytime mystery TikTok video (English) (1080x1920, 30 fps).

Alles wird per Code erzeugt: Bilder (PIL/numpy), Sound (numpy), Video (ffmpeg).
Aufruf:  python3 mary_celeste.py  -> schreibt mary_celeste.mp4 neben dieses Skript.
"""
import math
import os
import subprocess
import sys
import wave
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
DUR = 49.6
VO_FILE = "voiceover_en.mp3"  # ElevenLabs narration, starts at VO_OFFSET
VO_OFFSET = 0.3
N = int(DUR * FPS)
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = "/usr/share/fonts/truetype"
F_SANS_B = f"{FONT_DIR}/dejavu/DejaVuSans-Bold.ttf"
F_SERIF_B = f"{FONT_DIR}/dejavu/DejaVuSerif-Bold.ttf"
F_HAND = f"{FONT_DIR}/liberation/LiberationSerif-Italic.ttf"

# Szenen (Start, Ende) in Sekunden
S_HOOK = (0.0, 4.9)
S_MAP = (4.9, 22.2)
S_CABIN = (22.2, 31.1)
S_LOG = (31.1, 41.3)
S_END = (41.3, DUR)

# Untertitel: (start, ende, text)
CAPTIONS = [  # synced to the voiceover
    (5.3, 9.6, "November 1872. The Mary Celeste leaves New York."),
    (9.7, 15.1, "On board: Captain Briggs, his wife, their 2-year-old daughter and 7 crewmen."),
    (15.3, 17.9, "Destination: Genoa, Italy."),
    (18.0, 22.1, "December 4th: another ship finds her – drifting off the Azores."),
    (22.4, 24.7, "The cargo? Almost untouched."),
    (24.8, 29.2, "Six months of food and water. The crew's belongings still in place."),
    (29.3, 31.0, "Only the lifeboat is gone."),
    (31.25, 34.2, "The last logbook entry: November 25th."),
    (34.25, 36.3, "After that – nothing."),
    (36.35, 41.1, "Why would an experienced captain abandon a seaworthy ship? With his own family?"),
    (41.4, 42.95, "No one was ever found."),
]

# Große Einblendungen: (start, ende, text, y, größe, farbe)
TITLES = [  # synced to the voiceover
    (0.3, 4.8, "10 PEOPLE.", 560, 104, (255, 255, 255)),
    (1.6, 4.8, "VANISHED", 700, 104, (255, 255, 255)),
    (2.0, 4.8, "WITHOUT A TRACE.", 830, 84, (255, 255, 255)),
    (3.45, 4.8, "IN THE MIDDLE OF THE OCEAN.", 990, 50, (190, 215, 235)),
    (7.7, 11.5, "THE MARY CELESTE", 190, 80, (60, 35, 20)),
    (24.9, 31.0, "FOOD FOR 6 MONTHS.", 230, 74, (255, 235, 200)),
    (26.0, 31.0, "ALL STILL THERE.", 330, 74, (255, 200, 120)),
    (31.3, 41.2, "LAST ENTRY:", 170, 66, (255, 255, 255)),
    (32.8, 41.2, "NOVEMBER 25", 260, 82, (255, 90, 70)),
    (43.1, DUR, "What do you think", 760, 84, (255, 255, 255)),
    (43.6, DUR, "happened?", 870, 84, (255, 255, 255)),
    (44.5, DUR, "Tell me in the comments ↓", 1020, 50, (200, 220, 240)),
    (45.95, DUR, "PART 2: THE THEORIES", 1180, 58, (255, 90, 70)),
]

_font_cache = {}


def font(path, size):
    key = (path, size)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(path, size)
    return _font_cache[key]


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def fade(t, t0, t1, fin=0.3, fout=0.3):
    return smooth((t - t0) / fin) * smooth((t1 - t) / fout)


def wrap(text, fnt, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if fnt.getlength(test) <= maxw:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def draw_text(img, text, y, size, color, alpha, path=F_SANS_B, stroke=6, maxw=960, dy=0.0):
    """Zentrierter Text mit Kontur, alpha 0..1, dy = Verschiebung (für Animation)."""
    if alpha <= 0.01:
        return
    fnt = font(path, size)
    a = int(255 * alpha)
    lines = wrap(text, fnt, maxw)
    lh = int(size * 1.2)
    for i, line in enumerate(lines):
        tw = int(fnt.getlength(line)) + 2 * stroke + 4
        layer = Image.new("RGBA", (tw, lh + 2 * stroke + 10), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.text((stroke + 2, stroke), line, font=fnt, fill=color + (a,),
               stroke_width=stroke, stroke_fill=(0, 0, 0, int(a * 0.9)))
        x = (W - tw) // 2
        img.alpha_composite(layer, dest=(x, int(y + i * lh + dy)))


# ---------------------------------------------------------------- Vorberechnung
_pre = {}


def noise_layer(seed, w, h, cells, blur):
    rng = np.random.default_rng(seed)
    small = (rng.random((cells[1], cells[0])) * 255).astype(np.uint8)
    im = Image.fromarray(small).resize((w, h), Image.BICUBIC).filter(ImageFilter.GaussianBlur(blur))
    return np.asarray(im).astype(np.float32) / 255.0


def pre():
    if _pre:
        return _pre
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
    _pre["vignette"] = np.clip(1.15 - r ** 2 * 0.85, 0.15, 1.0)[..., None]
    rng = np.random.default_rng(7)
    _pre["grain"] = [rng.normal(0, 9, (H // 2, W // 2)).astype(np.float32) for _ in range(6)]
    # Nebel (doppelt breit zum Scrollen)
    for i, (seed, cells) in enumerate([(1, (10, 26)), (2, (16, 34))]):
        n = noise_layer(seed, W * 2, H, cells, 30)
        n = np.clip((n - 0.35) * 1.8, 0, 1)
        prof = np.interp(np.arange(H), [0, 700, 1120, 1500, H], [0.25, 0.5, 1.0, 0.7, 0.5])[:, None]
        _pre[f"fog{i}"] = n * prof
    # Pergament
    base = np.array([214, 190, 148], np.float32)
    n1 = noise_layer(3, W, H, (12, 20), 30)[..., None]
    n2 = noise_layer(4, W, H, (300, 500), 1)[..., None]
    perg = base * (0.88 + 0.12 * n1 + 0.06 * n2)
    edge = np.clip(1.35 - r * 1.1, 0.35, 1.0)[..., None]
    _pre["parchment"] = np.clip(perg * edge, 0, 255)
    # Licht der Kerze (Kabine)
    cx, cy = 560, 1080
    d = np.sqrt((xx - cx) ** 2 + ((yy - cy) * 0.9) ** 2)
    _pre["candle_light"] = np.exp(-(d / 520) ** 2)[..., None]
    _pre["cabin"] = render_cabin_static()
    return _pre


# ---------------------------------------------------------------- Ozean
def ocean(t, night=1.0, ship=None, lifeboat=None, horizon=1120):
    img = Image.new("RGBA", (W, H))
    arr = np.zeros((H, W, 3), np.float32)
    ys = np.linspace(0, 1, horizon)[:, None]
    top = np.array([4, 7, 14], np.float32)
    bot = np.array([28, 42, 60], np.float32)
    arr[:horizon] = (top + (bot - top) * ys ** 1.6)[:, None, :]
    arr[horizon:] = np.array([6, 12, 20], np.float32)
    img = Image.fromarray(arr.astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(img)
    # Mond mit Schein
    mx, my = 640, 600
    for rr, a in [(480, 14), (320, 24), (200, 40)]:
        pad = rr
        glow = Image.new("RGBA", (rr * 2 + 2 * pad, rr * 2 + 2 * pad), (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse((pad, pad, pad + rr * 2, pad + rr * 2), fill=(180, 200, 220, a))
        img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(rr // 3)), dest=(mx - rr - pad, my - rr - pad))
    d.ellipse((mx - 120, my - 120, mx + 120, my + 120), fill=(225, 230, 220, 255))
    # Mondspiegelung
    for k in range(18):
        yy = horizon + 20 + k * 38
        wv = 60 + 14 * math.sin(t * 2.2 + k * 1.7)
        d.rectangle((mx - wv, yy, mx + wv, yy + 5), fill=(150, 170, 185, 90 - k * 4))
    # Schiff hinter den Wellen
    if ship:
        draw_ship(img, t, *ship)
    # Wellenschichten (von hinten nach vorn)
    for i in range(7):
        y0 = horizon + 20 + i * i * 22
        amp = 8 + i * 7
        col = (10 + i * 3, 22 + i * 4, 34 + i * 5, 255)
        pts = []
        for x in range(-20, W + 40, 30):
            y = y0 + amp * math.sin(x * 0.006 * (1 + i * 0.15) + t * (0.9 + i * 0.25) + i) \
                + amp * 0.4 * math.sin(x * 0.017 - t * 1.3 + i * 2)
            pts.append((x, y))
        pts += [(W + 40, H), (-20, H)]
        d.polygon(pts, fill=col)
        d.line(pts[:-2], fill=(60, 80, 100, 120), width=2)
        if i == 1 and lifeboat:
            draw_lifeboat(img, t, *lifeboat)
    return img


def draw_ship(img, t, cx, base, s, alpha=255):
    layer = Image.new("RGBA", (int(700 * s) + 40, int(760 * s) + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    c = (5, 7, 10, alpha)
    ox, oy = 20, 20

    def P(x, y):
        return (ox + x * s, oy + y * s)

    d.polygon([P(20, 620), P(680, 620), P(610, 720), P(90, 720)], fill=c)  # Rumpf
    d.polygon([P(0, 600), P(60, 620), P(20, 620)], fill=c)  # Bugspriet
    d.line([P(20, 620), P(-40, 560)], fill=c, width=max(2, int(6 * s)))
    for mx_, top in [(230, 40), (470, 90)]:
        d.line([P(mx_, 620), P(mx_, top)], fill=c, width=max(3, int(10 * s)))
        # zerrissene Segel
        for k, (w_, h_) in enumerate([(150, 120), (130, 110), (110, 90)]):
            y = top + 40 + k * 145
            tear = 18 * math.sin(t * 1.5 + k + mx_)
            d.polygon([P(mx_ - w_, y), P(mx_ + w_, y), P(mx_ + w_ - 20, y + h_ + tear),
                       P(mx_ + 10, y + h_ - 25), P(mx_ - w_ + 30, y + h_)], fill=(14, 18, 24, alpha))
        d.line([P(mx_, top), P(20, 610)], fill=c, width=2)
        d.line([P(mx_, top), P(680, 610)], fill=c, width=2)
    ang = 3.5 * math.sin(t * 0.9)
    bob = 14 * s * math.sin(t * 1.1)
    rot = layer.rotate(ang, resample=Image.BICUBIC, expand=False)
    img.alpha_composite(rot, dest=(int(cx - layer.width / 2), int(base - 720 * s - 20 + bob)))


def draw_lifeboat(img, t, cx, base, s, alpha=255):
    layer = Image.new("RGBA", (int(260 * s) + 20, int(120 * s) + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.polygon([(10, 10 + 40 * s), (10 + 260 * s, 10 + 30 * s), (10 + 220 * s, 10 + 100 * s),
               (10 + 40 * s, 10 + 100 * s)], fill=(8, 10, 14, alpha))
    d.line([(10 + 130 * s, 10 + 40 * s), (10 + 200 * s, 10)], fill=(8, 10, 14, alpha), width=max(2, int(4 * s)))
    rot = layer.rotate(5 * math.sin(t * 1.4), resample=Image.BICUBIC)
    img.alpha_composite(rot, dest=(int(cx - layer.width / 2), int(base - 80 * s + 8 * math.sin(t * 1.2))))


def fog(img, t, strength=0.6, tint=(150, 165, 180)):
    p = pre()
    arr = np.asarray(img).astype(np.float32)
    total = np.zeros((H, W), np.float32)
    for i, sp in enumerate([22, 40]):
        off = int(t * sp) % W
        total += p[f"fog{i}"][:, off:off + W] * (0.55 if i == 0 else 0.45)
    a = np.clip(total * strength, 0, 0.9)[..., None]
    arr[..., :3] = arr[..., :3] * (1 - a) + np.array(tint, np.float32) * a
    return Image.fromarray(arr.astype(np.uint8), "RGBA")


# ---------------------------------------------------------------- Karte
NY, AZ, FOUND, GIB, GEN = (300, 700), (640, 880), (735, 905), (842, 1010), (1015, 905)


def bezier(p0, p1, p2, u):
    return ((1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * p1[0] + u * u * p2[0],
            (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * p1[1] + u * u * p2[1])


ROUTE_A = [bezier(NY, (470, 690), AZ, u / 60) for u in range(61)]
ROUTE_B = [bezier(AZ, (760, 940), GIB, u / 30) for u in range(31)] + \
          [bezier(GIB, (940, 990), GEN, u / 30) for u in range(1, 31)]


def map_scene(t):
    p = pre()
    lt = t - S_MAP[0]
    img = Image.fromarray(p["parchment"].astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(img)
    land = (168, 140, 98, 255)
    ink = (70, 42, 24, 255)
    # Nordamerika
    na = [(0, 380), (180, 400), (250, 480), (240, 560), (300, 650), (290, 760), (230, 860),
          (250, 980), (200, 1100), (160, 1260), (0, 1300)]
    # Europa / Afrika
    eu = [(1080, 360), (900, 380), (880, 520), (930, 600), (860, 700), (820, 760), (810, 860),
          (835, 990), (850, 1030), (820, 1080), (790, 1200), (820, 1320), (1080, 1340)]
    med = [(850, 1010), (900, 960), (960, 930), (1000, 915), (1040, 905), (1080, 900), (1080, 1030),
           (960, 1040), (870, 1030)]
    for poly in (na, eu):
        d.polygon(poly, fill=land, outline=ink)
    d.polygon(med, fill=tuple(int(c) for c in p["parchment"][960, 540]) + (255,))
    for x, y in [(612, 862), (632, 884), (655, 872), (670, 896), (600, 846)]:
        d.ellipse((x - 7, y - 5, x + 7, y + 5), fill=land, outline=ink)
    # Gitternetz
    for gx in range(0, W, 120):
        d.line([(gx, 340), (gx, 1360)], fill=(120, 90, 60, 50), width=1)
    for gy in range(340, 1380, 120):
        d.line([(0, gy), (W, gy)], fill=(120, 90, 60, 50), width=1)
    lab = font(F_SERIF_B, 34)
    d.text((NY[0] - 230, NY[1] - 20), "NEW YORK", font=lab, fill=ink)
    d.text((GEN[0] - 100, GEN[1] - 75), "GENOA", font=lab, fill=ink)
    d.text((AZ[0] - 190, AZ[1] + 10), "AZORES", font=font(F_SERIF_B, 28), fill=ink)
    d.text((340, 1220), "ATLANTIC", font=font(F_SERIF_B, 50), fill=(120, 90, 60, 160))
    # geplante Route (gestrichelt, blass)
    full = ROUTE_A + ROUTE_B
    for i in range(0, len(full) - 1, 2):
        d.line([full[i], full[i + 1]], fill=(110, 80, 55, 110), width=4)
    # gefahrene Route
    prog = smooth((lt - 1.0) / 11.0)
    n = int(prog * (len(ROUTE_A) - 1))
    if n >= 1:
        d.line(ROUTE_A[:n + 1], fill=(150, 30, 20, 255), width=8, joint="curve")
        sx, sy = ROUTE_A[n]
        d.ellipse((sx - 12, sy - 12, sx + 12, sy + 12), fill=(150, 30, 20, 255))
    for (x, y) in (NY, GEN):
        d.ellipse((x - 10, y - 10, x + 10, y + 10), fill=ink)
    # Fundort
    if lt > 13.1:
        ft = lt - 13.1
        fx, fy = FOUND
        for k in range(3):
            rr = ((ft * 50 + k * 40) % 120)
            a = int(200 * (1 - rr / 120))
            d.ellipse((fx - rr, fy - rr, fx + rr, fy + rr), outline=(170, 20, 15, a), width=4)
        s = 22
        d.line([(fx - s, fy - s), (fx + s, fy + s)], fill=(170, 20, 15, 255), width=9)
        d.line([(fx - s, fy + s), (fx + s, fy - s)], fill=(170, 20, 15, 255), width=9)
        a = int(255 * smooth(ft / 0.5))
        d.text((fx - 330, fy + 70), "DEC 4, 1872 – FOUND", font=font(F_SERIF_B, 32), fill=(150, 20, 15, a))
        d.text((fx - 40, fy - 140), "?", font=font(F_SERIF_B, 90), fill=(150, 20, 15, a))
    d.text((NY[0] - 230, NY[1] + 25), "NOV 7, 1872", font=font(F_SERIF_B, 30), fill=ink)
    # leichtes Zoomen
    z = 1.0 + 0.06 * smooth(lt / 17)
    if z > 1.001:
        cw, ch = int(W / z), int(H / z)
        x0, y0 = (W - cw) // 2 + int(40 * smooth(lt / 17)), (H - ch) // 2
        img = img.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.BICUBIC)
    return img


# ---------------------------------------------------------------- Kabine
def render_cabin_static():
    SW, SH = int(W * 1.18), int(H * 1.18)
    img = Image.new("RGBA", (SW, SH), (40, 25, 15, 255))
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(11)
    x = 0
    while x < SW:
        pw = int(rng.integers(70, 110))
        sh = int(rng.integers(-10, 10))
        d.rectangle((x, 0, x + pw, SH), fill=(78 + sh, 50 + sh, 30 + sh, 255))
        d.line([(x, 0), (x, SH)], fill=(25, 15, 8, 255), width=4)
        for _ in range(3):
            ky = int(rng.integers(0, SH))
            d.ellipse((x + pw // 3, ky, x + pw // 3 + 14, ky + 26), outline=(45, 28, 16, 255), width=2)
        x += pw
    # Bullauge
    px, py = SW // 2 + 250, 620
    d.ellipse((px - 150, py - 150, px + 150, py + 150), fill=(120, 95, 50, 255))
    d.ellipse((px - 118, py - 118, px + 118, py + 118), fill=(18, 30, 44, 255))
    d.line([(px - 118, py + 30), (px + 118, py + 10)], fill=(40, 60, 80, 255), width=6)
    for a in range(0, 360, 45):
        rx = px + 134 * math.cos(math.radians(a))
        ry = py + 134 * math.sin(math.radians(a))
        d.ellipse((rx - 8, ry - 8, rx + 8, ry + 8), fill=(70, 55, 30, 255))
    # Tisch
    ty = 1330
    d.polygon([(60, ty), (SW - 60, ty), (SW + 60, ty + 260), (-60, ty + 260)], fill=(92, 58, 32, 255))
    d.rectangle((-60, ty + 260, SW + 60, ty + 300), fill=(55, 33, 18, 255))
    d.rectangle((0, ty + 300, SW, SH), fill=(30, 18, 10, 255))
    # Teller mit Brot
    d.ellipse((300, ty + 60, 560, ty + 160), fill=(205, 200, 185, 255), outline=(150, 145, 130, 255), width=4)
    d.ellipse((360, ty + 70, 500, ty + 135), fill=(160, 110, 55, 255))
    # Becher
    d.rectangle((850, ty - 10, 930, ty + 90), fill=(150, 140, 125, 255))
    d.ellipse((850, ty - 25, 930, ty + 5), fill=(90, 80, 70, 255))
    d.arc((910, ty + 10, 970, ty + 70), -90, 90, fill=(150, 140, 125, 255), width=10)
    # offenes Buch
    d.polygon([(1000, ty + 120), (1130, ty + 95), (1140, ty + 190), (1010, ty + 220)], fill=(225, 210, 175, 255))
    d.polygon([(1130, ty + 95), (1250, ty + 110), (1260, ty + 210), (1140, ty + 190)], fill=(215, 200, 165, 255))
    # Kerzenständer
    cx = SW // 2 - 40
    d.rectangle((cx - 22, ty - 150, cx + 22, ty + 40), fill=(235, 225, 200, 255))
    d.ellipse((cx - 60, ty + 20, cx + 60, ty + 60), fill=(120, 100, 50, 255))
    return img


def cabin_scene(t):
    p = pre()
    lt = t - S_CABIN[0]
    st = p["cabin"]
    z = 1.0 + 0.10 * smooth(lt / 9)
    cw, ch = int(W / z * 1.0), int(H / z * 1.0)
    sway = 18 * math.sin(lt * 0.8)
    x0 = int((st.width - cw) / 2 + sway)
    y0 = int((st.height - ch) / 2 + 40)
    img = st.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.BILINEAR)
    flick = 0.85 + 0.1 * math.sin(lt * 13) + 0.06 * math.sin(lt * 31 + 1) + 0.05 * math.sin(lt * 7.3)
    arr = np.asarray(img).astype(np.float32)
    light = 0.12 + 1.05 * flick * p["candle_light"]
    arr[..., :3] *= light * np.array([1.08, 0.92, 0.72], np.float32)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    # Flamme
    fx = int((st.width // 2 - 40 - x0) * W / cw)
    fy = int((1330 - 150 - y0) * H / ch)
    d = ImageDraw.Draw(img)
    fl = 1 + 0.12 * math.sin(lt * 17)
    glow = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((60, 40, 240, 260), fill=(255, 170, 60, int(90 * flick)))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(40)), dest=(fx - 150, fy - 170))
    d.polygon([(fx - 14, fy - 4), (fx + 3 * math.sin(lt * 9), fy - 70 * fl), (fx + 14, fy - 4)], fill=(255, 200, 90, 255))
    d.ellipse((fx - 14, fy - 26, fx + 14, fy + 2), fill=(255, 235, 170, 255))
    return img


# ---------------------------------------------------------------- Logbuch
LOG_LINE = "Nov 25, 1872, 8 a.m. – Eastern point of Santa Maria island in sight."


def log_scene(t):
    p = pre()
    lt = t - S_LOG[0]
    img = Image.new("RGBA", (W, H), (20, 14, 10, 255))
    page = Image.fromarray(np.clip(p["parchment"] * 1.12, 0, 255).astype(np.uint8)).convert("RGBA")
    page = page.resize((W - 80, int(H * 1.25)))
    d = ImageDraw.Draw(page)
    ink = (40, 28, 40, 255)
    d.text((70, 90), "LOG  –  MARY CELESTE", font=font(F_SERIF_B, 46), fill=ink)
    d.line([(70, 160), (page.width - 70, 160)], fill=ink, width=3)
    top = 260
    for i in range(22):
        y = top + i * 100
        d.line([(60, y + 60), (page.width - 60, y + 60)], fill=(120, 100, 130, 120), width=2)
    # unleserliche frühere Einträge (Kritzel)
    rng = np.random.default_rng(5)
    for i in range(5):
        y = top + i * 100 + 30
        x = 80
        end = page.width - 100 - int(rng.integers(0, 300))
        pts = []
        while x < end:
            pts.append((x, y + 10 * math.sin(x * 0.11 + i) + float(rng.normal(0, 3))))
            x += 9
        d.line(pts, fill=(60, 45, 60, 170), width=3)
    # letzter Eintrag wird geschrieben
    hand = font(F_HAND, 52)
    lines = wrap(LOG_LINE, hand, page.width - 180)
    chars = int(clamp((lt - 0.4) / 2.6) * len(LOG_LINE))
    shown = 0
    for i, ln in enumerate(lines):
        part = ln[:max(0, chars - shown)]
        shown += len(ln) + 1
        d.text((90, top + (5 + i) * 100 + 4), part, font=hand, fill=(25, 20, 60, 255))
    # Kamera fährt über die leeren Zeilen nach unten
    scroll = int(520 * smooth((lt - 3.1) / 5.5))
    img.alpha_composite(page.rotate(-1.5, resample=Image.BICUBIC, expand=False), dest=(40, 120 - scroll))
    arr = np.asarray(img).astype(np.float32)
    arr[..., :3] *= 0.92 + 0.05 * math.sin(lt * 11)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")


# ---------------------------------------------------------------- Frame
def frame(i):
    t = i / FPS
    if t < S_HOOK[1]:
        z = smooth(t / 5)
        img = ocean(t, ship=(560 - 40 * z, 1160, 0.95 + 0.12 * z))
        img = fog(img, t, 0.45)
    elif t < S_MAP[1]:
        img = map_scene(t)
    elif t < S_CABIN[1]:
        img = cabin_scene(t)
    elif t < S_LOG[1]:
        img = log_scene(t)
    else:
        lt = t - S_END[0]
        drift = smooth(lt / 8)
        img = ocean(t, lifeboat=(560 + 120 * drift, 1215 - 40 * drift, 1.6 - 0.8 * drift))
        img = fog(img, t, 0.3 + 0.45 * drift)
    # Untertitel
    for t0, t1, txt in CAPTIONS:
        if t0 <= t <= t1:
            a = fade(t, t0, t1, 0.2, 0.2)
            draw_text(img, txt, 1450, 58, (255, 255, 255), a, stroke=6, maxw=900, dy=18 * (1 - smooth((t - t0) / 0.25)))
    for t0, t1, txt, y, sz, col in TITLES:
        if t0 <= t <= t1 and t0 < 43:
            a = fade(t, t0, t1, 0.25, 0.25)
            pop = 1 - smooth((t - t0) / 0.3)
            draw_text(img, txt, y, sz, col, a, path=F_SERIF_B if col == (60, 35, 20) else F_SANS_B,
                      stroke=0 if col == (60, 35, 20) else 7, dy=-30 * pop)
    # Nachbearbeitung: Vignette, Körnung, Überblendungen
    p = pre()
    arr = np.asarray(img.convert("RGB")).astype(np.float32)
    arr *= p["vignette"]
    g = p["grain"][i % 6]
    arr += np.repeat(np.repeat(g, 2, 0), 2, 1)[..., None]
    k = 1.0
    for cut in (S_MAP[0], S_CABIN[0], S_LOG[0], S_END[0]):
        k = min(k, clamp(abs(t - cut) / 0.35))
    k = min(k, smooth(t / 0.6))
    if t > 42.7:
        k = min(k, 1 - 0.65 * smooth((t - 42.7) / 0.8))
    k = min(k, smooth((DUR - t) / 0.7))
    arr *= k
    if t >= 43.0:  # call to action on top of the darkened ending
        im2 = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")
        for t0, t1, txt, y, sz, col in TITLES:
            if t0 >= 43 and t >= t0:
                a = smooth((t - t0) / 0.3) * smooth((DUR - t) / 0.5)
                draw_text(im2, txt, y, sz, col, a, stroke=5, dy=-30 * (1 - smooth((t - t0) / 0.3)))
        arr = np.asarray(im2.convert("RGB")).astype(np.float32)
    return np.clip(arr, 0, 255).astype(np.uint8).tobytes()


# ---------------------------------------------------------------- Sound
def make_audio(path, sr=44100):
    n = int(DUR * sr)
    t = np.arange(n) / sr
    rng = np.random.default_rng(1)
    lfo = 0.6 + 0.4 * np.sin(2 * np.pi * t / 9)
    drone = (np.sin(2 * np.pi * 55 * t) + 0.7 * np.sin(2 * np.pi * 55.35 * t)
             + 0.45 * np.sin(2 * np.pi * 82.4 * t) + 0.25 * np.sin(2 * np.pi * 110.6 * t)) * 0.07 * lfo
    # Wellen: gefiltertes Rauschen
    wn = rng.normal(0, 1, n)
    brown = np.cumsum(wn)
    brown -= np.convolve(brown, np.ones(4000) / 4000, mode="same")
    brown /= np.abs(brown).max() + 1e-9
    swell = 0.5 + 0.5 * np.sin(2 * np.pi * t / 5.5) ** 2
    sea_amt = np.where((t < S_HOOK[1]) | (t > S_END[0]), 1.0, 0.25)
    sea_amt = np.convolve(sea_amt, np.ones(sr) / sr, mode="same")
    waves = brown * swell * sea_amt * 0.35
    out = drone + waves

    def hit(t0, gain=0.6):
        i0 = int(t0 * sr)
        ln = int(2.5 * sr)
        tt = np.arange(ln) / sr
        f = 35 + 60 * np.exp(-tt * 6)
        ph = 2 * np.pi * np.cumsum(f) / sr
        s = np.sin(ph) * np.exp(-tt * 1.8) * gain
        s += rng.normal(0, 1, ln) * np.exp(-tt * 14) * 0.15 * gain
        e = min(n, i0 + ln)
        out[i0:e] += s[: e - i0]

    for th in (0.3, 1.6, 3.45, S_MAP[0], 18.0, S_CABIN[0], S_LOG[0], 34.25, S_END[0], 43.1):
        hit(th, 0.45)
    # Uhrticken im Logbuch
    for tk in np.arange(S_LOG[0] + 0.5, S_LOG[1], 1.0):
        i0 = int(tk * sr)
        ln = int(0.03 * sr)
        out[i0:i0 + ln] += rng.normal(0, 1, ln) * np.exp(-np.arange(ln) / (0.004 * sr)) * 0.25
    # Knistern der Kerze
    for _ in range(40):
        tk = rng.uniform(*S_CABIN)
        i0 = int(tk * sr)
        ln = int(0.02 * sr)
        out[i0:i0 + ln] += rng.normal(0, 1, ln) * np.exp(-np.arange(ln) / (0.003 * sr)) * 0.12
    env = np.clip(t / 0.6, 0, 1) * np.clip((DUR - t) / 2.0, 0, 1)
    out *= env
    out /= np.abs(out).max() / 0.85
    vo_path = os.path.join(OUT_DIR, VO_FILE)
    if os.path.exists(vo_path):
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", vo_path, "-ac", "1", "-ar", str(sr),
                              "-f", "f32le", "-"], capture_output=True, check=True).stdout
        vo = np.frombuffer(raw, np.float32)
        vo = vo / (np.abs(vo).max() + 1e-9) * 0.9
        voice = np.zeros(n, np.float32)
        i0 = int(VO_OFFSET * sr)
        m = min(len(vo), n - i0)
        voice[i0:i0 + m] = vo[:m]
        # duck the music bed while someone speaks
        lvl = np.convolve(np.abs(voice), np.ones(int(0.3 * sr)) / (0.3 * sr), mode="same")
        duck = 1 - 0.6 * np.clip(lvl / 0.05, 0, 1)
        out = out * 0.55 * duck + voice
        out /= max(1.0, np.abs(out).max() / 0.95)
    st = np.stack([out, np.roll(out, 300)], 1)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes((st * 32767).astype(np.int16).tobytes())


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--still":
        for ts in map(float, sys.argv[2:]):
            Image.frombytes("RGB", (W, H), frame(int(ts * FPS))).save(os.path.join(OUT_DIR, f"still_{ts:05.1f}.png"))
        return
    wav = os.path.join(OUT_DIR, "mary_celeste.wav")
    mp4 = os.path.join(OUT_DIR, "mary_celeste.mp4")
    make_audio(wav)
    ff = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
        "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "27",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", mp4,
    ], stdin=subprocess.PIPE)
    with Pool(os.cpu_count()) as pool:
        for k, buf in enumerate(pool.imap(frame, range(N), chunksize=4)):
            ff.stdin.write(buf)
            if k % 150 == 0:
                print(f"{k}/{N}", flush=True)
    ff.stdin.close()
    ff.wait()
    os.remove(wav)
    print("fertig:", mp4)


if __name__ == "__main__":
    main()
