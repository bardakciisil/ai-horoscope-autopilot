"""Draws the daily images with Pillow: 2 feed posts (1080x1350, six signs each) and the Reel text slides (1080x1920).

Text is rendered by code (not by an image model) so Turkish characters are always correct.
"""
import hashlib
import math
import random
from datetime import date
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import config
from .signs import PAGES, tr_date, tr_upper
from .topics import TOPICS

GOLD = (236, 203, 128)
GOLD_SOFT = (236, 203, 128, 110)
WHITE = (247, 243, 255)
MUTED = (203, 192, 230)
PINK = (255, 150, 195)

FONT_FILES = {"title": "Cinzel.ttf", "body": "Montserrat.ttf", "symbol": "NotoSansSymbols.ttf"}


@lru_cache(maxsize=None)
def font(kind: str, size: int, weight: int = 400) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(config.FONTS / FONT_FILES[kind]), size)
    try:
        f.set_variation_by_axes([weight])
    except (OSError, AttributeError):
        pass
    return f


def _seed(*parts) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16)


# ---------------------------------------------------------------- background

def starfield(w: int, h: int, seed: int, hue: str = "violet") -> Image.Image:
    rnd = random.Random(seed)
    stops = {
        "violet": [(10, 8, 34), (34, 16, 70), (58, 22, 92), (14, 8, 38)],
        "rose": [(16, 6, 30), (56, 14, 64), (92, 24, 86), (20, 8, 40)],
    }[hue]
    grad = Image.new("RGB", (1, 256))
    for y in range(256):
        t = y / 255 * (len(stops) - 1)
        i = min(int(t), len(stops) - 2)
        f = t - i
        grad.putpixel((0, y), tuple(int(stops[i][c] + (stops[i + 1][c] - stops[i][c]) * f) for c in range(3)))
    img = grad.resize((w, h), Image.BICUBIC).convert("RGBA")

    # nebula clouds
    sw, sh = w // 8, h // 8
    neb = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    nd = ImageDraw.Draw(neb)
    colors = [(200, 70, 170), (120, 70, 220), (60, 90, 200), (230, 120, 160)]
    for _ in range(9):
        cx, cy = rnd.uniform(-0.1, 1.1) * sw, rnd.uniform(-0.1, 1.1) * sh
        rx, ry = rnd.uniform(0.15, 0.45) * sw, rnd.uniform(0.08, 0.25) * sh
        c = rnd.choice(colors)
        nd.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(*c, rnd.randint(35, 80)))
    neb = neb.filter(ImageFilter.GaussianBlur(sw / 12)).resize((w, h), Image.BICUBIC)
    img = Image.alpha_composite(img, neb)

    # stars
    stars = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stars)
    for _ in range(int(w * h / 1400)):
        x, y = rnd.uniform(0, w), rnd.uniform(0, h)
        r = rnd.choice([0.6, 0.8, 1, 1, 1.3, 1.6])
        sd.ellipse((x - r, y - r, x + r, y + r), fill=(255, 250, 240, rnd.randint(70, 230)))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for _ in range(int(w * h / 40000)):
        x, y, r = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(4, 9)
        gd.ellipse((x - r, y - r, x + r, y + r), fill=(255, 235, 210, 150))
        sparkle(sd, x, y, r * rnd.uniform(1.6, 2.6), (255, 248, 235, 230))
    img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(6)))
    return Image.alpha_composite(img, stars)


def sparkle(d: ImageDraw.ImageDraw, x: float, y: float, r: float, fill) -> None:
    k = r * 0.22
    d.polygon([(x, y - r), (x + k, y - k), (x + r, y), (x + k, y + k), (x, y + r), (x - k, y + k), (x - r, y), (x - k, y - k)], fill=fill)


def heart(d: ImageDraw.ImageDraw, cx: float, cy: float, size: float, fill) -> None:
    s = size / 34
    pts = []
    for i in range(60):
        t = 2 * math.pi * i / 60
        pts.append((cx + 16 * math.sin(t) ** 3 * s, cy - (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) * s))
    d.polygon(pts, fill=fill)


