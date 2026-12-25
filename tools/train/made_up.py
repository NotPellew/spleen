"""Makes up screens, memes and photographed pages, to teach the small model what the public collections lack."""
import glob
import io
import textwrap
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

FAMILIES = ("DejaVuSans", "DejaVuSerif", "Lato-", "LiberationSans", "LiberationSerif", "LiberationMono", "NotoSans-", "NimbusRoman", "Inter", "Roboto")
FONTS = [file for ending in ("ttf", "otf") for file in glob.glob(f"/usr/share/fonts/**/*.{ending}", recursive=True) if any(family in file for family in FAMILIES)]
WORDS = (
    "the and with your meeting tomorrow thanks please order number total price ich und nicht heute morgen danke bitte rechnung summe haus auto schule we are going home soon what do you think about this photo looks great see you later "
    "payment account settings network battery update message call photo video share like comment reply yes no okay maybe Berlin Koblenz train ticket gate flight weather sunny rain product delivery address street city amount due date invoice tax net gross item quantity"
).split()


def font(r, n):
    return ImageFont.truetype(r.choice(FONTS), n)


def words(r, a, b):
    return " ".join(r.choice(WORDS) for _ in range(r.randint(a, b)))


PHOTOS: list[zipfile.ZipFile | list[str]] = []


def use_photos(archive: Path) -> None:
    """The photos that appear on made-up screens and behind made-up pages."""
    opened = zipfile.ZipFile(archive)
    PHOTOS[:] = [opened, [name for name in opened.namelist() if name.endswith(".jpg")]]


def picture(r):
    archive, names = PHOTOS
    return Image.open(io.BytesIO(archive.read(r.choice(names)))).convert("RGB")


def fit(im, w, h):
    return ImageOps.fit(im, (max(1, int(w)), max(1, int(h))))


def status(r, d, W, ink):
    f = font(r, 30)
    d.text((40, 22), f"{r.randrange(24)}:{r.randrange(60):02}", fill=ink, font=f)
    d.text((W - 130, 22), f"{r.randrange(100)}%", fill=ink, font=f)


