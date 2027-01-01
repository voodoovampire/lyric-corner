"""Frames around the whole window. Each one is drawn at double size and scaled down, so the lines stay smooth."""
from math import cos, pi, sin

from PIL import Image, ImageDraw, ImageFilter

# name: (title, how wide the rim is, in points)
KINDS = {
    "none": ("No frame", 0), "satellite": ("Satellite", 0), "map": ("Map sheet", 15), "neon": ("Neon", 13),
    "film": ("Film strip", 22), "deco": ("Gold deco", 17), "kolam": ("Kolam", 20), "garden": ("Garden", 18),
    "comic": ("Comic", 14), "pixel": ("Pixel", 16), "tv": ("Retro TV", 20), "print": ("Photo print", 15),
}
MATCH = {  # which frame suits which style, for "Match the song"
    "Pop": "print", "K-Pop": "neon", "Hip-Hop": "film", "R&B": "neon", "Soul": "tv", "Electronic": "pixel", "Rock": "comic",
    "Jazz": "deco", "Classical": "deco", "Ambient": "satellite", "Latin": "garden", "Reggae": "print", "Country": "garden",
    "Indian": "kolam", "Folk & Acoustic": "garden", "Afro": "kolam", "Caribbean": "garden", "Instrumental": "satellite",
    "Anime": "comic", "Punk": "comic", "Metal": "film", "Blues": "tv", "Funk & Disco": "neon", "Love": "garden",
    "Party": "neon", "Chill": "satellite", "Mood": "film", "Sleep": "satellite", "Focus": "none", "Workout": "comic",
    "Cooking & Dining": "deco", "Nature & Noise": "garden", "Travel": "map", "Gaming": "pixel", "Rainy Day": "film",
}


def rgb(colour):
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))


def mix(a, b, k):
    return tuple(round(x + (y - x) * k) for x, y in zip(a, b))


def around(w, h, inset, step):
    """Evenly spaced points on a rectangle: (x, y, angle of the side, number)."""
    a, b = w - 2 * inset, h - 2 * inset
    nx, ny = max(2, round(a / step)), max(2, round(b / step))
    pts = [(inset + a * i / nx, inset, 0) for i in range(nx)] + [(w - inset, inset + b * i / ny, pi / 2) for i in range(ny)]
    pts += [(w - inset - a * i / nx, h - inset, pi) for i in range(nx)] + [(inset, h - inset - b * i / ny, -pi / 2) for i in range(ny)]
    return [(x, y, t, n) for n, (x, y, t) in enumerate(pts)]


def band(d, w, h, r, fill):
    for box in ((0, 0, w, r), (0, h - r, w, h), (0, 0, r, h), (w - r, 0, w, h)):
        d.rectangle(box, fill=fill)


def outline(d, w, h, inset, colour, width, radius=0):
    d.rounded_rectangle((inset, inset, w - inset - 1, h - inset - 1), radius, outline=colour, width=max(1, round(width)))


def map_(im, d, w, h, r, u, ink, glow):
    """The black and white scale that runs round the edge of a printed map."""
    paper, dark = (240, 234, 216, 255), (38, 36, 34, 255)
    band(d, w, h, r, paper)
    a, b = r * .34, r * .74
    for lo, hi, side in ((0, w, "x"), (0, h, "y")):
        n = max(4, round((hi - 2 * a) / (46 * u)))
        for i in range(n):
            p, q = a + (hi - 2 * a) * i / n, a + (hi - 2 * a) * (i + 1) / n
            for near, far in ((a, b), ((h if side == "x" else w) - b, (h if side == "x" else w) - a)):
                box = (p, near, q, far) if side == "x" else (near, p, far, q)
                d.rectangle(box, fill=dark if i % 2 else paper, outline=dark, width=max(1, round(u)))
    outline(d, w, h, r - u, dark, 1.4 * u)


def neon(im, d, w, h, r, u, ink, glow):
    light = Image.new("RGBA", im.size, (0, 0, 0, 0))
    l = ImageDraw.Draw(light)
    outline(l, w, h, r * .55, ink + (255,), 5 * u, 16 * u)
    im.alpha_composite(light.filter(ImageFilter.GaussianBlur(5 * u)))
    im.alpha_composite(light.filter(ImageFilter.GaussianBlur(2 * u)))
    outline(d, w, h, r * .6, mix(ink, (255, 255, 255), .75) + (255,), 1.8 * u, 15 * u)
    gap, long = r * .6, 54 * u  # a second colour crosses two corners
    for x, y, a, b in ((gap, gap, 1, 1), (w - gap, h - gap, -1, -1)):
        line = [(x + a * long * 1.5, y + b * 5 * u), (x + a * 16 * u, y + b * 5 * u), (x + a * 5 * u, y + b * 16 * u), (x + a * 5 * u, y + b * long)]
        extra = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(extra).line(line, fill=glow + (255,), width=round(3 * u), joint="curve")
        im.alpha_composite(extra.filter(ImageFilter.GaussianBlur(3 * u)))
        d.line(line, fill=mix(glow, (255, 255, 255), .6) + (255,), width=round(1.6 * u), joint="curve")


