"""Draws one lyric line as a picture to share."""
import os, re, sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import landsat

SIZES = {"Story": (1080, 1920), "Wallpaper": (1920, 1080)}


def folder():
    """The real Pictures folder, which OneDrive may have moved."""
    base = Path.home() / "Pictures"
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
                base = Path(os.path.expandvars(winreg.QueryValueEx(k, "My Pictures")[0]))
        except OSError:
            pass
    base = base / "Lyric Corner"
    base.mkdir(parents=True, exist_ok=True)
    return base


def font(text, size, bold=True):
    """A Windows font that has this script's letters."""
    def has(a, b):
        return any(a <= ord(c) <= b for c in text)
    if has(0x0900, 0x0DFF):
        names = ["NirmalaB.ttf", "Nirmala.ttc", "Nirmala.ttf"]
    elif has(0xAC00, 0xD7AF):
        names = ["malgunbd.ttf"]
    elif has(0x3040, 0x30FF):
        names = ["YuGothB.ttc", "msgothic.ttc"]
    elif has(0x4E00, 0x9FFF):
        names = ["msyhbd.ttc", "msyh.ttc"]
    else:
        names = ["segoeuib.ttf" if bold else "segoeui.ttf"]
    for name in names + ["DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"]:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


def wrap(d, text, f, width):
    lines = [""]
    for word in text.split():
        trial = (lines[-1] + " " + word).strip()
        if lines[-1] and d.textlength(trial, f) > width:
            lines.append(word)
        else:
            lines[-1] = trial
    return lines


def block(d, text, size, width, max_lines, bold=True):
    """Largest font, up to `size`, that fits the width in `max_lines` lines."""
    while True:
        f = font(text, size, bold)
        lines = wrap(d, text, f, width)
        if size <= 18 or len(lines) <= max_lines and all(d.textlength(x, f) <= width for x in lines):
            return f, lines, round(size * 1.3)
        size -= 2


def draw(shape, line, title, artist, tint, turn, use_landsat=True):
    w, h = SIZES[shape]
    pad = 70
    im = Image.new("RGB", (w, h), tint)
    d = ImageDraw.Draw(im)
    inner = w - 2 * pad

    def centred(text_block, y, fill="white"):
        f, lines, step = text_block
        for x in lines:
            d.text((w / 2, y), x, font=f, fill=fill, anchor="ma")
            y += step
        return y

    song = block(d, title, 46, inner, 1)
    who = block(d, artist, 34, inner, 1, False)
    bottom = h - pad - (110 if shape == "Story" else 30)
    centred(who, bottom - 46, "#d6d6d6")
    centred(song, bottom - 112)
    words = landsat.spell(line) if use_landsat else None
    space = bottom - 150 - pad
    plan = words and landsat.arrange(words, inner, space - 190, 676)
    if plan:
        caption = block(d, line, 50, inner, 2)
        tw, th, spots = plan
        ys = [y for _, _, y in spots]
        tall = max(ys) + th - min(ys)
        top = pad + (space - tall - 40 - len(caption[1]) * caption[2]) / 2
        seen = {}
        for char, x, y in spots:
            seen[char] = seen.get(char, turn) + 1
            name = landsat.pick(char, seen[char])
            at = (pad + x, round(top + y - min(ys)))
            if name:
                im.paste(landsat.photo(name).resize((tw, th), Image.LANCZOS), at)
            else:
                d.text((at[0] + tw / 2, at[1] + th / 2), char.upper(), font=font("A", max(12, tw)), fill="white", anchor="mm")
        centred(caption, top + tall + 40)
        d.text((w / 2, h - 44), "Landsat photos: NASA / USGS", font=font("A", 22, False), fill="#c0c0c0", anchor="mm")
    else:
        text = block(d, line, 120, inner, 6)
        centred(text, pad + (space - len(text[1]) * text[2]) / 2)
    return im


def save(shape, line, title, *rest):
    clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", f"{title} - {line}")[:80].strip(" .") or "lyrics"
    path = folder() / f"{clean} ({shape.lower()}).png"
    draw(shape, line, title, *rest).save(path)
    return path
