import segno
from PIL import Image, ImageDraw, ImageFilter, ImageFont
URL = "https://zanderlexus.github.io/C-Insight/"
OUT = "/home/user/c-insight/qr"
LOGO = "/home/user/c-insight/icons/regular/icon-512.png"
q = segno.make(URL, error="h", micro=False)
m = q.matrix; n = len(m); B = 4  # quiet zone
def finder(x, y): return (x < 7 and y < 7) or (x >= n - 7 and y < 7) or (x < 7 and y >= n - 7)

def render(bg, fg, eye_outer, eye_inner, glow=None, size=1600):
    cell = size // (n + 2 * B); W = cell * (n + 2 * B)
    img = Image.new("RGB", (W, W), bg); d = ImageDraw.Draw(img)
    # logo hole in the middle (about 22% of the code, safe with level H)
    hole = int(n * 0.24) | 1; h0 = (n - hole) // 2
    for y in range(n):
        for x in range(n):
            if not m[y][x] or finder(x, y): continue
            if h0 - 1 <= x <= h0 + hole and h0 - 1 <= y <= h0 + hole: continue
            px, py = (x + B) * cell, (y + B) * cell; r = cell * 0.42
            d.rounded_rectangle([px + cell*.08, py + cell*.08, px + cell*.92, py + cell*.92], radius=r, fill=fg)
    for fx, fy in [(0, 0), (n - 7, 0), (0, n - 7)]:
        px, py = (fx + B) * cell, (fy + B) * cell
        d.rounded_rectangle([px, py, px + 7*cell, py + 7*cell], radius=cell*1.8, fill=eye_outer)
        d.rounded_rectangle([px + cell, py + cell, px + 6*cell, py + 6*cell], radius=cell*1.2, fill=bg)
        d.rounded_rectangle([px + 2*cell, py + 2*cell, px + 5*cell, py + 5*cell], radius=cell*.9, fill=eye_inner)
    if glow:
        g = img.filter(ImageFilter.GaussianBlur(cell * .6))
        img = Image.blend(img, g, 0)  # keep sharp; glow only around eyes below
    logo = Image.open(LOGO).convert("RGBA"); ls = int(hole * cell * 0.95)
    logo = logo.resize((ls, ls), Image.LANCZOS)
    mask = Image.new("L", (ls, ls), 0); ImageDraw.Draw(mask).rounded_rectangle([0, 0, ls - 1, ls - 1], radius=ls * .22, fill=255)
    pos = ((W - ls) // 2, (W - ls) // 2)
    img.paste(logo, pos, mask)
    return img

dark = render((10, 7, 12), (245, 240, 248), (255, 20, 147), (53, 230, 255))
dark.save(f"{OUT}/c-insight-qr-neon.png")
light = render((255, 255, 255), (10, 7, 12), (10, 7, 12), (214, 0, 120))
light.save(f"{OUT}/c-insight-qr-print.png")
print(n, dark.size)