def film(im, d, w, h, r, u, ink, glow):
    black, hole = (14, 13, 12, 255), (232, 226, 214, 235)
    d.rectangle((0, 0, w, r), fill=black); d.rectangle((0, h - r, w, h), fill=black)
    n = round(w / (25 * u))
    for i in range(n):
        x = w * (i + .5) / n
        for y in (r * .5, h - r * .5):
            d.rounded_rectangle((x - 6.5 * u, y - 5 * u, x + 6.5 * u, y + 5 * u), 2.4 * u, fill=hole)
    for x in (0, w - 5 * u):
        d.rectangle((x, 0, x + 5 * u, h), fill=black)


def deco(im, d, w, h, r, u, ink, glow):
    gold, pale = (214, 172, 92, 255), (246, 220, 160, 255)
    band(d, w, h, r * .84, (24, 20, 18, 238))
    outline(d, w, h, r * .2, gold, 1.6 * u); outline(d, w, h, r * .84, pale, 1.3 * u)
    for x, y, t, n in around(w, h, r * .52, 30 * u):
        s = 3 * u
        d.polygon([(x, y - s), (x + s, y), (x, y + s), (x - s, y)], fill=gold)
    for x, y, a, b in ((0, 0, 1, 1), (w, 0, -1, 1), (0, h, 1, -1), (w, h, -1, -1)):  # fans in the corners
        e, size = r * .84, r * 1.0
        box = [x + a * e - size, y + b * e - size, x + a * e + size, y + b * e + size]
        start = {(1, 1): 0, (-1, 1): 90, (-1, -1): 180, (1, -1): 270}[(a, b)]
        d.pieslice(box, start, start + 90, fill=(24, 20, 18, 238), outline=gold, width=round(1.4 * u))
        for i in range(1, 5):
            t = (start + 18 * i) * pi / 180
            d.line((x + a * e, y + b * e, x + a * e + cos(t) * size, y + b * e + sin(t) * size), fill=gold, width=round(u))


def kolam(im, d, w, h, r, u, ink, glow):
    """Dots with one line looping around them, as drawn on doorsteps in South India."""
    white = (250, 246, 238, 255)
    band(d, w, h, r, (110, 44, 32, 235))
    c, size = r * .5, r * .27
    a, b = w - 2 * c, h - 2 * c
    for length, place in ((a, lambda p, o: (c + p, c + o)), (a, lambda p, o: (c + p, h - c + o)),
                          (b, lambda p, o: (c + o, c + p)), (b, lambda p, o: (w - c + o, c + p))):
        n = max(2, 2 * round(length / (30 * u) / 2))
        for phase in (0, pi):
            d.line([place(length * i / (n * 12), sin(pi * i / 12 + phase) * size) for i in range(n * 12 + 1)],
                   fill=white, width=round(1.7 * u), joint="curve")
        for i in range(n):
            x, y = place(length * (i + .5) / n, 0)
            d.ellipse((x - 1.9 * u, y - 1.9 * u, x + 1.9 * u, y + 1.9 * u), fill=(255, 190, 92, 255))
    for x in (c, w - c):
        for y in (c, h - c):
            d.ellipse((x - r * .42, y - r * .42, x + r * .42, y + r * .42), fill=(110, 44, 32, 255))
            for i in range(8):
                t = i * pi / 4
                px, py, q = x + cos(t) * r * .25, y + sin(t) * r * .25, r * .13
                d.ellipse((px - q, py - q, px + q, py + q), outline=white, width=round(1.4 * u))
            d.ellipse((x - 2.4 * u, y - 2.4 * u, x + 2.4 * u, y + 2.4 * u), fill=(255, 190, 92, 255))


def garden(im, d, w, h, r, u, ink, glow):
    stem, leaves = (74, 124, 78, 255), ((104, 164, 96, 255), (142, 190, 110, 255))
    a = r * .5
    line = [(x + (sin(n * .9) * 3 * u if t in (pi / 2, -pi / 2) else 0), y + (sin(n * .9) * 3 * u if t in (0, pi) else 0))
            for x, y, t, n in around(w, h, a, 7 * u)]
    d.line(line + line[:1], fill=stem, width=round(2 * u), joint="curve")
    for x, y, t, n in around(w, h, a, 15 * u):
        side = 1 if n % 2 else -1
        turn = t + side * .9
        tip = (x + cos(turn) * 11 * u, y + sin(turn) * 11 * u)
        mid = (x + cos(turn) * 5.5 * u, y + sin(turn) * 5.5 * u)
        off = (-sin(turn) * 3.1 * u, cos(turn) * 3.1 * u)
        d.polygon([(x, y), (mid[0] + off[0], mid[1] + off[1]), tip, (mid[0] - off[0], mid[1] - off[1])], fill=leaves[n % 2])
    petals = (mix(ink, (255, 255, 255), .25) + (255,), (255, 236, 214, 255))
    spots = [(x, y, 4.6) for x, y, t, n in around(w, h, a, 15 * u) if n % 7 == 3]
    spots += [(x, y, 7) for x in (a * 1.25, w - a * 1.25) for y in (a * 1.25, h - a * 1.25)]
    for n, (x, y, size) in enumerate(spots):
        for i in range(5):
            t, q = i * 2 * pi / 5 - pi / 2, size * .58 * u
            px, py = x + cos(t) * size * .72 * u, y + sin(t) * size * .72 * u
            d.ellipse((px - q, py - q, px + q, py + q), fill=petals[n % 2])
        q = size * .34 * u
        d.ellipse((x - q, y - q, x + q, y + q), fill=(250, 196, 72, 255))


