"""The picture behind the whole window. Made larger than the window, so that it can drift slowly."""
import colorsys, io, random

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageStat

import landsat

KINDS = {"cover": "Album glow", "space": "From space", "aurora": "Aurora", "orbit": "Night orbit", "plain": "Plain colour"}
ROOM = 1.2  # how much larger than the window


def rgb(colour):
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))


def accent(tint, fallback):
    """A bright colour that belongs to the cover."""
    h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb(tint)))
    if s < .12:
        return fallback
    return "#%02x%02x%02x" % tuple(round(c * 255) for c in colorsys.hsv_to_rgb(h, min(.62, max(.4, s)), 1))


def fill(im, w, h):
    """Crop to the shape of the window, then scale."""
    k = max(w / im.width, h / im.height)
    cw, ch = w / k, h / k
    x, y = max(0, (im.width - cw) / 2), max(0, (im.height - ch) / 2)
    return im.resize((w, h), Image.BICUBIC, (x, y, min(im.width, x + cw), min(im.height, y + ch)))


def dim(im, most):
    """Dark enough for white words."""
    mean = ImageStat.Stat(im.convert("L")).mean[0]
    return ImageEnhance.Brightness(im).enhance(min(1, most / max(1, mean)))


def cover(w, h, art, tint, seed):
    im = Image.open(io.BytesIO(art)).convert("RGB").resize((64, 64))
    im = ImageEnhance.Color(im.filter(ImageFilter.GaussianBlur(7))).enhance(1.5)
    return dim(fill(im, w, h), 62)


def space(w, h, art, tint, seed):
    names = sorted(p.name for p in landsat.FOLDER.glob("*.jpg"))
    im = landsat.photo(random.Random(seed).choice(names)).rotate(90, expand=True)
    return dim(fill(im, w, h).filter(ImageFilter.GaussianBlur(max(1, h / 260))), 52)


def aurora(w, h, art, tint, seed):
    r, base = random.Random(seed), rgb(tint)
    hue, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in base))
    im = Image.new("RGB", (160, 100), tuple(round(c * .28) for c in base))
    d = ImageDraw.Draw(im)
    for n in range(7):
        colour = tuple(round(c * 255) for c in colorsys.hsv_to_rgb((hue + r.uniform(-.14, .2)) % 1, .65, r.uniform(.35, .75)))
        x, lean, wide = r.uniform(-10, 160), r.uniform(-45, 45), r.uniform(8, 22)
        d.polygon([(x, -10), (x + wide, -10), (x + lean + wide * 1.6, r.uniform(60, 105)), (x + lean, r.uniform(60, 105))], fill=colour)
    return dim(fill(im.filter(ImageFilter.GaussianBlur(8)), w, h), 62)


def orbit(w, h, art, tint, seed):
    """The edge of the Earth from a satellite, under a field of stars."""
    small = Image.new("RGB", (240, 140), (5, 7, 16))
    d = ImageDraw.Draw(small)
    edge = tuple(round(c * .5 + b * .5) for c, b in zip(rgb(accent(tint, "#6fb7ff")), (80, 160, 255)))
    d.ellipse((-130, 92, 370, 592), fill=edge)
    small = small.filter(ImageFilter.GaussianBlur(7))
    ImageDraw.Draw(small).ellipse((-128, 97, 368, 593), fill=tuple(round(c * .35) for c in rgb(tint)))
    im = fill(small.filter(ImageFilter.GaussianBlur(1.6)), w, h)
    r, d = random.Random(seed), ImageDraw.Draw(im)
    for _ in range(170):
        x, y, size = r.uniform(0, w), r.uniform(0, h * .62), r.choice((.6, .6, .9, 1.5)) * max(1, h / 620)
        shade = r.randint(90, 230)
        d.ellipse((x - size, y - size, x + size, y + size), fill=(shade, shade, min(255, shade + 20)))
    return im


def plain(w, h, art, tint, seed):
    top, bottom = (Image.new("RGB", (1, 1), tuple(round(c * k) for c in rgb(tint))) for k in (1.05, .5))
    im = Image.new("RGB", (1, 2)); im.paste(top, (0, 0)); im.paste(bottom, (0, 1))
    return im.resize((w, h), Image.BICUBIC)


def make(kind, w, h, art, tint, seed):
    w, h = round(w * ROOM), round(h * ROOM)
    try:
        im = {"cover": cover, "space": space, "aurora": aurora, "orbit": orbit, "plain": plain}[kind](w, h, art, tint, seed)
    except Exception:  # no cover or no photos yet
        im = plain(w, h, art, tint, seed)
    grain = Image.effect_noise((w, h), 26).convert("RGB")  # hides the steps in smooth colours
    return Image.blend(im, grain, .035)