def coin(d: ImageDraw.ImageDraw, cx: float, cy: float, size: float, fill) -> None:
    r = size / 2
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=fill)
    ri = r * 0.74
    d.ellipse((cx - ri, cy - ri, cx + ri, cy + ri), outline=(120, 80, 20, 255), width=max(2, int(r * 0.1)))
    sparkle(d, cx, cy, r * 0.5, (120, 80, 20, 255))


def leaf(d: ImageDraw.ImageDraw, cx: float, cy: float, size: float, fill) -> None:
    h, w = size / 2, size * 0.3
    pts = []
    for i in range(41):  # two arcs from tip to tip, tilted 35 degrees
        t = i / 40
        pts.append((w * math.sin(math.pi * t), -h + 2 * h * t))
    for i in range(41):
        t = i / 40
        pts.append((-w * math.sin(math.pi * t), h - 2 * h * t))
    a = math.radians(35)
    rot = [(cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a)) for x, y in pts]
    d.polygon(rot, fill=fill)
    vein = (20, 70, 40, 255)
    d.line([(cx + h * 0.9 * math.sin(a), cy - h * 0.9 * math.cos(a)), (cx - h * 1.15 * math.sin(a), cy + h * 1.15 * math.cos(a))],
           fill=vein, width=max(2, int(size * 0.05)))


def topic_icon(topic: str, d: ImageDraw.ImageDraw, cx: float, cy: float, size: float, alpha: int = 255) -> None:
    t = TOPICS[topic]
    {"heart": heart, "coin": coin, "leaf": leaf}[t["icon"]](d, cx, cy, size, (*t["color"], alpha))


# ---------------------------------------------------------------- text helpers

