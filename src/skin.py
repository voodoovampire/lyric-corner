"""The window's own buttons and bars, drawn on top of the moving background."""
import tkinter as tk
import tkinter.font as tkfont

from PIL import Image, ImageDraw, ImageTk


def rounded(w, h, radius, fill):
    """A smooth rounded box as an RGBA picture."""
    im = Image.new("L", (w * 3, h * 3), 0)
    ImageDraw.Draw(im).rounded_rectangle((0, 0, w * 3 - 1, h * 3 - 1), radius * 3, fill=fill[3])
    box = Image.new("RGBA", (w, h), fill[:3] + (0,))
    box.putalpha(im.resize((w, h), Image.LANCZOS))
    return box


def glow(size, colour, strength):
    """A round light that fades to nothing at its edge."""
    fade = Image.radial_gradient("L").point(lambda v: round(strength * max(0, 1 - v / 181) ** 1.6) if v < 181 else 0)
    im = Image.new("RGBA", (size, size), tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5)) + (0,))
    im.putalpha(fade.resize((size, size), Image.BICUBIC))
    return im


class Chip:
    """Behaves like a button: chip["text"] = ..., pack() shows it, pack_forget() hides it."""

    def __init__(self, strip, command=None, text="", image=None, tip="", side="right", box=True):
        self.strip, self.command, self.tip, self.side, self.box = strip, command, tip, side, box
        self.values = {"text": text, "image": image, "state": "normal"}
        self.shown, self.area = True, None
        strip.chips.append(self)

    def __getitem__(self, name):
        return self.values[name]

    def __setitem__(self, name, value):
        if self.values.get(name) != value:
            self.values[name] = value
            self.strip.redraw()

    def pack(self, **_):
        self.shown = True
        self.strip.redraw()

    def pack_forget(self):
        self.shown = False
        self.strip.redraw()

    def winfo_rootx(self):
        return self.strip.winfo_rootx() + round((self.area or (0,))[0])

    def winfo_rooty(self):
        return self.strip.winfo_rooty()

    def winfo_height(self):
        return self.strip.winfo_height()


class Strip(tk.Canvas):
    def __init__(self, card, height, draw):
        super().__init__(card.root, bg=card.tint, highlightthickness=0, height=height)
        self.card, self.k, self.draw = card, card.k, draw
        self.chips, self.hover, self.pressed, self.waiting, self.boxes = [], None, None, False, {}
        self.bind("<Configure>", lambda e: self.redraw())
        self.bind("<Motion>", self.motion)
        self.bind("<Leave>", lambda e: self.point_at(None))
        self.bind("<Button-1>", self.press)
        self.bind("<B1-Motion>", self.pull)
        self.bind("<ButtonRelease-1>", self.release)

    def redraw(self):
        if not self.waiting:
            self.waiting = True
            self.after_idle(self.paint)

    def paint(self):
        self.waiting = False
        self.delete("ui")
        for chip in self.chips:
            chip.area = None
        self.draw(self)

    def font(self, size, bold=False):
        return ("Segoe UI", -round(size * self.k)) + (("bold",) if bold else ())

    def measure(self, text, size, bold=False):
        return tkfont.Font(root=self.card.root, font=self.font(size, bold)).measure(text)

    def cut(self, text, size, width, bold=False):
        """Shorten with … to fit."""
        if self.measure(text, size, bold) <= width:
            return text
        while text and self.measure(text + "…", size, bold) > width:
            text = text[:-1]
        return text.rstrip() + "…" if text else ""

    def words(self, x, y, text, size, colour="white", bold=False, anchor="w"):
        return self.create_text(x, y, text=text, fill=colour, font=self.font(size, bold), anchor=anchor, tags="ui")

    def width_of(self, chip, pad=11):
        if chip["image"]:
            return round(chip["image"].width() + 2 * pad * self.k * .75)
        return round(self.measure(chip["text"], 12) + 2 * pad * self.k)

    def put(self, chip, x, y, high, light=26):
        """Draw a chip with its left edge at x, centred on y."""
        wide, high = self.width_of(chip), round(high * self.k)
        chip.area = (x, y - high / 2, x + wide, y + high / 2)
        if chip.box or chip is self.hover:
            key = (wide, high, (light if chip.box else 0) + (38 if chip is self.hover else 0))
            if key not in self.boxes:
                if len(self.boxes) > 80:
                    self.boxes.clear()
                self.boxes[key] = ImageTk.PhotoImage(rounded(wide, high, round(high * .36), (255, 255, 255, key[2])))
            self.create_image(x, y, image=self.boxes[key], anchor="w", tags="ui")
        if chip["image"]:
            self.create_image(x + wide / 2, y, image=chip["image"], tags="ui")
        else:
            self.words(x + wide / 2, y, chip["text"], 12, "#f2f2f2", anchor="center")
        return wide

    # mouse
    def hit(self, e):
        return next((c for c in self.chips if c.area and c.area[0] <= e.x < c.area[2] and c.area[1] <= e.y < c.area[3]), None)

    def corner(self, e):
        edge = 18 * self.k
        return self is self.card.foot and e.x > self.winfo_width() - edge and e.y > self.winfo_height() - edge

    def point_at(self, chip):
        if chip is not self.hover:
            self.hover = chip
            self.card.tip(chip.tip if chip else "")
            self.redraw()

    def motion(self, e):
        chip = self.hit(e)
        self.point_at(chip)
        self["cursor"] = "hand2" if chip else "bottom_right_corner" if self.corner(e) else ""

    def press(self, e):
        self.pressed = self.hit(e)
        self.sizing = self.corner(e)
        self.card.grab(e)

    def pull(self, e):
        if not self.pressed:
            (self.card.resize if self.sizing else self.card.move)(e)

    def release(self, e):
        chip, self.pressed = self.pressed, None
        if chip and chip is self.hit(e) and chip["state"] == "normal" and chip.command:
            chip.command()