def screen(r):
    """Made-up phone and computer screens: chats, lists, articles, galleries, maps, settings, players."""
    W, H = r.choice([(1080, 2400), (1080, 2340), (1170, 2532), (1440, 3120), (1080, 1920), (2400, 1080), (1920, 1080)])
    dark = r.random() < 0.45
    paper = (r.randrange(0, 40),) * 3 if dark else (r.randrange(238, 256),) * 3
    ink = (235, 235, 238) if dark else (25, 25, 30)
    soft = (150, 150, 155)
    accent = tuple(r.randrange(40, 230) for _ in range(3))
    im = Image.new("RGB", (W, H), paper)
    d = ImageDraw.Draw(im)
    kind = r.randrange(7)
    status(r, d, W, ink)
    y = 90
    if kind != 6:
        d.text((50, y + 10), words(r, 1, 3).title(), fill=ink, font=font(r, r.randrange(38, 64)))
        y += 110
    if kind == 0:
        if r.random() < 0.3:
            im.paste(fit(picture(r), W, H - y).filter(ImageFilter.GaussianBlur(r.randrange(0, 9))), (0, y))
        while y < H - 200:
            mine = r.random() < 0.5
            n = r.randint(1, 5)
            f = font(r, r.choice([34, 38, 42]))
            lines = textwrap.wrap(words(r, 1, 28), r.randrange(18, 34))[:n]
            w = min(W * 0.8, max(d.textlength(l, font=f) for l in lines) + 60)
            h = len(lines) * 52 + 40
            x = W - w - 30 if mine else 30
            if r.random() < 0.15:
                h = min(500, H // 4)
                im.paste(fit(picture(r), w, h), (int(x), y))
            else:
                d.rounded_rectangle((x, y, x + w, y + h), 28, fill=accent if mine else ((55, 55, 60) if dark else (228, 228, 232)))
                for i, l in enumerate(lines):
                    d.text((x + 30, y + 18 + i * 52), l, fill=(255, 255, 255) if mine or dark else (20, 20, 20), font=f)
            y += h + r.randrange(12, 40)
        d.rounded_rectangle((30, H - 150, W - 30, H - 50), 50, outline=soft, width=3)
    elif kind == 1:
        rowh = r.randrange(120, 230)
        while y < H - 120:
            if r.random() < 0.6:
                d.ellipse((40, y + 15, 40 + rowh - 40, y + rowh - 25), fill=tuple(r.randrange(60, 240) for _ in range(3)))
            elif r.random() < 0.5:
                im.paste(fit(picture(r), rowh - 30, rowh - 30), (40, y + 10))
            d.text((rowh + 50, y + 20), words(r, 1, 4).title(), fill=ink, font=font(r, 40))
            d.text((rowh + 50, y + 74), words(r, 3, 7), fill=soft, font=font(r, 30))
            d.line((rowh + 50, y + rowh - 2, W, y + rowh - 2), fill=soft)
            y += rowh
    elif kind == 2:
        if r.random() < 0.7:
            h = int(H * r.uniform(0.15, 0.4))
            im.paste(fit(picture(r), W, h), (0, y))
            y += h + 30
        f = font(r, r.randrange(28, 46))
        while y < H - 140:
            for l in textwrap.wrap(words(r, 20, 60), int(W / (f.size * 0.55))):
                d.text((50, y), l, fill=ink, font=f)
                y += int(f.size * 1.5)
            y += 40
    elif kind == 3:
        n = r.choice([2, 3, 4])
        s = W // n
        while y < H:
            for i in range(n):
                im.paste(fit(picture(r), s - 6, s - 6), (i * s + 3, y))
            y += s
            if r.random() < 0.2:
                d.text((40, y + 20), words(r, 1, 2).title(), fill=ink, font=font(r, 40))
                y += 90
    elif kind == 4:
        im.paste((225, 232, 225) if not dark else (38, 44, 52), (0, y, W, H))
        for _ in range(r.randrange(20, 60)):
            a = (r.randrange(W), r.randrange(y, H), r.randrange(W), r.randrange(y, H))
            d.line(a, fill=r.choice([(255, 255, 255), (250, 210, 120), (160, 200, 240), (90, 95, 110)]), width=r.randrange(4, 30))
        for _ in range(12):
            d.text((r.randrange(W - 200), r.randrange(y, H)), words(r, 1, 2).title(), fill=ink, font=font(r, 30))
        d.rounded_rectangle((30, H - 420, W - 30, H - 40), 40, fill=paper)
        d.text((80, H - 370), words(r, 2, 4).title(), fill=ink, font=font(r, 46))
        d.rounded_rectangle((80, H - 200, 400, H - 90), 50, fill=accent)
    elif kind == 5:
        for _ in range(40):
            if y > H - 150:
                break
            d.text((60, y + 30), words(r, 1, 4).capitalize(), fill=ink, font=font(r, 38))
            on = r.random() < 0.5
            d.rounded_rectangle((W - 170, y + 30, W - 60, y + 90), 30, fill=accent if on else soft)
            y += 130
    else:
        im.paste(fit(picture(r), W, H).filter(ImageFilter.GaussianBlur(r.randrange(20, 60))) if r.random() < 0.5 else Image.new("RGB", (W, H), (0, 0, 0)), (0, 0))
        s = min(W, H) - 160
        im.paste(fit(picture(r), s, s * r.uniform(0.56, 1)), ((W - s) // 2, int(H * 0.2)))
        status(r, d, W, (255, 255, 255))
        d.text((80, int(H * 0.75)), words(r, 1, 4).title(), fill=(255, 255, 255), font=font(r, 54))
        d.line((80, int(H * 0.85), W - 80, int(H * 0.85)), fill=(200, 200, 200), width=8)
    return im


def meme(r):
    im = picture(r)
    w, h = im.size
    im = im.resize((900, int(900 * h / w)))
    w, h = im.size
    if r.random() < 0.5:
        b = r.randrange(120, 300)
        c = Image.new("RGB", (w, h + b), r.choice([(255, 255, 255), (0, 0, 0)]))
        c.paste(im, (0, b))
        d = ImageDraw.Draw(c)
        ink = (0, 0, 0) if c.getpixel((2, 2))[0] else (255, 255, 255)
        f = font(r, r.randrange(44, 70))
        for i, l in enumerate(textwrap.wrap(words(r, 4, 14).capitalize(), 26)[:4]):
            d.text((30, 20 + i * (f.size + 8)), l, fill=ink, font=f)
        return c
    d = ImageDraw.Draw(im)
    f = font(r, r.randrange(60, 100))
    for y in (20, h - f.size - 40) if r.random() < 0.6 else (r.choice([20, h - f.size - 40]),):
        t = words(r, 2, 4).upper()
        d.text((w / 2, y), t, fill=(255, 255, 255), font=f, stroke_width=5, stroke_fill=(0, 0, 0), anchor="ma")
    return im


def sheet(r):
    """A made-up page: letter, table, receipt, form or notes."""
    receipt = r.random() < 0.35
    W, H = (r.randrange(420, 640), r.randrange(900, 2000)) if receipt else r.choice([(1240, 1754), (1754, 1240), (1000, 1414)])
    p = r.randrange(225, 256)
    im = Image.new("RGB", (W, H), (p, p, max(0, p - r.randrange(0, 14))))
    d = ImageDraw.Draw(im)
    y = 50
    f = font(r, r.randrange(20, 30))
    ink = (r.randrange(0, 80),) * 3
    d.text((W // 2, y), words(r, 1, 3).upper(), fill=ink, font=font(r, r.randrange(32, 56)), anchor="ma")
    y += 100
    while y < H - 60:
        k = r.random()
        if receipt or k < 0.3:
            for _ in range(r.randint(3, 10)):
                d.text((40, y), words(r, 1, 3)[:24], fill=ink, font=f)
                d.text((W - 40, y), f"{r.randrange(200)}.{r.randrange(100):02}", fill=ink, font=f, anchor="ra")
                y += int(f.size * 1.5)
        elif k < 0.8:
            for l in textwrap.wrap(words(r, 20, 70), int((W - 120) / (f.size * 0.52))):
                d.text((60, y), l, fill=ink, font=f)
                y += int(f.size * 1.45)
        else:
            for _ in range(r.randint(2, 6)):
                d.rectangle((60, y, W - 60, y + 50), outline=ink)
                d.text((70, y + 12), words(r, 1, 3), fill=ink, font=f)
                y += 50
        y += r.randrange(20, 60)
    return im.crop((0, 0, W, min(H, y + 30)))


def scan(r):
    """A page as a scanner or printer driver makes it: flat, whole, and often not full."""
    s = sheet(r)
    end = s.height if r.random() < 0.3 else r.randrange(min(300, s.height // 2), s.height)
    high = max(end, int(s.width * r.choice([0.7, 1, 1.29, 1.33, 1.41, 1.41])))
    paper = s.getpixel((2, 2)) if r.random() < 0.4 else (255, 255, 255)
    page = Image.new("RGB", (s.width, high), paper)
    page.paste(s.crop((0, 0, s.width, end)).point([min(255, n * 255 // min(s.getpixel((2, 2)))) for n in range(256)] * 3) if paper == (255, 255, 255) else s.crop((0, 0, s.width, end)))
    return page.rotate(r.gauss(0, 1), fillcolor=paper, resample=Image.Resampling.BILINEAR) if r.random() < 0.4 else page


def scanned(r, page):
    """A printed page, often as an old scanner, copier or fax leaves it: grey, skewed, blurred, dirty."""
    if page.width == page.height:  # DocLayNet squeezes its pages into squares
        page = page.resize((page.width, int(page.width * r.uniform(1.27, 1.45))))
    page = page.convert("RGB")
    if r.random() < 0.35:
        return page
    if r.random() < 0.6:
        page = page.filter(ImageFilter.GaussianBlur(r.uniform(0.3, 1.6)))
    values = np.asarray(page if r.random() < 0.15 else page.convert("L").convert("RGB")).astype(np.float32)
    noise = np.random.default_rng(r.randrange(2**32))
    values = values * r.uniform(0.75, 1) + r.uniform(0, 30) + noise.normal(0, r.uniform(0, 14), values.shape[:2])[:, :, None]
    if r.random() < 0.4:
        values = (values > r.uniform(110, 200)) * 255.0
    for _ in range(r.randrange(0, 60)):
        y, x, size = r.randrange(page.height), r.randrange(page.width), r.randrange(1, 6)
        values[y:y + size, x:x + size] = r.randrange(0, 120)
    page = Image.fromarray(values.clip(0, 255).astype(np.uint8))
    edge = (r.choice([0, 30, 255, 255]),) * 3
    page = page.rotate(r.gauss(0, 1.2), fillcolor=edge, resample=Image.Resampling.BILINEAR)
    return ImageOps.expand(page, r.randrange(1, 40), edge) if r.random() < 0.3 else page


def shot_of_sheet(r):
    s = sheet(r)
    bg = (
        fit(picture(r).filter(ImageFilter.GaussianBlur(r.randrange(0, 6))), 1200, 1600)
        if r.random() < 0.6
        else Image.new("RGB", (1200, 1600), tuple(r.randrange(30, 200) for _ in range(3)))
    )
    if r.random() < 0.5:
        bg = bg.rotate(90, expand=True)
    k = min(bg.width / s.width, bg.height / s.height) * r.uniform(0.65, 1.15)
    s = s.resize((int(s.width * k), int(s.height * k))).rotate(r.gauss(0, 7), expand=True, fillcolor=(1, 2, 3), resample=Image.Resampling.BILINEAR)
    m = Image.fromarray((np.asarray(s) != (1, 2, 3)).any(-1))
    if r.random() < 0.4:
        s = s.filter(ImageFilter.GaussianBlur(1))
    bg.paste(s, ((bg.width - s.width) // 2 + r.randrange(-60, 60), (bg.height - s.height) // 2 + r.randrange(-60, 60)), m)
    a = np.asarray(bg).astype(np.float32)
    g = np.linspace(r.uniform(0.6, 1), r.uniform(0.6, 1), a.shape[r.randrange(2)])
    g = g[:, None, None] if len(g) == a.shape[0] else g[None, :, None]
    return Image.fromarray((a * g * np.array([r.uniform(0.9, 1), r.uniform(0.88, 1), r.uniform(0.7, 1)])).clip(0, 255).astype(np.uint8))


def window(r, w, h):
    """What a program shows: text, code, a page with pictures, a dialog or a file list."""
    dark = r.random() < 0.4
    paper = (r.randrange(10, 50),) * 3 if dark else (r.randrange(235, 256),) * 3
    ink = (220, 220, 225) if dark else (30, 30, 35)
    accent = tuple(r.randrange(40, 230) for _ in range(3))
    im = Image.new("RGB", (w, h), paper)
    d = ImageDraw.Draw(im)
    bar = r.randrange(28, 60)
    d.rectangle((0, 0, w, bar), fill=tuple(max(0, c - 18) for c in paper) if r.random() < 0.7 else accent)
    for i in range(3):
        d.ellipse((12 + i * 22, bar // 2 - 7, 26 + i * 22, bar // 2 + 7), fill=r.choice([accent, (230, 90, 80), (150, 150, 150)]))
    d.text((90, bar // 2 - 9), words(r, 1, 4).title(), fill=ink, font=font(r, 17))
    kind, y, size = r.randrange(5), bar + 16, r.randrange(13, 24)
    f = font(r, size)
    side = r.randrange(120, 260) if w > 600 and r.random() < 0.6 else 0
    if side:
        d.rectangle((0, bar, side, h), fill=tuple(max(0, c - 10) for c in paper))
        for row in range(y, h - 30, 34):
            d.text((18, row), words(r, 1, 2)[: side // 10], fill=ink, font=font(r, 15))
    x = side + 20
    if kind == 0:
        while y < h - size:
            for line in textwrap.wrap(words(r, 15, 60), max(8, int((w - x - 20) / (size * 0.55)))):
                d.text((x, y), line, fill=ink, font=f)
                y += int(size * 1.5)
            y += size
    elif kind == 1:
        while y < h - size:
            at = x + r.randrange(5) * 24
            for word in words(r, 1, 7).split():
                d.text((at, y), word, fill=r.choice([ink, accent, (200, 120, 60), (90, 160, 90)]), font=f)
                at += d.textlength(word + " ", font=f)
            y += int(size * 1.4)
    elif kind == 2:
        while y < h - 60:
            wide, high = r.randrange(120, 420), r.randrange(90, 260)
            im.paste(fit(picture(r), wide, high), (x, y))
            d.text((x + wide + 16, y + 6), words(r, 2, 5).capitalize(), fill=ink, font=font(r, size + 8))
            for i in range(3):
                d.text((x + wide + 16, y + 46 + i * 28), words(r, 3, 9), fill=ink, font=f)
            y += high + 24
    elif kind == 3:
        for row in range(y, h - 30, r.randrange(26, 44)):
            d.rectangle((x, row, x + 18, row + 18), fill=accent)
            d.text((x + 30, row), words(r, 1, 4), fill=ink, font=f)
            d.text((w - 120, row), f"{r.randrange(999)} KB", fill=ink, font=f)
    else:
        d.text((x, y), words(r, 2, 5).capitalize(), fill=ink, font=font(r, size + 10))
        for i, line in enumerate(textwrap.wrap(words(r, 8, 30), max(8, int((w - x - 20) / (size * 0.55))))):
            d.text((x, y + 60 + i * 28), line, fill=ink, font=f)
        d.rounded_rectangle((w - 170, h - 60, w - 30, h - 20), 8, fill=accent)
    return im


def desktop(r):
    """A computer's screen: windows on a wallpaper or filling it, with a bar at an edge."""
    w, h = r.choice([(1920, 1080), (2560, 1440), (1440, 900), (1366, 768), (1512, 982), (2560, 1080), (1280, 1024)])
    if r.random() < 0.35:
        im = window(r, w, h)
    else:
        im = fit(picture(r), w, h) if r.random() < 0.7 else Image.new("RGB", (w, h), tuple(r.randrange(256) for _ in range(3)))
        for _ in range(r.choice([0, 1, 1, 2, 3, 5, 8])):
            wide, high = int(w * r.uniform(0.25, 0.8)), int(h * r.uniform(0.25, 0.85))
            im.paste(window(r, wide, high), (r.randrange(-wide // 4, w - wide // 2), r.randrange(0, h - high // 2)))
    d = ImageDraw.Draw(im)
    bar, tone = r.randrange(30, 64), (r.choice([r.randrange(10, 50), r.randrange(215, 250)]),) * 3
    ink = (240, 240, 240) if tone[0] < 100 else (20, 20, 20)
    top = 0 if r.random() < 0.3 else h - bar
    d.rectangle((0, top, w, top + bar), fill=tone)
    start = 20 if r.random() < 0.5 else w // 3
    for i in range(r.randrange(4, 16)):
        d.rounded_rectangle((start + i * (bar + 6), top + 7, start + i * (bar + 6) + bar - 14, top + bar - 7), 6, fill=tuple(r.randrange(40, 240) for _ in range(3)))
    d.text((w - 110, top + bar // 2 - 10), f"{r.randrange(24)}:{r.randrange(60):02}", fill=ink, font=font(r, 18))
    if r.random() < 0.3:
        for i in range(r.randrange(2, 9)):
            d.rounded_rectangle((26, 80 + i * 96, 74, 128 + i * 96), 8, fill=tuple(r.randrange(40, 240) for _ in range(3)))
            d.text((20, 132 + i * 96), words(r, 1, 1), fill=(255, 255, 255), font=font(r, 14))
    return im


def home(r):
    """A phone's home or lock screen: icons, widgets or a clock on a wallpaper."""
    w, h = r.choice([(1080, 2400), (1080, 2340), (1170, 2532), (1440, 3120), (750, 1334)])
    im = fit(picture(r), w, h) if r.random() < 0.75 else Image.new("RGB", (w, h), tuple(r.randrange(256) for _ in range(3)))
    d = ImageDraw.Draw(im)
    status(r, d, w, (255, 255, 255))
    if r.random() < 0.3:
        d.text((w // 2, h * 0.18), f"{r.randrange(24):02}:{r.randrange(60):02}", fill=(255, 255, 255), font=font(r, w // 5), anchor="ma")
        for i in range(r.randrange(0, 5)):
            top = int(h * 0.4) + i * 200
            d.rounded_rectangle((40, top, w - 40, top + 180), 40, fill=(235, 235, 238))
            d.text((180, top + 34), words(r, 1, 3).title(), fill=(20, 20, 20), font=font(r, 38))
            d.text((180, top + 92), words(r, 3, 6), fill=(90, 90, 90), font=font(r, 32))
        return im
    columns, rows = r.choice([4, 5]), r.randrange(1, 7)
    cell, bottom = w // columns, h - 180
    for row in range(rows):
        for column in range(columns):
            if r.random() < 0.12:
                continue
            x, y, size = column * cell + cell // 5, bottom - (row + 1) * int(cell * 1.25), cell * 3 // 5
            shape = d.ellipse if r.random() < 0.5 else lambda box, fill: d.rounded_rectangle(box, size // 4, fill=fill)
            shape((x, y, x + size, y + size), fill=tuple(r.randrange(256) for _ in range(3)))
            d.text((x + size // 2, y + size + 10), words(r, 1, 1).title(), fill=(255, 255, 255), font=font(r, 28), anchor="ma")
    if r.random() < 0.5:
        d.rounded_rectangle((50, 160, w - 50, 560), 50, fill=tuple(r.randrange(256) for _ in range(3)))
        d.text((100, 220), words(r, 1, 3).title(), fill=(255, 255, 255), font=font(r, 60))
    return im


def story(r):
    """A photo or video that fills a phone app, with the app's buttons over it."""
    w, h = r.choice([(1080, 2400), (1080, 2340), (1170, 2532), (1080, 1920)])
    im = Image.new("RGB", (w, h), (0, 0, 0))
    high = h if r.random() < 0.6 else int(w * r.uniform(0.6, 1.4))
    im.paste(fit(picture(r), w, high), (0, (h - high) // 2))
    d = ImageDraw.Draw(im)
    white = (255, 255, 255)
    status(r, d, w, white)
    parts = r.randrange(0, 7)
    for i in range(parts):
        d.rounded_rectangle((20 + i * (w - 40) // parts, 90, 10 + (i + 1) * (w - 40) // parts, 98), 4, fill=white if i < 2 else (170, 170, 170))
    d.ellipse((40, 130, 130, 220), fill=tuple(r.randrange(256) for _ in range(3)), outline=white, width=4)
    d.text((155, 150), words(r, 1, 2), fill=white, font=font(r, 38))
    for i in range(r.randrange(0, 6)):
        top = h * 0.45 + i * 170
        d.ellipse((w - 130, top, w - 40, top + 90), outline=white, width=8)
        d.text((w - 85, top + 100), f"{r.randrange(999)}K", fill=white, font=font(r, 28), anchor="ma")
    for i, line in enumerate(textwrap.wrap(words(r, 3, 18), 34)[:3]):
        d.text((50, h - 380 + i * 52), line, fill=white, font=font(r, 38), stroke_width=1, stroke_fill=(60, 60, 60))
    if r.random() < 0.6:
        d.rounded_rectangle((40, h - 170, w - 240, h - 70), 50, outline=white, width=4)
        d.text((90, h - 145), words(r, 1, 2), fill=white, font=font(r, 34))
    return im


def drawing(r):
    """Nothing, a colour gradient, or a few shapes: no photo, but nothing to tidy away either."""
    w, h = r.choice([(800, 600), (640, 480), (1000, 1000), (1600, 1200), (1200, 1600), (900, 640), (1080, 1920)])

    def colour():
        return tuple(r.randrange(256) for _ in range(3)) if r.random() < 0.7 else (r.choice([0, 255, r.randrange(256)]),) * 3

    im = Image.new("RGB", (w, h), colour())
    if r.random() < 0.3:
        im = Image.composite(im, Image.new("RGB", (w, h), colour()), Image.linear_gradient("L").rotate(r.choice([0, 90, 180])).resize((w, h)))
    d = ImageDraw.Draw(im)
    largest = r.uniform(0.05, 0.6)
    for _ in range(r.choice([0, 0, 1, 3, 10, 40, 160])):
        x, y, wide, high = r.randrange(-50, w), r.randrange(-50, h), r.randrange(10, 12 + int(w * largest)), r.randrange(10, 12 + int(h * largest))
        kind = r.randrange(4)
        if kind < 2:
            d.ellipse((x, y, x + wide, y + (wide if kind else high)), fill=colour())
        elif kind == 2:
            d.polygon([(x + r.randrange(wide), y + r.randrange(high)) for _ in range(r.randrange(3, 7))], fill=colour())
        else:
            d.line([(x + r.randrange(wide), y + r.randrange(high)) for _ in range(r.randrange(2, 9))], fill=colour(), width=r.randrange(2, 24), joint="curve")
    return im


KINDS = {"screen": screen, "desktop": desktop, "home": home, "story": story, "meme": meme, "sheet": shot_of_sheet, "scan": scan, "drawing": drawing}
