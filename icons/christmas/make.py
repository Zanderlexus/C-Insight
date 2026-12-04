"""Christmas variant of the C-Insight icon: neon Santa hat on the C, neon snowflakes."""
import math, sys
from PIL import Image, ImageDraw, ImageFilter, ImageChops

SRC = "/home/user/c-insight"
OUT = sys.argv[1]
S = 4                      # supersampling
W = 512 * S

def glow(layer, radius, strength=1.0):
    g = layer.filter(ImageFilter.GaussianBlur(radius * S))
    if strength != 1.0:
        a = g.getchannel("A").point(lambda v: min(255, int(v * strength)))
        g.putalpha(a)
    return g

def hat_layer():
    """Santa hat drawn upright on its own canvas, then rotated onto the C."""
    w, h = 300 * S, 300 * S
    hat = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(hat)
    sx = lambda x: x * S
    # cone with a floppy tip to the right
    cone = [(40, 222), (78, 150), (118, 92), (165, 52), (215, 34), (262, 46), (250, 70), (222, 92), (214, 140), (236, 222)]
    cone = [(sx(x), sx(y)) for x, y in cone]
    d.polygon(cone, fill=(232, 22, 58, 255))
    # neon edge highlight
    d.line(cone + [cone[0]], fill=(255, 120, 140, 255), width=5 * S, joint="curve")
    # inner shading
    shade = [(150, 210), (175, 120), (205, 86), (222, 92), (214, 140), (236, 222)]
    d.polygon([(sx(x), sx(y)) for x, y in shade], fill=(170, 10, 45, 255))
    # fur brim
    d.rounded_rectangle([sx(18), sx(205), sx(262), sx(262)], radius=sx(28), fill=(250, 250, 255, 255), outline=(200, 240, 255, 255), width=3 * S)
    for x in range(40, 250, 26):  # fluffy texture
        d.ellipse([sx(x - 11), sx(212), sx(x + 11), sx(236)], fill=(238, 242, 250, 255))
    # pom-pom
    d.ellipse([sx(238), sx(36), sx(292), sx(90)], fill=(250, 250, 255, 255), outline=(200, 240, 255, 255), width=3 * S)
    return hat

def flake(d, cx, cy, r, color, width):
    for k in range(6):
        a = math.pi / 3 * k + math.pi / 6
        x2, y2 = cx + r * math.cos(a), cy + r * math.sin(a)
        d.line([(cx, cy), (x2, y2)], fill=color, width=width)
        for t in (0.55,):  # little branches
            bx, by = cx + r * t * math.cos(a), cy + r * t * math.sin(a)
            for s in (-1, 1):
                b = a + s * math.pi / 4
                d.line([(bx, by), (bx + r * 0.32 * math.cos(b), by + r * 0.32 * math.sin(b))], fill=color, width=width)
    d.ellipse([cx - width, cy - width, cx + width, cy + width], fill=color)

def christmas_512():
    base = Image.open(f"{SRC}/icon-512.png").convert("RGBA").resize((W, W), Image.LANCZOS)
    # snowflakes in the dark areas
    snow = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(snow)
    for (x, y, r, c) in [(452, 236, 22, (120, 240, 255, 255)), (410, 132, 13, (255, 255, 255, 255)), (470, 338, 14, (255, 255, 255, 255)),
                         (64, 470, 15, (120, 240, 255, 255)), (452, 462, 11, (255, 255, 255, 255)), (38, 300, 9, (255, 255, 255, 255)),
                         (330, 492, 8, (120, 240, 255, 255)), (476, 52, 10, (120, 240, 255, 255))]:
        flake(d, x * S, y * S, r * S, c, max(2, int(r / 6)) * S)
    # tiny snow dots
    for (x, y, r) in [(420, 300, 3), (480, 160, 2.5), (100, 500, 2.5), (20, 400, 2), (390, 470, 2.5), (495, 420, 2), (22, 200, 2)]:
        d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=(255, 255, 255, 230))
    out = base
    out = Image.alpha_composite(out, glow(snow, 6, 1.6))
    out = Image.alpha_composite(out, snow)
    # hat, tilted, sitting on the top left of the C
    ANG, scale, target = float(sys.argv[2]) if len(sys.argv) > 2 else 38, float(sys.argv[3]) if len(sys.argv) > 3 else 0.52, (float(sys.argv[4]) if len(sys.argv) > 4 else 150, float(sys.argv[5]) if len(sys.argv) > 5 else 86)
    raw = hat_layer(); cw, ch = raw.size
    hat = raw.rotate(ANG, resample=Image.BICUBIC, expand=True)
    # where the brim centre (140, 233) lands after rotating around the canvas centre
    bx, by = 140 * S - cw / 2, 233 * S - ch / 2; t = math.radians(ANG)
    rx, ry = bx * math.cos(t) + by * math.sin(t), -bx * math.sin(t) + by * math.cos(t)
    rx, ry = rx + hat.width / 2, ry + hat.height / 2
    hat = hat.resize((int(hat.width * scale), int(hat.height * scale)), Image.LANCZOS)
    pos = (int(target[0] * S - rx * scale), int(target[1] * S - ry * scale))
    hl = Image.new("RGBA", (W, W), (0, 0, 0, 0)); hl.alpha_composite(hat, pos)
    red_glow = Image.new("RGBA", (W, W), (255, 30, 70, 0)); red_glow.putalpha(hl.getchannel("A"))
    out = Image.alpha_composite(out, glow(red_glow, 14, 1.3))
    out = Image.alpha_composite(out, hl)
    return out.resize((512, 512), Image.LANCZOS)

icon = christmas_512()
icon.convert("RGB").save(f"{OUT}/icon-512.png", optimize=True)
icon.resize((192, 192), Image.LANCZOS).convert("RGB").save(f"{OUT}/icon-192.png", optimize=True)
icon.resize((180, 180), Image.LANCZOS).convert("RGB").save(f"{OUT}/apple-touch-icon.png", optimize=True)
icon.resize((64, 64), Image.LANCZOS).convert("RGB").save(f"{OUT}/favicon-64.png", optimize=True)
# maskable: same layout as the original maskable icon (logo at 72% on the dark background)
mask = Image.open(f"{SRC}/icon-maskable-512.png").convert("RGB")
bg = mask.getpixel((4, 4))
m = Image.new("RGB", (512, 512), bg)
small = icon.resize((368, 368), Image.LANCZOS).convert("RGB")
m.paste(small, ((512 - 368) // 2, (512 - 368) // 2))
m.save(f"{OUT}/icon-maskable-512.png", optimize=True)
print("done", bg)