def comic(im, d, w, h, r, u, ink, glow):
    """A hand-inked panel: the sides are not quite straight."""
    black = (16, 16, 18, 255)
    band(d, w, h, r, (250, 248, 240, 255))
    for x, y, a, b in ((0, 0, 1, 1), (w, h, -1, -1)):  # printed dots fading from two corners
        for i in range(34):
            for j in range(34):
                px, py = x + a * (i + .5 * (j % 2)) * 6 * u, y + b * j * 6 * u
                q = 2.7 * u * (1 - (i + j) / 46)
                if q > .4 * u and (abs(px - x) < r or abs(py - y) < r):
                    d.ellipse((px - q, py - q, px + q, py + q), fill=ink + (255,))
    k = r * .2
    corners = [(r - k, r - k * .2), (w - r + k * .4, r - k), (w - r + k, h - r + k * .2), (r - k * .3, h - r + k)]
    inner = [(r, r), (w - r, r), (w - r, h - r), (r, h - r)]
    for i in range(4):  # from the uneven ink line to the picture
        d.polygon([corners[i], corners[(i + 1) % 4], inner[(i + 1) % 4], inner[i]], fill=black)
    d.line(corners + corners[:2], fill=black, width=round(4.2 * u), joint="curve")
    d.rectangle((0, 0, w - 1, h - 1), outline=black, width=round(1.5 * u))


def pixel(im, d, w, h, r, u, ink, glow):
    s = r / 4
    dark, mid, light = mix(ink, (10, 10, 24), .72) + (255,), ink + (255,), mix(ink, (255, 255, 255), .6) + (255,)
    for i, colour in enumerate((dark, mid, light, dark)):
        gap = (3 - i) * s  # stepped corners
        a, b = i * s, (i + 1) * s
        for box in ((gap + s, a, w - gap - s, b), (gap + s, h - b, w - gap - s, h - a), (a, gap + s, b, h - gap - s), (w - b, gap + s, w - a, h - gap - s)):
            d.rectangle(box, fill=colour)
    for x in (r * .5, w - r * .5):
        for y in (r * .5, h - r * .5):
            d.rectangle((x - s, y - s, x + s, y + s), fill=glow + (255,))
    for x, y, t, n in around(w, h, 1.5 * s, 12 * s):
        d.rectangle((x - s / 2, y - s / 2, x + s / 2, y + s / 2), fill=light)


def tv(im, d, w, h, r, u, ink, glow):
    """A wooden television with a rounded screen."""
    wood = Image.new("RGBA", im.size, (92, 56, 34, 255))
    g = ImageDraw.Draw(wood)
    for i in range(int(h / (3 * u)) + 1):
        y, tone = i * 3 * u, 8 * sin(i * 1.7) + 6 * sin(i * .53)
        g.line([(w * n / 24, y + 2.4 * u * sin(n * .7 + i * .05)) for n in range(25)], fill=(round(84 + tone), round(50 + tone * .7), round(29 + tone * .5), 255), width=round(1.6 * u))
    hole = Image.new("L", im.size, 255)
    ImageDraw.Draw(hole).rounded_rectangle((r, r, w - r, h - r), 20 * u, fill=0)
    im.paste(wood, (0, 0), hole)
    outline(d, w, h, r - 3 * u, (26, 20, 18, 255), 5 * u, 22 * u)
    outline(d, w, h, r - 3.6 * u, (214, 190, 150, 255), 1.3 * u, 23 * u)
    outline(d, w, h, 1.5 * u, (136, 90, 58, 255), 2 * u, 10 * u)


def print_(im, d, w, h, r, u, ink, glow):
    band(d, w, h, r, (246, 243, 236, 255))
    outline(d, w, h, r - 1.2 * u, (205, 200, 188, 255), 1.4 * u)
    for x, y, a in ((0, 0, 1), (w, 0, -1)):  # tape over the top corners
        size = r * 2.0
        d.polygon([(x + a * size, y), (x + a * (size + r * .9), y), (x, y + size + r * .9), (x, y + size)], fill=mix(ink, (255, 250, 235), .45) + (205,))


DRAW = {"map": map_, "neon": neon, "film": film, "deco": deco, "kolam": kolam, "garden": garden, "comic": comic,
        "pixel": pixel, "tv": tv, "print": print_}


def make(kind, w, h, k, ink, second):
    """The frame as an RGBA picture of the whole window, or None."""
    if kind not in DRAW:
        return None
    im = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
    u = 2 * k
    DRAW[kind](im, ImageDraw.Draw(im), w * 2, h * 2, KINDS[kind][1] * u, u, rgb(ink), rgb(second))
    return im.resize((w, h), Image.LANCZOS)
