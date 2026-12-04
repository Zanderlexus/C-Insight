"""Three Christmas variants of the C-Insight icon, all drawn as neon light."""
import math, sys
from PIL import Image, ImageDraw, ImageFilter

SRC = "/home/user/c-insight/icons/regular/icon-512.png"
OUT = sys.argv[1]
S = 4
W = 512 * S
CX, CY = 250 * S, 248 * S          # centre of the C
R_MID, R_OUT = 165 * S, 205 * S    # middle of the band, outer edge

def base():
    return Image.open(SRC).convert("RGBA").resize((W, W), Image.LANCZOS)

def neon(out, layer, radius=8, strength=1.6, core=True):
    g = layer.filter(ImageFilter.GaussianBlur(radius * S))
    a = g.getchannel("A").point(lambda v: min(255, int(v * strength)))
    g.putalpha(a)
    out = Image.alpha_composite(out, g)
    if core:
        out = Image.alpha_composite(out, layer)
    return out

def pt(angle_deg, r):
    a = math.radians(angle_deg)
    return CX + r * math.cos(a), CY + r * math.sin(a)

def flake(d, cx, cy, r, color, w):
    for k in range(6):
        a = math.pi / 3 * k + math.pi / 6
        d.line([(cx, cy), (cx + r * math.cos(a), cy + r * math.sin(a))], fill=color, width=w)
        bx, by = cx + r * .55 * math.cos(a), cy + r * .55 * math.sin(a)
        for s in (-1, 1):
            b = a + s * math.pi / 4
            d.line([(bx, by), (bx + r * .32 * math.cos(b), by + r * .32 * math.sin(b))], fill=color, width=w)