def wrap(text: str, f: ImageFont.FreeTypeFont, max_w: float) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if f.getlength(trial) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def fit(text: str, kind: str, weight: int, max_w: float, max_h: float, start: int, minimum: int, spacing: float = 1.32):
    """Largest font size where the wrapped text fits the box. Returns (font, lines, line_height)."""
    for size in range(start, minimum - 1, -1):
        f = font(kind, size, weight)
        lines = wrap(text, f, max_w)
        lh = round(size * spacing)
        if len(lines) * lh <= max_h:
            return f, lines, lh
    f = font(kind, minimum, weight)
    lh = round(minimum * spacing)
    lines = wrap(text, f, max_w)[: max(1, int(max_h // lh))]
    return f, lines, lh


def fit_width(text: str, kind: str, weight: int, max_w: float, start: int) -> ImageFont.FreeTypeFont:
    size = start
    while size > 12 and font(kind, size, weight).getlength(text) > max_w:
        size -= 1
    return font(kind, size, weight)


def moon_line(d: ImageDraw.ImageDraw, cx: float, y: float, text: str, size: int, fill) -> None:
    sym, body = font("symbol", size + 4, 500), font("body", size, 500)
    w = sym.getlength("☽") + 10 + body.getlength(text)
    x = cx - w / 2
    d.text((x, y), "☽", font=sym, fill=fill, anchor="lm")
    d.text((x + sym.getlength("☽") + 10, y), text, font=body, fill=fill, anchor="lm")


# ---------------------------------------------------------------- feed posts

def cover(art: Image.Image, w: int, h: int, darken: int = 70) -> Image.Image:
    """Scale/crop AI art to fill w x h, dim it a little and add dark scrims behind the header and footer."""
    s = max(w / art.width, h / art.height)
    art = art.convert("RGB").resize((round(art.width * s), round(art.height * s)), Image.LANCZOS)
    left, top = (art.width - w) // 2, (art.height - h) // 2
    img = art.crop((left, top, left + w, top + h)).convert("RGBA")
    shade = Image.new("RGBA", (w, h), (8, 4, 24, darken))
    sd = ImageDraw.Draw(shade)
    band = int(h * 0.17)
    for y in range(band):  # header scrim
        sd.line((0, y, w, y), fill=(8, 4, 24, int(darken + (170 - darken) * (1 - y / band))))
    for y in range(h - 90, h):  # footer scrim
        sd.line((0, y, w, y), fill=(8, 4, 24, 160))
    return Image.alpha_composite(img, shade)


def post_image(day: date, page: int, content: dict, sky: dict, out: Path, art: Image.Image | None = None) -> Path:
    W, H = 1080, 1350
    img = cover(art, W, H) if art is not None else starfield(W, H, _seed(day, "post", page), "violet")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    title = "GÜNLÜK BURÇ YORUMLARI"
    tf = fit_width(title, "title", 800, W - 200, 50)
    d.text((W / 2, 66), title, font=tf, fill=GOLD, anchor="mm")
    tw = tf.getlength(title) / 2
    sparkle(d, W / 2 - tw - 34, 64, 14, GOLD)
    sparkle(d, W / 2 + tw + 34, 64, 14, GOLD)
    d.text((W / 2, 122), tr_date(day), font=font("body", 28, 500), fill=WHITE, anchor="mm")
    moon_line(d, W / 2, 166, sky["badge"], 22, MUTED)

    top, bottom, gap, n = 206, 1274, 12, 6
    ch = (bottom - top - gap * (n - 1)) / n
    for i, (key, name, glyph, _e, dates) in enumerate(PAGES[page]):
        y0 = top + i * (ch + gap)
        d.rounded_rectangle((36, y0, W - 36, y0 + ch), radius=24, fill=(16, 8, 42, 180 if art is not None else 200), outline=GOLD_SOFT, width=2)
        cx, cy, r = 36 + 22 + 54, y0 + ch / 2, 54
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(236, 203, 128, 30), outline=GOLD, width=3)
        d.text((cx, cy + 2), glyph, font=font("symbol", 62, 600), fill=GOLD, anchor="mm")

        x0, x1 = cx + r + 28, W - 36 - 26
        name_f = font("title", 34, 800)
        f, lines, lh = fit(content["general"][key], "body", 500, x1 - x0, ch - 30 - 48, 25, 18)
        block = 40 + 8 + len(lines) * lh
        ty = y0 + (ch - block) / 2
        nm = tr_upper(name)
        d.text((x0, ty + 32), nm, font=name_f, fill=GOLD, anchor="ls")
        d.text((x0 + name_f.getlength(nm) + 16, ty + 32), dates, font=font("body", 19, 500), fill=MUTED, anchor="ls")
        for j, line in enumerate(lines):
            d.text((x0, ty + 48 + j * lh + lh / 2), line, font=f, fill=WHITE, anchor="lm")

    foot = f"@{config.ACCOUNT}"
    ff = font("body", 24, 600)
    d.text((W / 2, 1312), foot, font=ff, fill=GOLD, anchor="mm")
    d.text((W - 50, 1312), f"{page}/2", font=font("body", 22, 600), fill=MUTED, anchor="rm")
    d.text((50, 1312), "Diğer burçlar diğer gönderide" if page == 1 else "İlk 6 burç diğer gönderide",
           font=font("body", 18, 500), fill=MUTED, anchor="lm")

    out.parent.mkdir(parents=True, exist_ok=True)
    Image.alpha_composite(img, layer).convert("RGB").save(out, "JPEG", quality=93, optimize=True)
    return out


# ---------------------------------------------------------------- reel slides (transparent, laid over the video)

RW, RH = 1080, 1920
CARD_FILL = (14, 7, 36, 165)


def _canvas():
    im = Image.new("RGBA", (RW, RH), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def reel_intro(day: date, content: dict, sky: dict, out: Path) -> Path:
    t = TOPICS[content["topic"]]
    im, d = _canvas()
    x0, x1, y0, y1 = 70, RW - 70, 580, 1290
    d.rounded_rectangle((x0, y0, x1, y1), radius=40, fill=CARD_FILL, outline=GOLD_SOFT, width=3)
    topic_icon(content["topic"], d, RW / 2, y0 + 110, 70, 235)
    sparkle(d, RW / 2 - 90, y0 + 80, 18, GOLD)
    sparkle(d, RW / 2 + 92, y0 + 125, 13, GOLD)
    d.text((RW / 2, y0 + 230), "GÜNLÜK", font=font("title", 46, 600), fill=MUTED, anchor="mm")
    tf = fit_width(t["title"], "title", 800, x1 - x0 - 80, 92)
    d.text((RW / 2, y0 + 320), t["title"], font=tf, fill=GOLD, anchor="mm")
    d.text((RW / 2, y0 + 410), tr_date(day), font=font("body", 36, 500), fill=WHITE, anchor="mm")
    f, lines, lh = fit(content["reel_hook"], "body", 600, x1 - x0 - 120, 180, 50, 34)
    for j, line in enumerate(lines):
        d.text((RW / 2, y0 + 520 + j * lh), line, font=f, fill=WHITE, anchor="mm")
    planet = t["planet"]
    moon_line(d, RW / 2, y1 - 70, f"Ay {sky['planets']['Ay']['sign']} · {planet} {sky['planets'][planet]['sign']} burcunda",
              28, MUTED)
    im.save(out)
    return out


def reel_sign(sign: tuple, text: str, topic: str, out: Path) -> Path:
    key, name, glyph, _e, dates = sign
    im, d = _canvas()
    x0, x1 = 70, RW - 70
    f, lines, lh = fit(text, "body", 500, x1 - x0 - 110, 420, 50, 36, spacing=1.38)
    body_h = len(lines) * lh
    card_h = 300 + body_h + 80
    y0 = 980 - card_h / 2  # centred a little above the middle (Reels UI covers the bottom)
    y1 = y0 + card_h
    d.rounded_rectangle((x0, y0, x1, y1), radius=40, fill=CARD_FILL, outline=GOLD_SOFT, width=3)

    cx, cy, r = RW / 2, y0, 100
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(30, 14, 60, 255), outline=GOLD, width=5)
    d.text((cx, cy + 4), glyph, font=font("symbol", 116, 600), fill=GOLD, anchor="mm")

    d.text((RW / 2, y0 + 160), tr_upper(name), font=font("title", 86, 800), fill=GOLD, anchor="mm")
    d.text((RW / 2, y0 + 228), dates, font=font("body", 30, 500), fill=MUTED, anchor="mm")
    lab_f = font("body", 28, 700)
    label = TOPICS[topic]["label"]
    lw = lab_f.getlength(label)
    topic_icon(topic, d, RW / 2 - lw / 2 - 26, y0 + 278, 26)
    d.text((RW / 2 + 12, y0 + 278), label, font=lab_f, fill=TOPICS[topic]["color"], anchor="mm")
    for j, line in enumerate(lines):
        d.text((RW / 2, y0 + 340 + j * lh + lh / 2), line, font=f, fill=WHITE, anchor="mm")
    im.save(out)
    return out


def reel_outro(topic: str, out: Path) -> Path:
    im, d = _canvas()
    x0, x1, y0, y1 = 70, RW - 70, 640, 1300
    d.rounded_rectangle((x0, y0, x1, y1), radius=40, fill=CARD_FILL, outline=GOLD_SOFT, width=3)
    topic_icon(topic, d, RW / 2, y0 + 100, 60, 235)
    l1, l2 = TOPICS[topic]["outro"]
    d.text((RW / 2, y0 + 210), l1, font=font("body", 44, 600), fill=WHITE, anchor="mm")
    d.text((RW / 2, y0 + 270), l2, font=font("body", 44, 600), fill=WHITE, anchor="mm")
    d.text((RW / 2, y0 + 380), "TAKİP ET", font=font("title", 52, 800), fill=GOLD, anchor="mm")
    d.text((RW / 2, y0 + 450), f"@{config.ACCOUNT}", font=font("body", 40, 600), fill=GOLD, anchor="mm")
    d.text((RW / 2, y0 + 545), "Her gün 11:00 günlük · 14:00 aşk, para, sağlık", font=font("body", 30, 500), fill=MUTED, anchor="mm")
    im.save(out)
    return out


def reel_background(day: date, out: Path, art: Image.Image | None = None) -> Path:
    """Still background used when no Veo clip is available (slightly larger than 9:16 so it can drift)."""
    img = cover(art, 1188, 2112, darken=40) if art is not None else starfield(1188, 2112, _seed(day, "reel"), "rose")
    img.convert("RGB").save(out, "JPEG", quality=94)
    return out
