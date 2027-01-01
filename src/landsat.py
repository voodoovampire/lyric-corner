"""Letters from NASA's "Your Name in Landsat", downloaded once and kept on this computer."""
import io, threading, unicodedata, urllib.request
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

from PIL import Image

from places import PLACES
import romanize

BASE = "https://science.nasa.gov/specials/your-name-in-landsat/images/"
FOLDER = Path.home() / ".lyric-corner-landsat"
COUNTS = {c: sum(t[0] == c for t in PLACES) for c in "abcdefghijklmnopqrstuvwxyz0123456789"}
CROP = (.13, .87)               # trim sky and ground so the letter shape is larger
ASPECT = 282 / (676 * (CROP[1] - CROP[0]))


def download(report):
    """Fetch missing photos in the background; report(done, total) as they arrive."""
    FOLDER.mkdir(exist_ok=True)
    missing = [n for c, k in COUNTS.items() for n in (f"{c}_{i}.jpg" for i in range(k)) if not (FOLDER / n).exists()]
    lock, done = threading.Lock(), [0]

    def one(name):
        try:
            req = urllib.request.Request(BASE + name, headers={"User-Agent": "Mozilla/5.0 LyricCorner/2.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = r.read()
            Image.open(io.BytesIO(data)).verify()
            temp = FOLDER / (name + ".part")
            temp.write_bytes(data)
            temp.replace(FOLDER / name)
        except Exception:
            pass  # tried again next time the app opens
        with lock:
            done[0] += 1
            report(done[0], len(missing))

    with ThreadPoolExecutor(6) as pool:
        list(pool.map(one, missing))


@lru_cache(maxsize=100)
def photo(name):
    im = Image.open(FOLDER / name).convert("RGB")
    return im.crop((0, round(im.height * CROP[0]), im.width, round(im.height * CROP[1])))


def pick(char, turn):
    """A photo for this letter, a different one each `turn`. None if not downloaded."""
    have = [n for n in (f"{char}_{i}.jpg" for i in range(COUNTS.get(char, 0))) if (FOLDER / n).exists()]
    return have[turn % len(have)] if have else None


def spell(line):
    """Words as a-z/0-9, other languages by sound. None if that is not possible (yet)."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", romanize.latin(line)) if not unicodedata.combining(c)).lower()
    letters = [c for c in plain if c.isalpha()]
    if not letters or sum(c.isascii() for c in letters) < .7 * len(letters):
        return None
    return [w for w in ("".join(c for c in word if c.isascii() and c.isalnum()) for word in plain.split()) if w]


def arrange(words, width, height, biggest):
    """Largest tile size at which the words fit, wrapped. Returns (tile_w, tile_h, [(char, x, y)])."""
    for h in range(int(min(height, biggest)), 9, -2):
        w = max(4, round(h * ASPECT))
        gap, space, rows, x = max(2, w // 14), round(w * .55), [[]], 0
        fits = True
        for word in words:
            size = len(word) * (w + gap) - gap
            if size > width:
                fits = False
                break
            if rows[-1] and x + space + size > width:
                rows.append([]); x = 0
            if rows[-1]:
                x += space
            for c in word:
                rows[-1].append((c, x)); x += w + gap
            x -= gap
        line = h + max(6, h // 12)
        if fits and len(rows) * line - (line - h) <= height:
            top = (height - (len(rows) * line - (line - h))) / 2
            return w, h, [(c, round(cx + (width - row[-1][1] - w) / 2), round(top + r * line))
                          for r, row in enumerate(rows) for c, cx in row]
    return None