def snowflakes(out, spots):
    lay = Image.new("RGBA", (W, W), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for x, y, r, c in spots:
        flake(d, x * S, y * S, r * S, c, max(2, int(r / 6)) * S)
    return neon(out, lay, 5, 1.5)

ICE, WHITE = (140, 240, 255, 255), (255, 255, 255, 255)
FLAKES = [(452, 236, 18, ICE), (412, 130, 11, WHITE), (470, 336, 12, WHITE), (60, 470, 13, ICE), (455, 462, 10, WHITE), (476, 52, 10, ICE)]

# ---------- A: neon outline Santa hat ----------
def variant_a():
    out = base()
    hat = Image.new("RGBA", (300 * S, 300 * S), (0, 0, 0, 0)); d = ImageDraw.Draw(hat)
    f = lambda pts: [(x * S, y * S) for x, y in pts]
    cone = f([(48, 214), (84, 148), (122, 94), (168, 56), (216, 40), (258, 52), (244, 74), (220, 96), (212, 142), (230, 214)])
    d.polygon(cone, fill=(150, 0, 40, 150))
    d.line(cone + [cone[0]], fill=(255, 60, 95, 255), width=12 * S, joint="curve")
    d.rounded_rectangle([20 * S, 204 * S, 260 * S, 254 * S], radius=25 * S, fill=(60, 70, 90, 170), outline=WHITE, width=11 * S)
    d.ellipse([232 * S, 34 * S, 284 * S, 86 * S], fill=(60, 70, 90, 170), outline=WHITE, width=11 * S)
    ang, sc, tx, ty = 22, .47, 188, 120
    cw, ch = hat.size; rot = hat.rotate(ang, resample=Image.BICUBIC, expand=True)
    bx, by = 140 * S - cw / 2, 229 * S - ch / 2; t = math.radians(ang)
    rx, ry = bx * math.cos(t) + by * math.sin(t) + rot.width / 2, -bx * math.sin(t) + by * math.cos(t) + rot.height / 2
    rot = rot.resize((int(rot.width * sc), int(rot.height * sc)), Image.LANCZOS)
    lay = Image.new("RGBA", (W, W), (0, 0, 0, 0)); lay.alpha_composite(rot, (int(tx * S - rx * sc), int(ty * S - ry * sc)))
    out = neon(out, lay, 10, 2.2)
    return snowflakes(out, FLAKES)

# ---------- B: string lights wrapped around the C ----------
def variant_b():
    out = base()
    wire = Image.new("RGBA", (W, W), (0, 0, 0, 0)); d = ImageDraw.Draw(wire)
    pts = []
    for i in range(0, 241):
        a = 55 + i * (250 / 240)                     # from lower end round the left to the top end
        r = R_MID + math.sin(i / 240 * math.pi * 9) * 26 * S
        pts.append(pt(a, r))
    d.line(pts, fill=(30, 90, 50, 255), width=4 * S, joint="curve")
    out = Image.alpha_composite(out, wire)
    bulbs = Image.new("RGBA", (W, W), (0, 0, 0, 0)); d = ImageDraw.Draw(bulbs)
    cols = [(255, 50, 70, 255), (80, 255, 120, 255), (255, 200, 60, 255), (90, 220, 255, 255)]
    for k, idx in enumerate(range(6, 240, 13)):
        x, y = pts[idx]
        rr = 11 * S
        d.ellipse([x - rr, y - rr * 1.25, x + rr, y + rr * 1.25], fill=cols[k % 4])
        d.ellipse([x - rr * .4, y - rr * .8, x + rr * .1, y - rr * .2], fill=(255, 255, 255, 200))
    out = neon(out, bulbs, 10, 1.8)
    return snowflakes(out, FLAKES[:4])

# ---------- C: snow on top of the C, holly and a gold star ----------
def variant_c():
    out = base()
    snow = Image.new("RGBA", (W, W), (0, 0, 0, 0)); d = ImageDraw.Draw(snow)
    top = [pt(a, R_OUT + 3 * S) for a in range(206, 318, 2)]
    inner = [pt(a, R_OUT - 22 * S - abs(math.sin(math.radians(a) * 7)) * 10 * S) for a in range(316, 204, -2)]
    d.polygon(top + inner, fill=(245, 252, 255, 255))
    for a, ln in [(222, 16), (246, 24), (270, 14), (292, 20)]:   # drips hang straight down
        x, y = pt(a, R_OUT - 26 * S)
        d.line([(x, y), (x, y + ln * S)], fill=(245, 252, 255, 255), width=9 * S)
        d.ellipse([x - 6 * S, y + ln * S - 6 * S, x + 6 * S, y + ln * S + 6 * S], fill=(245, 252, 255, 255))
    out = neon(out, Image.composite(Image.new("RGBA", (W, W), ICE), snow, snow.getchannel("A")), 10, 1.2, core=False)
    out = Image.alpha_composite(out, snow)
    holly = Image.new("RGBA", (W, W), (0, 0, 0, 0)); d = ImageDraw.Draw(holly)
    hx, hy = pt(132, R_MID)
    def leaf(cx, cy, ang):
        pts = []
        for i in range(0, 361, 10):
            t = math.radians(i); r = 1 - .18 * abs(math.sin(t * 3))
            x, y = 44 * S * math.cos(t) * r, 17 * S * math.sin(t) * r
            a = math.radians(ang)
            pts.append((cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a)))
        d.polygon(pts, fill=(40, 200, 90, 255), outline=(150, 255, 170, 255))
    leaf(hx - 30 * S, hy + 4 * S, -30); leaf(hx + 30 * S, hy + 10 * S, 30)
    for dx, dy in [(-8, -14), (10, -16), (1, 2)]:
        d.ellipse([hx + (dx - 12) * S, hy + (dy - 12) * S, hx + (dx + 12) * S, hy + (dy + 12) * S], fill=(255, 40, 70, 255))
    out = neon(out, holly, 8, 1.4)
    star = Image.new("RGBA", (W, W), (0, 0, 0, 0)); d = ImageDraw.Draw(star)
    sx, sy, R1, R2 = 448 * S, 70 * S, 34 * S, 13 * S
    d.polygon([(sx + (R1 if k % 2 == 0 else R2) * math.cos(math.radians(-90 + k * 36)), sy + (R1 if k % 2 == 0 else R2) * math.sin(math.radians(-90 + k * 36))) for k in range(10)], fill=(255, 205, 80, 255))
    out = neon(out, star, 12, 1.6)
    return snowflakes(out, [(452, 236, 18, ICE), (470, 336, 12, WHITE), (60, 470, 13, ICE), (455, 462, 10, WHITE), (402, 150, 9, WHITE)])

for name, fn in [("a", variant_a), ("b", variant_b), ("c", variant_c)]:
    fn().resize((512, 512), Image.LANCZOS).convert("RGB").save(f"{OUT}/variant-{name}.png")
print("ok")
