"""Lyric Corner for Windows: one-line pop-up lyrics, spelled in Landsat photos, for the Spotify desktop app."""
import asyncio, ctypes, io, json, os, queue, re, sys, threading, time, webbrowser
import tkinter as tk
import tkinter.font as tkfont
import urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from difflib import SequenceMatcher
from math import cos, pi, sin
from pathlib import Path

from PIL import Image, ImageDraw, ImageTk

import frames
import genre
import landsat
import motion
import picture
import places
import romanize
import scenery
import skin
import timing
import wording
import spotify_account as account

POLL = 0.5
LEAD = 0.08  # start moving just before the sound, so a word lands on it
SETTINGS = Path.home() / ".lyric-corner.json"
LYRICS = Path.home() / ".lyric-corner-lyrics.json"  # every song found is kept here for offline use
DEFAULT_TINT = "#26302a"


# ---------- Windows media controls ----------
class Media(threading.Thread):
    """Posts ("state", dict or None) and ("art", key, bytes) to `out`."""

    def __init__(self, out):
        super().__init__(daemon=True)
        self.out, self.commands, self.art_key, self.art_tries = out, queue.Queue(), None, 0

    def run(self):
        try:
            asyncio.run(self.loop())
        except Exception as e:  # e.g. a missing Windows package: show it on the card
            self.out.put(("fatal", f"Can't read Windows media: {e}"))

    async def loop(self):
        from winrt.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionManager as Manager)
        manager = await Manager.request_async()
        while True:
            try:
                session = next((s for s in manager.get_sessions()
                                if "spotify" in s.source_app_user_model_id.lower()), None)
                while not self.commands.empty():
                    name, value = self.commands.get()
                    if session:
                        await self.send(session, name, value)
                self.out.put(("state", await self.read(session) if session else None))
            except Exception:  # the session can vanish while Spotify closes or changes song
                pass
            for _ in range(10):
                await asyncio.sleep(POLL / 10)
                if not self.commands.empty():
                    break

    @staticmethod
    async def send(session, name, value):
        if name == "toggle":
            await session.try_toggle_play_pause_async()
        elif name == "next":
            await session.try_skip_next_async()
        elif name == "prev":
            await session.try_skip_previous_async()
        elif name == "seek":
            await session.try_change_playback_position_async(int(value * 10_000_000))

    async def read(self, session):
        info = await session.try_get_media_properties_async()
        line = session.get_timeline_properties()
        playing = int(session.get_playback_info().playback_status) == 4  # 4 = Playing
        pos = line.position.total_seconds()
        if playing:
            age = (datetime.now(timezone.utc) - line.last_updated_time).total_seconds()
            if 0 < age < 3600:
                pos += age
        key = (info.title, info.artist)
        if key != self.art_key:
            self.art_key, self.art_tries = key, 4
        if self.art_tries and info.thumbnail:
            self.art_tries -= 1  # Windows can briefly keep the previous cover
            try:
                self.out.put(("art", key, await self.cover(info.thumbnail)))
            except Exception:
                pass
        return dict(title=info.title, artist=info.artist, album=info.album_title, playing=playing,
                    pos=pos, at=time.monotonic(),
                    duration=(line.end_time - line.start_time).total_seconds())

    @staticmethod
    async def cover(ref):
        from winrt.windows.storage.streams import Buffer, InputStreamOptions
        stream = await ref.open_read_async()
        buf = Buffer(stream.size)
        await stream.read_async(buf, buf.capacity, InputStreamOptions.READ_AHEAD)
        return bytes(buf)


# ---------- Lyrics (LRCLIB) ----------
def fetch(path, **params):
    req = urllib.request.Request(
        "https://lrclib.net/api" + path + "?" + urllib.parse.urlencode(params),
        headers={"User-Agent": "LyricCorner/1.0 (personal desktop widget)"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def clean(title):
    t = re.sub(r"\s*[(\[](?:with|feat\.?|ft\.?)\s[^)\]]*[)\]]", "", title, flags=re.I)
    t = re.sub(r"\s+-\s+.*(remaster|version|edit|mix|live|mono|stereo).*$", "", t, flags=re.I)
    return t.strip() or title


def parse_lrc(text):
    lines = []
    for row in text.splitlines():
        stamps = re.findall(r"\[(\d+):(\d{1,2}(?:[.:]\d+)?)\]", row)
        words = re.sub(r"\[\d+:\d{1,2}(?:[.:]\d+)?\]", "", row).strip()
        lines += [(int(m) * 60 + float(s.replace(":", ".")), words or "♪") for m, s in stamps]
    return sorted(lines, key=lambda x: x[0])


def find_lyrics(title, artist, duration):
    """Returns (kind, original lines, clean lines); a line is (seconds or None, words, word starts or None)."""
    rows = fetch("/search", track_name=clean(title), artist_name=artist) or []
    first = re.split(r",|;| & ", artist)[0].strip()
    if not rows and first != artist:
        rows = fetch("/search", track_name=clean(title), artist_name=first) or []
    gap = lambda r: abs((r.get("duration") or 0) - duration) if duration > 0 else 0

    def timed(rows):
        found = []
        for r in sorted((r for r in rows if gap(r) <= 5 and r.get("syncedLyrics")), key=gap):
            lines = parse_lrc(r["syncedLyrics"])
            if not lines:
                continue
            timed_file = r.get("lyricsfile") or ""
            found.append((timing.attach(lines, timed_file), " ".join(w for _, w in lines)))
            # some entries have the original words only in the untimed text: put those on the timed lines
            plain = [w.strip() for w in (r.get("plainLyrics") or "").splitlines() if w.strip()]
            if len(plain) == sum(w != "♪" for _, w in lines) and wording.explicit(" ".join(plain)):
                words = iter(plain)
                merged = [(t, w if w == "♪" else next(words)) for t, w in lines]
                found.append((timing.attach(merged, timed_file), " ".join(w for _, w in merged)))
        return found

    def same_song(r):
        plain = lambda t: clean(re.sub(r"\s*[(\[-]?\s*\b(explicit|clean|dirty|uncensored)\b.*$", "", t, flags=re.I)).lower().strip()
        return plain(r.get("trackName") or "") == clean(title).lower() and first.lower() in (r.get("artistName") or "").lower()
    found = timed(rows)
    if found and not any(wording.explicit(t) and not wording.hidden(t) for _, t in found):
        # only clean wording so far: the original is often filed as "Title (Explicit)"
        try:
            found += timed(r for r in fetch("/search", q=f"{clean(title)} {first} explicit") or [] if same_song(r))
        except Exception:
            pass
    if found:
        best = found[0][1].lower().split()
        # other versions of the same words, not a translation or another song
        same = [f for f in found if SequenceMatcher(None, best, f[1].lower().split(), False).ratio() > .6]
        original = max(same, key=lambda f: wording.explicit(f[1]) - wording.hidden(f[1]))
        mild = min(same, key=lambda f: wording.explicit(f[1]))
        return "synced", original[0], [(t, wording.soften(w), s) for t, w, s in mild[0]]
    rows = sorted((r for r in rows if gap(r) <= 5), key=gap)
    for r in rows:
        if r.get("instrumental"):
            return "instrumental", [], []
        if r.get("plainLyrics"):
            lines = [(None, w, None) for w in r["plainLyrics"].splitlines()]
            return "plain", lines, [(None, wording.soften(w), None) for _, w, _ in lines]
    return "none", [], []


library_lock = threading.Lock()


def read_library():
    try:
        return json.loads(LYRICS.read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def get_lyrics(title, artist, duration):
    """Saved copy first, then the internet. Misses are not saved, so they are tried again next time."""
    name = f"{title} | {artist} | {round(duration)}"
    with library_lock:
        hit = read_library().get(name)
    unpack = lambda lines: [tuple(x) for x in lines]
    if hit and hit.get("v") == 4:
        return hit["kind"], unpack(hit["lines"]), unpack(hit["clean"])
    try:
        kind, lines, mild = find_lyrics(title, artist, duration)
    except Exception:
        if not hit:
            raise
        kind = "none"
    if kind == "none":
        if hit:  # saved by an older version of this app, with one wording only
            lines = [(x[0], x[1], None) for x in hit["lines"]]
            return hit["kind"], lines, [(t, wording.soften(w), None) for t, w, _ in lines]
        return "none", [], []
    with library_lock:
        library = read_library()
        library[name] = {"v": 4, "kind": kind, "lines": lines, "clean": mild}
        temp = LYRICS.with_suffix(".tmp")
        try:
            temp.write_text(json.dumps(library, ensure_ascii=False), "utf-8")
            temp.replace(LYRICS)
        except OSError:
            pass
    return kind, lines, mild


# ---------- Card ----------
def monitor_of(root):
    """(x, y, w, h) of the screen the window is on."""
    try:
        from ctypes import wintypes as wt

        class Info(ctypes.Structure):
            _fields_ = [("size", wt.DWORD), ("screen", wt.RECT), ("work", wt.RECT), ("flags", wt.DWORD)]
        user = ctypes.WinDLL("user32")
        user.MonitorFromPoint.argtypes, user.MonitorFromPoint.restype = [wt.POINT, wt.DWORD], wt.HMONITOR
        user.GetMonitorInfoW.argtypes = [wt.HMONITOR, ctypes.POINTER(Info)]
        info = Info(size=ctypes.sizeof(Info))
        middle = wt.POINT(root.winfo_rootx() + root.winfo_width() // 2, root.winfo_rooty() + root.winfo_height() // 2)
        if user.GetMonitorInfoW(user.MonitorFromPoint(middle, 2), ctypes.byref(info)):
            a = info.screen
            return a.left, a.top, a.right - a.left, a.bottom - a.top
    except (AttributeError, OSError):
        pass
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


VIEWS = {"landsat": "Landsat", "line": "One line", "list": "All lines"}


def icon(name, size):
    """Player symbols drawn here, so they look the same whatever fonts the computer has."""
    im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
    d, c = ImageDraw.Draw(im), "#ffffff"
    if name == "play":
        d.polygon([(40, 20), (140, 80), (40, 140)], fill=c)
    elif name == "pause":
        d.rectangle((34, 22, 66, 138), fill=c); d.rectangle((94, 22, 126, 138), fill=c)
    elif name == "next":
        d.polygon([(26, 26), (112, 80), (26, 134)], fill=c); d.rectangle((114, 26, 132, 134), fill=c)
    elif name == "prev":
        d.polygon([(134, 26), (48, 80), (134, 134)], fill=c); d.rectangle((28, 26, 46, 134), fill=c)
    elif name == "minimize":
        d.rectangle((20, 74, 140, 88), fill=c)
    elif name == "close":
        d.line((36, 36, 124, 124), fill=c, width=13); d.line((124, 36, 36, 124), fill=c, width=13)
    elif name == "full":
        for x, y, a, b in ((24, 24, 1, 1), (136, 24, -1, 1), (24, 136, 1, -1), (136, 136, -1, -1)):
            d.line((x + a * 36, y, x, y, x, y + b * 36), fill=c, width=13, joint="curve")
    elif name == "shrink":
        for x, y, a, b in ((62, 62, -1, -1), (98, 62, 1, -1), (62, 98, -1, 1), (98, 98, 1, 1)):
            d.line((x + a * 36, y, x, y, x, y + b * 36), fill=c, width=13, joint="curve")
    elif name == "camera":
        d.rounded_rectangle((12, 42, 148, 134), 18, outline=c, width=12); d.ellipse((54, 62, 106, 114), outline=c, width=12)
        d.rectangle((56, 26, 104, 44), fill=c)
    elif name == "account":
        d.ellipse((52, 18, 108, 74), outline=c, width=12); d.arc((22, 88, 138, 214), 180, 360, fill=c, width=12)
    elif name == "look":  # sliders
        for y, x in ((40, 104), (80, 52), (120, 92)):
            d.line((18, y, 142, y), fill=c, width=10); d.ellipse((x - 17, y - 17, x + 17, y + 17), fill=c)
    elif name == "save":
        d.ellipse((14, 14, 146, 146), outline=c, width=11); d.line((80, 48, 80, 112), fill=c, width=11); d.line((48, 80, 112, 80), fill=c, width=11)
    elif name == "eye":
        d.arc((8, 34, 152, 178), 205, 335, fill=c, width=11); d.arc((8, -18, 152, 126), 25, 155, fill=c, width=11)
        d.ellipse((58, 58, 102, 102), fill=c)
    elif name == "eye closed":
        d.arc((8, -46, 152, 98), 25, 155, fill=c, width=11)
        for a, b, e, f in ((80, 94, 80, 122), (46, 86, 34, 110), (114, 86, 126, 110)):
            d.line((a, b, e, f), fill=c, width=11)
    return ImageTk.PhotoImage(im.resize((size, size), Image.LANCZOS))


def blend(a, b, k):
    pa, pb = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    return "#" + "".join(f"{round(x + (y - x) * k):02x}" for x, y in zip(pa, pb))


def tint_from(data):
    raw = Image.open(io.BytesIO(data)).convert("RGB").resize((16, 16)).tobytes()
    px = [raw[i:i + 3] for i in range(0, len(raw), 3)]
    ws = [max(p) - min(p) + 4 for p in px]  # favour vivid pixels
    avg = [sum(p[i] * w for p, w in zip(px, ws)) / sum(ws) for i in range(3)]
    k = 82 / max(*avg, 1)  # fixed darkness keeps white text readable
    return "#" + "".join(f"{min(255, round(v * k)):02x}" for v in avg)


class Card:
    def __init__(self, root, media, events):
        self.root, self.media, self.events = root, media, events
        self.state = self.key = None
        self.kind, self.lines, self.items = "none", [], []
        self.now, self.scroll, self.target, self.hold = -1, 0.0, 0.0, 0.0
        self.tint, self.message, self.note_until = DEFAULT_TINT, "Play something on Spotify", 0
        self.parts, self.dots, self.tiles, self.times, self.masks = [], None, {}, [], {}
        self.pause, self.clock, self.clock_hold, self.drawn = None, (0.0, 0.0, False), 0, False
        try:
            self.saved = json.loads(SETTINGS.read_text("utf-8"))
        except (OSError, ValueError):
            self.saved = {}

        self.k = k = root.winfo_fpixels("1i") / 96  # display scaling
        root.title("Lyric Corner")
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.configure(bg="black")
        w, h = self.saved.get("size2", [round(880 * k), round(500 * k)])
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        x, y = self.saved.get("pos2", [sw - w - round(24 * k), sh - h - round(64 * k)])
        if w > sw * .95 and h > sh * .9:  # an older version could save the full-screen size as the widget's
            w, h = round(880 * k), round(500 * k)
            x, y = sw - w - round(24 * k), sh - h - round(64 * k)
        w, h = min(w, sw), min(h, sh)
        root.geometry(f"{w}x{h}+{x}+{y}")
        self.view = self.saved.get("view", "landsat")

        px = lambda n: -round(n * k)  # negative Tk font size = pixels
        self.font = ("Segoe UI", px(19), "bold")
        sizes = {"play": 24, "pause": 24, "next": 18, "prev": 18, "eye": 20, "eye closed": 20, "save": 20, "look": 20}
        self.icons = {n: icon(n, round(sizes.get(n, 15) * k)) for n in (
            "play", "pause", "next", "prev", "minimize", "close", "full", "shrink", "camera", "account", "look", "save", "eye", "eye closed")}
        # background
        self.art = self.scene_image = self.scene_want = self.accent = self.thumb = None
        self.drift, self.awake, self.moved_at, self.mouse, self.readout = (0, 0), True, time.monotonic() + 4, None, ""
        self.rim, self.rim_want, self.rim_pictures, self.drawn_rim = 0, None, {}, 0
        self.over, self.over_at, self.tip_text, self.checked_at = None, 0, "", 0
        self.found_style, self.fx, self.style = None, [], motion.STYLES[motion.DEFAULT]
        self.playing, self.icon_hold, self.minimized, self.full, self.place_item = False, 0, False, False, None
        self.drag, self.hover, self.seek_drawn, self.shape_for, self.shape = None, False, None, None, []

        # top: where the letters were photographed, and the buttons (most important first)
        self.head = skin.Strip(self, round(42 * k), self.draw_head); self.head.pack(fill="x")
        chip = lambda *a, **o: skin.Chip(self.head, *a, **o)
        chip(self.close, image=self.icons["close"], tip="Close", box=False)
        self.minimize_button = chip(self.minimize, image=self.icons["minimize"], tip="Minimize", box=False)
        self.full_button = chip(self.full_screen, image=self.icons["full"], tip="Full screen", box=False)
        self.look_button = chip(self.look_menu, image=self.icons["look"], tip="Frame, background and ambient mode", box=False)
        self.view_button = chip(self.next_view, text=VIEWS[self.view], tip="Change how lyrics are shown")
        self.style_button = chip(self.style_menu, text="Style", tip="Change the animation style")
        self.eye_button = chip(self.toggle_eye, box=False,
                               image=self.icons["eye" if self.saved.get("eye_open", True) else "eye closed"])
        self.picture_button = chip(self.picture_menu, image=self.icons["camera"], tip="Save this line as a picture", box=False)
        self.connect_button = chip(self.connect, image=self.icons["account"], text="Connect Spotify", tip="Connect Spotify", box=False)

        # bottom: cover, names and player buttons
        self.foot = skin.Strip(self, round(66 * k), self.draw_foot); self.foot.pack(side="bottom", fill="x")
        chip = lambda *a, **o: skin.Chip(self.foot, *a, **o)
        self.title, self.artist = chip(side="label"), chip(side="label")
        chip(lambda: self.send("prev"), image=self.icons["prev"], tip="Previous", side="middle", box=False)
        self.play_button = chip(self.toggle, image=self.icons["play"], tip="Play or pause", side="middle")
        chip(lambda: self.send("next"), image=self.icons["next"], tip="Next", side="middle", box=False)
        chip(lambda: self.nudge(-.1), text="Lyrics later", tip="Words come too early? Show them later")
        chip(lambda: self.nudge(.1), text="Lyrics sooner", tip="Words come too late? Show them sooner")
        self.save_button = chip(self.save_song, image=self.icons["save"], tip="Save to Liked Songs", box=False)
        self.save_button.shown = False

        # the song as a row of bars: tall where words are sung, low in the pauses
        self.seekbar = tk.Canvas(root, bg=self.tint, highlightthickness=0, height=round(34 * k), cursor="hand2")
        self.seekbar.pack(side="bottom", fill="x")
        self.seekbar.bind("<Button-1>", self.drag_to)
        self.seekbar.bind("<B1-Motion>", self.drag_to)
        self.seekbar.bind("<ButtonRelease-1>", self.drop_at)
        self.seekbar.bind("<Enter>", lambda e: setattr(self, "hover", True))
        self.seekbar.bind("<Leave>", lambda e: setattr(self, "hover", False))

        self.canvas = tk.Canvas(root, bg=self.tint, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        on_letter = lambda: self.canvas.find_withtag("current&&photo") or self.canvas.find_withtag("current&&line")
        self.canvas.bind("<Double-Button-1>", lambda e: None if on_letter() else self.full_screen())
        self.canvas.bind("<Button-1>", lambda e: (self.full and self.root.focus_force(), self.grab(None if on_letter() else e)))
        self.canvas.bind("<B1-Motion>", lambda e: self.start and self.move(e))
        self.canvas.bind("<Configure>", lambda e: (self.layout(), self.paint_scene(), self.paint_frame()))
        self.canvas.bind("<MouseWheel>", self.wheel)
        root.bind("<Escape>", lambda e: self.full and self.full_screen())
        root.bind("<Map>", self.restored)
        root.protocol("WM_DELETE_WINDOW", self.close)
        try:
            root.iconbitmap(str(Path(__file__).with_name("icon.ico")))  # shown in the taskbar when minimized
        except tk.TclError:
            pass
        root.attributes("-alpha", self.saved.get("alpha", 1.0))
        root.after(150, self.round_corners)
        self.choose_style(draw=False)
        self.work(romanize.load, "languages")
        if account.load():
            self.work(account.status, "account")
        self.tick()

    def button(self, parent, text, cmd, px, **extra):
        return tk.Button(parent, text=text, command=cmd, bg="black", fg="#d8d8d8", activebackground="#333",
                         activeforeground="white", bd=0, relief="flat", highlightthickness=0, cursor="hand2",
                         font=("Segoe UI Symbol", -round(px * self.k)), **extra)

    # window
    def round_corners(self):
        """Windows 11 rounds the window and gives it a shadow; older versions ignore this."""
        try:
            from ctypes import wintypes as wt
            user, dwm = ctypes.WinDLL("user32"), ctypes.WinDLL("dwmapi")
            user.GetParent.argtypes, user.GetParent.restype = [wt.HWND], wt.HWND
            dwm.DwmSetWindowAttribute.argtypes = [wt.HWND, wt.DWORD, ctypes.c_void_p, wt.DWORD]
            handle = user.GetParent(self.root.winfo_id()) or self.root.winfo_id()
            for what, value in ((33, 1 if self.full else 2), (34, -2)):  # corner shape; no coloured border
                number = ctypes.c_int(value)
                dwm.DwmSetWindowAttribute(handle, what, ctypes.byref(number), 4)
        except (AttributeError, OSError):
            pass

    def grab(self, e):
        self.start = e and (e.x_root, e.y_root, self.root.winfo_x(), self.root.winfo_y(),
                      self.root.winfo_width(), self.root.winfo_height())

    def move(self, e):
        if self.full:
            return
        x, y, wx, wy, *_ = self.start
        self.root.geometry(f"+{wx + e.x_root - x}+{wy + e.y_root - y}")

    def resize(self, e):
        if self.full:
            return
        x, y, _, _, w, h = self.start
        self.root.geometry(f"{max(round(460 * self.k), w + e.x_root - x)}x{max(round(280 * self.k), h + e.y_root - y)}")

    def save(self):
        try:
            SETTINGS.write_text(json.dumps(self.saved), "utf-8")
        except OSError:
            pass

    def minimize(self):
        """Windows can only minimize a window that has a normal frame, so lend it one until it is back."""
        if self.full:  # first back to the widget; a second click minimizes it
            return self.full_screen()
        self.place = self.root.geometry()
        self.minimized = True
        self.root.overrideredirect(False)
        self.root.update_idletasks()
        self.root.iconify()

    def restored(self, e):
        if e.widget is self.root and self.minimized and self.root.state() == "normal":
            self.minimized = False
            self.root.overrideredirect(True)
            self.root.geometry(self.place)
            self.root.attributes("-topmost", True)
            self.root.after(50, self.root.lift)
            self.root.after(150, self.round_corners)

    def full_screen(self):
        if not self.full:
            self.place = self.root.geometry()
            x, y, w, h = monitor_of(self.root)
            if self.root.winfo_width() > w * .95 and self.root.winfo_height() > h * .9:
                wide, high = round(880 * self.k), round(500 * self.k)  # already that large: go back to the usual size
                self.place = f"{wide}x{high}+{x + w - wide - round(24 * self.k)}+{y + h - high - round(64 * self.k)}"
            self.root.geometry(f"{w}x{h}+{x}+{y}")
            self.root.focus_force()  # so that Esc reaches this window
        else:
            self.root.geometry(self.place)
        self.full = not self.full
        self.full_button["image"] = self.icons["shrink" if self.full else "full"]
        self.full_button.tip = self.minimize_button.tip = "Back to the widget"
        if not self.full:
            self.full_button.tip, self.minimize_button.tip = "Full screen", "Minimize"
        self.round_corners()
        if self.full:
            self.root.after(300, self.full_hint)

    # ---------- the look of the window ----------
    def frame_kind(self):
        kind = self.saved.get("frame", "satellite")
        kind = {True: "satellite", False: "none"}.get(kind, kind)  # from an older version
        if kind == "match":
            name = next((n for n, st in motion.STYLES.items() if st is self.style), None)
            kind = frames.MATCH.get(name, "satellite")
        return kind if kind in frames.KINDS else "satellite"

    def paint_frame(self):
        """Ask for the frame again when its design, size or colour has changed."""
        kind, w, h = self.frame_kind(), self.root.winfo_width(), self.root.winfo_height()
        ink, second = self.accent or "#9fd3ff", self.style.colours[-1]
        want = (kind, w, h, ink, second)
        if want == self.rim_want or w < 50:
            return
        self.rim_want = want
        rim = round(frames.KINDS[kind][1] * self.k)
        if rim != self.rim:
            self.rim, self.rim_pictures = rim, {}
            self.head["height"], self.foot["height"] = round(42 * self.k) + rim, round(66 * self.k) + rim
            self.head.redraw(); self.foot.redraw()

        def job():
            time.sleep(.1)
            return want, frames.make(kind, w, h, self.k, ink, second) if want == self.rim_want else None
        self.work(job, "frame")

    def show_frame(self, image):
        """Cut the frame into the parts that each surface needs; the middle stays free and fast."""
        self.rim_pictures = {}
        if image:
            side = min(image.width // 2, round(self.rim * 2.4))
            for c in self.surfaces():
                x, y, w, h = c.winfo_x(), c.winfo_y(), c.winfo_width(), c.winfo_height()
                whole = c in (self.head, self.foot)
                boxes = [(0, w)] if whole else [(0, side), (w - side, w)]
                self.rim_pictures[c] = [(a, ImageTk.PhotoImage(image.crop((x + a, y, x + b, y + h)))) for a, b in boxes]
        for c in self.surfaces():
            self.hang_scene(c)
        self.layout()

    def surfaces(self):
        return self.head, self.canvas, self.seekbar, self.foot

    def paint_scene(self):
        """Ask for a new background when the song, the size or the choice has changed."""
        w, h = self.root.winfo_width(), self.root.winfo_height()
        kind = self.saved.get("scene", "cover")
        want = (kind, w, h, self.tint, hash(self.art), self.key if kind != "plain" else None)
        if want == self.scene_want or w < 50:
            return
        self.scene_want = want
        art, tint, seed = self.art, self.tint, self.song()

        def job():
            time.sleep(.12)  # the window may still be changing size
            if want == self.scene_want:
                return want, scenery.make(kind, w, h, art, tint, seed)
            return want, None
        self.work(job, "scene")

    def show_scene(self, image):
        self.scene_image = ImageTk.PhotoImage(image)
        for c in self.surfaces():
            self.hang_scene(c)

    def hang_scene(self, c):
        c.delete("scene")
        if self.scene_image:
            x, y = self.drift
            c.create_image(-x - c.winfo_x(), -y - c.winfo_y(), image=self.scene_image, anchor="nw", tags="scene")
            c.tag_lower("scene")
        c.delete("rim")
        for x, part in self.rim_pictures.get(c, ()):
            c.create_image(x, 0, image=part, anchor="nw", tags="rim")
            c.tag_lower("rim")
        c.tag_lower("scene")
        if c is self.canvas and self.rim_pictures and self.fx and c.type(self.fx[-1][0]):
            c.tag_raise("rim", self.fx[-1][0])  # the moving shapes stay inside the frame

    def drift_scene(self, t):
        """Slide the background along a slow loop."""
        if not self.scene_image:
            return
        room_x = max(0, self.scene_image.width() - self.root.winfo_width())
        room_y = max(0, self.scene_image.height() - self.root.winfo_height())
        at = round(room_x * (.5 + .5 * sin(t / 19))), round(room_y * (.5 + .5 * cos(t / 27)))
        if at != self.drift:
            self.drift = at
            for c in self.surfaces():
                c.coords("scene", -at[0] - c.winfo_x(), -at[1] - c.winfo_y())

    def wipe(self):
        """Empty the stage, keeping the background."""
        self.canvas.delete("all")
        self.hang_scene(self.canvas)

    def draw_frame(self):
        """Corner marks and a small scale, as in a satellite's camera."""
        if self.frame_kind() != "satellite":
            return
        c, k = self.canvas, self.k
        w, h, m, n = c.winfo_width(), c.winfo_height(), 12 * k, 20 * k
        look = dict(fill=blend(self.tint, self.accent or "#ffffff", .7), width=max(1, round(1.6 * k)), tags="frame")
        for x, y, a, b in ((m, m, 1, 1), (w - m, m, -1, 1), (m, h - m, 1, -1), (w - m, h - m, -1, -1)):
            c.create_line(x + a * n, y, x, y, x, y + b * n, **look)
        for i in range(-6, 7):
            size = (9 if i % 3 == 0 else 5) * k
            c.create_line(m, h / 2 + i * 9 * k, m + size, h / 2 + i * 9 * k, **look)
            c.create_line(w - m, h / 2 + i * 9 * k, w - m - size, h / 2 + i * 9 * k, **look)

    def tip(self, text):
        self.tip_text = text
        self.head.redraw()

    def draw_head(self, strip):
        rim, k = self.rim, self.k
        w, y = strip.winfo_width(), (strip.winfo_height() + rim) / 2
        x = w - 8 * k - rim
        if self.awake:
            for chip in strip.chips:
                wide = strip.width_of(chip)
                if chip.shown and x - wide > 70 * k + rim:
                    x -= wide
                    strip.put(chip, x, y, 27)
                    x -= (7 if chip.box else 1) * k
        room = x - 32 * k - rim
        strip.create_oval(rim + 14 * k, y - 4 * k, rim + 22 * k, y + 4 * k, outline="", tags="ui",
                          fill=(self.accent or "#ffffff") if self.playing else "#9a9a9a")
        text = self.tip_text
        if not text and self.over and self.kind == "synced" and self.view == "landsat":
            name, lat, lon = places.PLACES[self.over]
            text = f"{abs(lat):05.2f}°{'N' if lat >= 0 else 'S'} {abs(lon):06.2f}°{'E' if lon >= 0 else 'W'}   {name}"
        strip.words(rim + 30 * k, y, strip.cut(text or "Lyric Corner", 12, room), 12, "#e6e6e6")

    def draw_foot(self, strip):
        k, rim = self.k, self.rim
        w, h = strip.winfo_width(), strip.winfo_height() - rim
        y, left = h / 2 - 3 * k, 14 * k + rim
        if self.thumb:
            strip.create_image(left, y, image=self.thumb, anchor="w", tags="ui")
            left += self.thumb.width() + 11 * k
        middle = [c for c in strip.chips if c.side == "middle"]
        total = sum(strip.width_of(c) for c in middle) + 10 * k * (len(middle) - 1)
        x = (w - total) / 2
        room = (x if self.awake else w * .9) - left - 12 * k
        strip.words(left, y - 10 * k, strip.cut(self.title["text"], 16, room, True), 16, bold=True)
        strip.words(left, y + 12 * k, strip.cut(self.artist["text"], 12, room), 12, "#dcdcdc")
        if not self.awake:
            return
        for chip in middle:
            x += strip.put(chip, x, y, 44 if chip.box else 34, 44) + 10 * k
        right = w - 16 * k - rim
        for chip in strip.chips:
            wide = strip.width_of(chip)
            if chip.side == "right" and chip.shown and right - wide > x + 4 * k:
                right -= wide
                strip.put(chip, right, y, 27)
                right -= 7 * k
        m, h = 6 * k, h + rim  # where to pull to resize
        if rim:
            return
        strip.create_line(w - m - 9 * k, h - m, w - m, h - m, w - m, h - m - 9 * k, fill="#ffffff", width=max(1, round(1.6 * k)), tags="ui")

    def look_menu(self):
        look = dict(tearoff=0, bg="#222", fg="white", activebackground="#444", activeforeground="white",
                    font=("Segoe UI", -round(14 * self.k)))
        menu = tk.Menu(self.root, **look)

        def choose(name, value):
            self.saved[name] = value
            self.save()
            if name == "alpha":
                self.root.attributes("-alpha", value)
            self.moved_at = time.monotonic()
            self.paint_scene()
            self.paint_frame()
            self.layout()
        mark = lambda on: "●  " if on else "○  "
        for name, title in scenery.KINDS.items():
            menu.add_command(label=mark(self.saved.get("scene", "cover") == name) + title, command=lambda n=name: choose("scene", n))
        menu.add_separator()
        on = self.saved.get("ambient", True)
        menu.add_command(label=mark(on) + "Ambient mode: hide the buttons", command=lambda: choose("ambient", not on))
        edge, now = tk.Menu(menu, **look), self.saved.get("frame", "satellite")
        edge.add_command(label=mark(now == "match") + "Match the song", command=lambda: choose("frame", "match"))
        edge.add_separator()
        for name, (title, _) in frames.KINDS.items():
            edge.add_command(label=mark(now != "match" and self.frame_kind() == name) + title, command=lambda n=name: choose("frame", n))
        menu.add_cascade(label="Frame", menu=edge)
        glass = tk.Menu(menu, **look)
        for title, value in (("Solid", 1.0), ("Light glass", .88), ("Glass", .74), ("Ghost", .55)):
            glass.add_command(label=mark(self.saved.get("alpha", 1.0) == value) + title, command=lambda v=value: choose("alpha", v))
        menu.add_cascade(label="See-through", menu=glass)
        b = self.look_button
        menu.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())

    def watch_mouse(self, t):
        """Ambient mode: buttons leave when the mouse has been still or away for a few seconds."""
        if t - self.checked_at < .15:
            return
        self.checked_at = t
        x, y = at = self.root.winfo_pointerxy()
        left, top = self.root.winfo_rootx(), self.root.winfo_rooty()
        inside = left <= x < left + self.root.winfo_width() and top <= y < top + self.root.winfo_height()
        if at != self.mouse:
            self.mouse = at
            if inside:
                self.moved_at = max(self.moved_at, t)
        awake = (not self.saved.get("ambient", True) or not self.playing or self.drag is not None or t - self.moved_at < 4)
        if awake != self.awake:
            self.awake = awake
            self.head.redraw(); self.foot.redraw()

    def full_hint(self):
        if self.full:
            item = self.canvas.create_text(self.canvas.winfo_width() / 2, 24 * self.k, fill="#e0e0e0",
                                           text="Double-click or press Esc to leave", font=("Segoe UI", -round(15 * self.k)))
            x0, y0, x1, y1 = self.canvas.bbox(item)
            back = self.canvas.create_rectangle(x0 - 12, y0 - 6, x1 + 12, y1 + 6, fill="black", outline="")
            self.canvas.tag_raise(item, back)
            self.root.after(2500, lambda: self.canvas.delete(item, back))

    # picture of the current line
    def picture_menu(self):
        if not self.key:
            return self.note("Play a song first")
        n = self.now
        while n > 0 and self.lines[n][1] == timing.REST:
            n -= 1
        line = self.lines[n][1] if self.kind == "synced" and n >= 0 else self.key[0]
        job = (line, *self.key, self.tint, self.now, self.view != "line")  # fixed now: the song keeps moving
        menu = tk.Menu(self.root, tearoff=0, bg="#222", fg="white", activebackground="#444",
                       activeforeground="white", font=("Segoe UI", -round(14 * self.k)))
        menu.add_command(label="Story (tall)", command=lambda: self.work(lambda: picture.save("Story", *job), "picture"))
        menu.add_command(label="Wallpaper (wide)", command=lambda: self.work(lambda: picture.save("Wallpaper", *job), "picture"))
        b = self.picture_button
        menu.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())

    # where a letter was photographed
    def show_place(self, name):
        c = self.canvas
        if name and self.place_item:
            place, lat, lon = places.PLACES[name]
            c.itemconfig(self.place_item, state="normal",
                         text=f"{name[0].upper()}: {place}  ({abs(lat):.2f}°{'N' if lat >= 0 else 'S'}, "
                              f"{abs(lon):.2f}°{'E' if lon >= 0 else 'W'})  ·  click for map")
        elif self.place_item:
            c.itemconfig(self.place_item, state="hidden")
        c.itemconfig("caption", state="hidden" if name else "normal")
        c["cursor"] = "hand2" if name else ""

    def close(self):
        if self.minimized or self.full:
            self.root.geometry(self.place)
            self.root.update_idletasks()
        self.saved["pos2"] = [self.root.winfo_x(), self.root.winfo_y()]
        self.saved["size2"] = [self.root.winfo_width(), self.root.winfo_height()]
        self.save()
        self.root.destroy()

    # background jobs: the result comes back to tick() as (event, value or Exception)
    def work(self, job, event):
        def run():
            try:
                self.events.put((event, job()))
            except Exception as e:
                self.events.put((event, e))
        threading.Thread(target=run, daemon=True).start()

    def note(self, text, seconds=2.5):
        self.artist["text"] = text
        self.note_until = time.monotonic() + seconds

    def toggle_eye(self):
        """Open: clean wording. Closed: the original wording."""
        is_open = self.saved["eye_open"] = not self.saved.get("eye_open", True)
        self.eye_button["image"] = self.icons["eye" if is_open else "eye closed"]
        self.save()
        if self.lines:
            self.lines = self.versions[1 if is_open else 0]
            self.plan()
            self.now, self.pause = self.scene()
            self.layout()
            text = " ".join(x[1] for x in self.lines)
            if not is_open and wording.hidden(text) and not wording.explicit(text):
                self.note("Only a clean version was found for this song", 4)

    def position(self):
        """Seconds into the song, or where the seek bar is being dragged to."""
        if self.drag is not None:
            return self.drag
        at, when, playing = self.clock
        return at + (time.monotonic() - when if playing else 0)

    # seek bar
    def length(self):
        return (self.state or {}).get("duration") or 0

    def seek_span(self):
        """Left and right end of the line, between the two times."""
        edge = round(46 * self.k) + self.rim
        return edge, max(edge + 1, self.seekbar.winfo_width() - edge)

    def drag_to(self, e):
        if self.length():
            left, right = self.seek_span()
            self.drag = min(max((e.x - left) / (right - left), 0), 1) * max(0, self.length() - 1)

    def drop_at(self, e):
        if self.drag is not None:
            self.jump(self.drag)

    def jump(self, seconds):
        """Move the song, and show it there at once instead of waiting for Spotify to report it."""
        t = time.monotonic()
        self.drag, self.hold = None, 0
        self.send("seek", seconds)
        self.clock, self.clock_hold = (seconds, t, self.playing), t + 1.2

    def song_shape(self, count):
        """Height of each bar, 0 to 1: how many letters are sung in that part of the song."""
        total = self.length()
        if not self.times or not total:
            return [.3] * count
        out, step = [], total / count
        for n in range(count):
            a, b, sung = n * step, (n + 1) * step, 0
            for (_, words, _), line in zip(self.lines, self.times):
                if not line.rest and line.end > a and line.start < b:
                    sung += timing.weight(words) * (min(b, line.end) - max(a, line.start)) / max(.1, line.end - line.start)
            out.append(sung / step)
        top = sorted(out)[int(len(out) * .92)] or 1
        return [.14 + .86 * min(1, v / top) for v in out]

    def draw_seekbar(self):
        c, k, total = self.seekbar, self.k, self.length()
        at = min(max(self.position(), 0), total)
        left, right = self.seek_span()
        count = max(20, int((right - left) / (7 * k)))
        shape_for = (id(self.times), count, total)
        if shape_for != self.shape_for:
            self.shape_for, self.shape = shape_for, self.song_shape(count)
        share = at / total if total else 0
        busy = self.hover or self.drag is not None
        look = (round(share * count * 4), int(at), int(total), right, busy, self.awake, self.accent, self.tint, id(self.shape))
        if look == self.seek_drawn:
            return
        self.seek_drawn = look
        c.delete("ui")
        middle, high = c.winfo_height() / 2, c.winfo_height() * (.78 if self.awake else .3)
        clock = lambda s: f"{int(s) // 60}:{int(s) % 60:02d}" if total else "-:--"
        font = ("Segoe UI", -round(12 * k))
        if self.awake:
            c.create_text(left - 10 * k, middle, text=clock(at), anchor="e", fill="#e6e6e6", font=font, tags="ui")
            c.create_text(right + 10 * k, middle, text=clock(total), anchor="w", fill="#e6e6e6", font=font, tags="ui")
        step, bright = (right - left) / count, self.accent or "#ffffff"
        still = blend(self.tint, "#ffffff", .3)
        for n, size in enumerate(self.shape):
            x, r = left + (n + .5) * step, max(1.5 * k, size * high / 2)
            done = min(1, max(0, share * count - n))
            c.create_line(x, middle - r, x, middle + r, fill=blend(still, bright, done), width=max(2, round(3.2 * k)),
                          capstyle="round", tags="ui")
        if busy and total:
            x, r = left + (right - left) * share, 7 * k
            c.create_polygon(x, middle - r, x + r, middle, x, middle + r, x - r, middle, fill="white", tags="ui")

    def set_clock(self, s, new_song):
        """Windows reports the position unevenly: glide over small errors, jump on a real seek."""
        t = time.monotonic()
        if new_song:
            self.drag = None
        if self.drag is not None:
            return
        if not s:
            self.clock = (self.position(), t, False)
        elif new_song or t > self.clock_hold:
            heard = s["pos"] + (t - s["at"] if s["playing"] else 0)
            mine = self.position()
            steady = not new_song and s["playing"] and self.clock[2] and abs(heard - mine) < .6
            self.clock = (mine + (heard - mine) * .15 if steady else heard, t, s["playing"])

    def plan(self):
        self.times = timing.plan(self.lines, (self.state or {}).get("duration")) if self.kind == "synced" else []

    def scene(self):
        if not self.times or not self.state:
            return -1, None
        return timing.scene(self.times, self.sung_at())

    def sung_at(self):
        return self.position() + self.offset + LEAD

    # animation style: the song's genre, or the person's choice for this song
    def song(self):
        return " | ".join(self.key or ())

    def choose_style(self, draw=True):
        mood = self.saved.get("mood")
        picked = mood or self.saved.get("styles", {}).get(self.song())
        name = picked or self.found_style or genre.from_words(" ".join(x[1] for x in self.lines)) or motion.DEFAULT
        self.style_button["text"] = name + ("" if picked or not self.key else " · auto")
        if self.style is not motion.STYLES[name]:
            self.style = motion.STYLES[name]
            self.paint_frame()
            if draw and self.popping():
                self.layout()

    def style_menu(self):
        def pick(name):
            """A genre is for this song, a mood for everything until it is changed."""
            styles = self.saved.setdefault("styles", {})
            self.saved["mood"] = name if name in motion.MOODS else None
            if self.saved["mood"]:
                pass
            elif name and self.key:
                styles[self.song()] = name
            else:
                styles.pop(self.song(), None)
            self.save()
            self.choose_style()
        look = dict(tearoff=0, bg="#222", fg="white", activebackground="#444", activeforeground="white",
                    font=("Segoe UI", -round(14 * self.k)))
        menu = tk.Menu(self.root, **look)
        menu.add_command(label="Auto (song's genre)", command=lambda: pick(None))
        for title, group in (("Genre, for this song", motion.GENRES), ("Mood, for every song", motion.MOODS)):
            part = tk.Menu(menu, **look)
            for name in sorted(group):
                part.add_command(label=name, command=lambda n=name: pick(n))
            menu.add_cascade(label=title, menu=part)
        b = self.style_button
        menu.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())

    def find_genre(self, key):
        """Apple's genre name for the song, remembered so that it is asked only once."""
        known = self.saved.get("genres", {}).get(" | ".join(key))
        return key, known or genre.lookup(clean(key[0]), re.split(r",|;| & ", key[1])[0].strip())

    def next_view(self):
        names = list(VIEWS)
        self.view = self.saved["view"] = names[(names.index(self.view) + 1) % len(names)]
        self.view_button["text"] = VIEWS[self.view]
        self.save()
        self.layout()

    def connect(self):
        if account.load():
            account.forget()
            self.account_changed(None)
            return self.note("Spotify disconnected")
        k, f = self.k, lambda n, *a: ("Segoe UI", -round(n * self.k), *a)
        win = tk.Toplevel(self.root, bg="#161616", padx=20 * k, pady=16 * k)
        win.title("Connect Spotify")
        win.attributes("-topmost", True)
        say = lambda text, **o: tk.Label(win, text=text, bg="#161616", fg="white", justify="left", anchor="w",
                                         wraplength=430 * k, font=f(14), **o).pack(fill="x", pady=(8 * k, 2 * k))

        def field(value=""):
            e = tk.Entry(win, font=f(14), bg="#000", fg="white", insertbackground="white", readonlybackground="#000", relief="flat")
            e.insert(0, value); e.pack(fill="x", ipady=6 * k)
            return e
        say("1. Log in to the Spotify developer dashboard and create an app. Tick Web API.")
        self.button(win, "Open dashboard", lambda: webbrowser.open(account.DASHBOARD), 14).pack(anchor="w")
        say("2. Add this as the app's Redirect URI, then save:")
        field(account.REDIRECT)["state"] = "readonly"
        say("3. Paste the app's Client ID (32 characters, not your username):")
        client = field(self.saved.get("client", ""))
        error = tk.Label(win, bg="#161616", fg="#ff9c8f", anchor="w", font=f(13)); error.pack(fill="x")

        def go():
            value = client.get().strip()
            if not re.fullmatch(r"[0-9a-fA-F]{32}", value):
                error["text"] = "That isn't a Client ID. It has 32 characters, 0-9 and a-f."
                return
            self.saved["client"] = value
            self.save()
            win.destroy()
            self.connect_button["text"] = self.connect_button.tip = "Waiting for login…"
            self.connect_button["state"] = "disabled"

            def job():
                account.login(value)
                return account.status()
            self.work(job, "account")
        self.button(win, "Log in with Spotify", go, 15).pack(anchor="e", pady=(8 * k, 0))

    def account_changed(self, result):
        self.connect_button["state"] = "normal"
        linked = bool(account.load())
        self.connect_button["text"] = self.connect_button.tip = {"premium": "Premium ✓", "free": "No Premium", "connected": "Spotify ✓"}.get(
            result if isinstance(result, str) else "", "Spotify ✓" if linked else "Connect Spotify")
        if linked:
            self.save_button.pack(side="right", padx=6 * self.k)
        else:
            self.save_button.pack_forget()
        if isinstance(result, Exception):
            self.note(f"Spotify: {result}", 6)

    def save_song(self):
        self.work(account.save_current, "saved")

    # playback
    def send(self, name, value=None):
        self.media.commands.put((name, value))

    def toggle(self):
        self.send("toggle")
        t = time.monotonic()
        self.clock, self.clock_hold = (self.position(), t, not self.playing), t + 1
        self.show_playing(not self.playing)
        self.icon_hold = time.monotonic() + 1.2  # do not flicker back while Spotify reacts

    def show_playing(self, playing):
        """Like Spotify: the button shows what a click will do."""
        if playing != self.playing:
            self.playing = playing
            self.play_button["image"] = self.icons["pause" if playing else "play"]
            self.head.redraw()

    @property
    def offset(self):
        return self.saved.get("offsets", {}).get(" | ".join(self.key or ()), 0)

    def nudge(self, by):
        if not self.key:
            return
        value = round(self.offset + by, 2)
        self.saved.setdefault("offsets", {})[" | ".join(self.key)] = value
        self.save()
        self.note(f"Lyrics {abs(value)} s {'earlier' if value > 0 else 'later'}" if value else "Lyrics in original time")

    def seek(self, i):
        t = self.lines[i][0]
        if t is None:
            return
        self.hold = 0
        self.jump(max(0, t - self.offset))

    def wheel(self, e):
        if not self.items:
            return
        self.target -= e.delta / 120 * 50 * self.k
        limit = self.canvas.bbox("line")
        if limit:
            self.target = min(max(self.target, 0), max(0, self.height - self.canvas.winfo_height() / 2))
        self.hold = time.monotonic() + 4

    # drawing
    def layout(self):
        c, w = self.canvas, self.canvas.winfo_width()
        for surface in self.surfaces():
            surface["bg"] = self.tint
        self.wipe()
        self.items, self.tops, self.scroll, self.height, self.parts = [], [], 0.0, 0, []
        self.fx = []
        self.dots = self.place_item = None
        if not self.lines:
            c.create_text(w / 2, c.winfo_height() / 2, text=self.message, fill="white", font=self.font,
                          width=w - 30 * self.k, justify="center")
            return
        if self.popping():
            return self.pop()
        y = c.winfo_height() * .36 if self.kind == "synced" else 16 * self.k
        first = y
        for i, (_, words) in ((i, (x[0], x[1])) for i, x in enumerate(self.lines)):
            item = c.create_text(14 * self.k, y, text=words or " ", anchor="nw", font=self.font, tags="line",
                                 width=w - 28 * self.k, fill=self.colour(i))
            c.tag_bind(item, "<Button-1>", lambda e, i=i: self.seek(i))
            self.items.append(item); self.tops.append(y - first)
            y = c.bbox(item)[3] + 9 * self.k
        self.height = y
        if self.kind == "synced":
            self.target = self.tops[self.now] if self.now >= 0 else 0
        self.glide(jump=True)

    def popping(self):
        return self.kind == "synced" and self.view != "list"

    def tile(self, name, w, h, light=1, quick=False):
        """A Landsat letter as a Tk image; less light fades it into the background."""
        light = round(light * 4) / 4
        key = (name, w, h, light)
        if key not in self.tiles:
            im = landsat.photo(name).resize((w, h), Image.BILINEAR if quick else Image.LANCZOS)
            im.putalpha(self.mask(w, h, round(255 * (1 - .72 * (1 - light)))))
            self.tiles[key] = ImageTk.PhotoImage(im)
        return self.tiles[key]

    def mask(self, w, h, strength):
        """Rounded corners, and how much of the background shows through."""
        key = (w, h, strength)
        if key not in self.masks:
            if len(self.masks) > 300:
                self.masks = {a: b for a, b in self.masks.items() if a[0] == "glow"}
            self.masks[key] = skin.rounded(w, h, max(1, round(min(w, h) * .1)), (0, 0, 0, strength)).getchannel("A")
        return self.masks[key]

    def pop(self):
        """Draw the current line: every letter waits, unlit, until it is sung."""
        c, k = self.canvas, self.k
        w, h = c.winfo_width(), c.winfo_height()
        self.wipe()
        self.draw_frame()
        self.parts, self.dots, self.place_item, c["cursor"] = [], None, None, ""
        if w < 50 or h < 50:
            return
        if self.pause:
            self.make_backdrop()
            return self.draw_pause(w, h)
        if sum(a * b * 4 for _, a, b, _ in self.tiles) > 150e6:  # safe here: nothing on screen uses them
            self.tiles.clear()
        intro = self.now < 0
        line = self.key[0] if intro else self.lines[self.now][1]
        self.move = self.style.moves[self.now % len(self.style.moves)]
        self.make_backdrop()
        begin = time.monotonic()

        def starts(words):
            if intro:  # the song title, not tied to the singing
                return [begin + .12 * n for n in range(len(words))]
            return self.times[self.now].spread(words)
        words = landsat.spell(line) if self.view == "landsat" else None
        sound = romanize.latin(line) if words else line
        other = any(ch.isalpha() and ord(ch) > 0x2ff for ch in line) and sound != line  # also show the original script
        pad, foot = max(30 * k, self.rim + 16 * k), max((84 if other else 50) * k, h * (.16 if other else .1))
        plan = words and landsat.arrange(words, int(w - 2 * pad), int(h - foot - pad), max(260 * k, h * .5))
        if not plan:
            size = min(max(round(64 * k), round(h * .11)), round(h * .2))
            self.words(timing.tokens(line), starts, h / 2, size, w - 2 * pad, h - 2 * pad, 6, self.move, None)
            return
        tw, th, spots = plan
        when = starts(words)
        # arrange() gives the letters in reading order, so walk the words alongside
        order = [(n, j, len(word)) for n, word in enumerate(words) for j in range(len(word))]
        turn = {}
        for (n, j, size), (char, x, y) in zip(order, spots):
            turn[char] = turn.get(char, self.now) + 1
            x, y = x + tw / 2 + pad, y + th / 2 + pad / 2
            until = when[n + 1] if n + 1 < len(when) else when[n] + .4
            at = when[n] + j * min(.06, max(0, until - when[n]) / size)
            name = landsat.pick(char, turn[char])
            if name:
                item = c.create_image(x, y, image=self.tile(name, tw, th, 0), tags="photo")
                place = name.split(".")[0]
                c.tag_bind(item, "<Enter>", lambda e, t=place: self.show_place(t))
                c.tag_bind(item, "<Leave>", lambda e: self.show_place(None))
                c.tag_bind(item, "<Button-1>", lambda e, t=place: webbrowser.open(places.map_url(t)))
                self.parts.append(dict(item=item, x=x, y=y, t=at, name=name, w=tw, h=th, move=self.move, n=len(self.parts), state=0))
            else:  # a photo that has not arrived yet
                size_ = max(8, min(round(tw * 1.1), th))
                item = c.create_text(x, y, text=char.upper(), fill=self.faint(), font=("Segoe UI", -size_, "bold"))
                self.parts.append(dict(item=item, x=x, y=y, t=at, name=None, size=size_, h=th, move=self.move, n=len(self.parts), state=0))
        size = round(max(24 * k, h * .042))  # the same words in plain text, so fast lines stay readable
        if other:
            c.itemconfig(self.fitted(line, h - foot * .28, round(size * .85), w - pad, "#dddddd"), tags="caption")
        y = h - foot * (.7 if other else .5)
        self.words(sound.split(), starts, y, size, w - pad, 9e9, 1, motion.still, "caption")
        self.place_item = self.fitted("-", y, round(17 * k), w - pad)
        c.itemconfig(self.place_item, state="hidden")

    def faint(self):
        return blend(self.tint, "#ffffff", .58)

    def words(self, words, starts, middle, size, width, height, most_rows, move, tag):
        """Text whose words light up one by one, wrapped and centred, as large as fits."""
        c = self.canvas
        while True:
            font = tkfont.Font(root=self.root, family="Segoe UI", size=-size, weight="bold")
            space, rows, x = font.measure(" "), [[]], 0
            for n, word in enumerate(words):
                # no space between the characters of one Japanese or Chinese word
                joined = n and re.match("[぀-ヿ一-鿿]", word) and re.match("[぀-ヿ一-鿿]", words[n - 1])
                wide, lead = font.measure(word), 0 if joined or not rows[-1] else space
                if rows[-1] and x + lead + wide > width:
                    rows.append([]); x = lead = 0
                rows[-1].append((n, x + lead, wide)); x += lead + wide
            step = font.metrics("linespace")
            widest = max((row[-1][1] + row[-1][2] for row in rows if row), default=0)
            if size <= 11 or len(rows) <= most_rows and len(rows) * step <= height and widest <= width:
                break
            size -= 1 if size < 30 else 3
        when = starts(words)
        for r, row in enumerate(rows):
            left = (c.winfo_width() - (row[-1][1] + row[-1][2] if row else 0)) / 2
            y = middle + (r - (len(rows) - 1) / 2) * step
            for n, x, wide in row:
                x = left + x + wide / 2
                item = c.create_text(x, y, text=words[n], fill=self.faint(), font=("Segoe UI", -size, "bold"), tags=tag or ())
                self.parts.append(dict(item=item, x=x, y=y, t=when[n], name=None, size=size, h=size, move=move, n=n, state=0))

    def make_backdrop(self):
        """Shapes behind the letters, in the style's colours mixed with the cover's."""
        c, st, self.fx = self.canvas, self.style, []
        for n in range(st.count):
            if st.shape in ("oval", "petal", "orbit"):
                item = c.create_oval(0, 0, 0, 0, outline="")
            elif st.shape == "glow":
                key = ("glow", n, c.winfo_height(), st.colours[n % len(st.colours)])
                if key not in self.masks:
                    size = round(c.winfo_height() * 2.6 * st.backdrop(n, 0)[2])
                    self.masks[key] = ImageTk.PhotoImage(skin.glow(max(8, size), key[3], 140))
                item = c.create_image(0, 0, image=self.masks[key])
            elif st.shape == "ring":
                item = c.create_oval(0, 0, 0, 0, width=max(2, round(3 * self.k)))
            elif st.shape in ("bar", "stripe", "square", "dash"):
                item = c.create_rectangle(0, 0, 0, 0, outline="")
            elif st.shape == "star":
                item = c.create_polygon(0, 0, 0, 0, 0, 0)
            elif st.shape in ("line", "curve", "rain", "bolt", "zig", "burst"):
                item = c.create_line(0, 0, 0, 0, width=max(1, round((4 if st.shape == "bolt" else 2) * self.k)), smooth=st.shape == "curve")
            else:
                item = c.create_text(0, 0, text=st.shape[n % len(st.shape)])
            self.fx.append([item, None])
        if self.rim_pictures and self.fx:
            c.tag_raise("rim", self.fx[-1][0])
        self.move_backdrop()

    def move_backdrop(self):
        c, st, t = self.canvas, self.style, self.position()  # song time, so it stops when the song does
        w, h = c.winfo_width(), c.winfo_height()
        for n, slot in enumerate(self.fx):
            item = slot[0]
            x, y, size, strong = st.backdrop(n, t)
            if st.shape == "orbit":
                angle, strong = strong, .6
                x, y, size = x + cos(angle) * size * h / w, y + sin(angle) * size, .013
            x, y, r = x * w, y * h, size * h
            if st.shape == "bar":
                c.coords(item, x - w / 60, h - r, x + w / 60, h)
            elif st.shape == "stripe":
                c.coords(item, 0, y - r / 2, w, y + r / 2)
            elif st.shape == "line":
                c.coords(item, 0, y, w, y)
            elif st.shape == "square":
                c.coords(item, x - r, y - r, x + r, y + r)
            elif st.shape == "dash":
                c.coords(item, x - r * 3, y - r / 3, x + r * 3, y + r / 3)
            elif st.shape == "rain":
                c.coords(item, x, y, x - r * .2, y + r)
            elif st.shape == "bolt":
                c.coords(item, *[v for i in range(9) for v in (x + (motion.noise(x + i) - .5) * h * .22, r * i / 8)])
            elif st.shape == "zig":
                pitch = h * .07
                shift = x / w * 2 * pitch - 2 * pitch
                c.coords(item, *[v for i in range(int(w / pitch) + 5) for v in (shift + i * pitch, y + (r if i % 2 else -r))])
            elif st.shape == "burst":
                angle = x / w * 2 * pi
                near = .62 + .25 * (y / h)
                c.coords(item, w / 2 + cos(angle) * w * .75, h / 2 + sin(angle) * h * .95,
                         w / 2 + cos(angle) * w * .75 * near, h / 2 + sin(angle) * h * .95 * near)
            elif st.shape == "curve":
                c.coords(item, *[v for i in range(11) for v in (i * w / 10, y + r * sin(t * .5 + i * .8 + n * .12))])
            elif st.shape == "star":
                q = r * .28
                c.coords(item, x, y - r, x + q, y - q, x + r, y, x + q, y + q, x, y + r, x - q, y + q, x - r, y, x - q, y - q)
            elif st.shape == "petal":
                wide = r * (.35 + .65 * abs(sin(t * 1.7 + n)))
                c.coords(item, x - wide, y - r, x + wide, y + r)
            elif st.shape in ("oval", "ring", "orbit"):
                c.coords(item, x - r, y - r, x + r, y + r)
            else:
                c.coords(item, x, y)
            if st.shape == "glow":
                continue
            level = round(min(max(strong, 0), 1) * 12) / 12
            if level != slot[1]:
                slot[1] = level
                colour = blend(self.tint, st.colours[n % len(st.colours)], level * .75)
                if st.shape == "ring":
                    c.itemconfig(item, outline=colour)
                elif st.shape[0] > "z":
                    c.itemconfig(item, fill=colour, font=("Segoe UI Symbol", -max(8, round(r))))
                else:
                    c.itemconfig(item, fill=colour)

    def draw_pause(self, w, h):
        """Three dots that fill up until the singing comes back."""
        c, k = self.canvas, self.k
        if not self.pause[1]:
            c.create_text(w / 2, h / 2, text=timing.REST, fill="white", font=("Segoe UI", -round(64 * k), "bold"))
            return
        big = max(15 * k, h * .035)
        self.dots = [(c.create_oval(0, 0, 1, 1, outline=""), w / 2 + d * big * 3.4, h / 2, big) for d in (-1, 0, 1)]

    def animate(self):
        c = self.canvas
        if self.fx:
            self.move_backdrop()
        if self.dots:
            begin, end = self.pause
            at = self.sung_at()
            full = (at - begin) / max(.1, end - begin) * 3
            for n, (item, x, y, big) in enumerate(self.dots):
                p = min(max(full - n, 0), 1)
                r = big * (.62 + .38 * p + .07 * sin(at * 2 * pi / 1.6 - n * .8))
                c.coords(item, x - r, y - r, x + r, y + r)
                c.itemconfig(item, fill=blend(self.tint, "#ffffff", .25 + .75 * p))
            return
        now = time.monotonic() if self.now < 0 else self.sung_at()
        beat = self.position()
        for part in self.parts:
            u = (now - part["t"]) / self.style.length
            state = 0 if u <= 0 else 2 if u >= 1 else 1
            idle = state == 2 and part["move"] is not motion.still and self.style.idle is not motion.calm
            if state == part["state"] and state != 1 and not idle:
                continue
            changed, part["state"] = state != part["state"], state
            item, high = part["item"], part["h"]
            right, down, wide, tall, light = part["move"](u, part["n"]) if state == 1 else (0, 0, 1, 1, state / 2)
            if idle:  # grows in gently, so that there is no jump after the move
                right, down = (v * min(1, (u - 1) * .8) for v in self.style.idle(beat, part["n"]))
            c.coords(item, part["x"] + right * high, part["y"] + down * high)
            if state == 2 and not changed:
                continue
            if state and changed and part["name"] and time.monotonic() - self.over_at > .9:
                self.over, self.over_at = part["name"].split(".")[0], time.monotonic()
                self.head.redraw()
            if part["name"]:
                if state == 1:  # a few fixed sizes, so that the images can be reused
                    wide, tall = round(wide * 14) / 14, round(tall * 14) / 14
                    if max(wide, tall) > 1:
                        c.tag_raise(item)
                size = max(1, round(part["w"] * wide)), max(1, round(high * tall))
                c.itemconfig(item, image=self.tile(part["name"], *size, light, state == 1 and size != (part["w"], high)))
            else:
                shade = min(light, u * 3) if state == 1 else light
                c.itemconfig(item, fill=blend(self.faint(), "#ffffff", shade),
                             font=("Segoe UI", -max(8, round(part["size"] * tall)), "bold"))

    def fitted(self, text, y, size, width, fill="white"):
        """One line of text, as large as `size` allows within the width."""
        c = self.canvas
        while True:
            item = c.create_text(c.winfo_width() / 2, y, text=text, fill=fill, font=("Segoe UI", -size, "bold"))
            x0, _, x1, _ = c.bbox(item)
            if x1 - x0 <= width or size <= 11:
                return item
            c.delete(item)
            size -= 1

    def colour(self, i):
        return "#ffffff" if i == self.now or self.kind == "plain" else blend(self.tint, "#ffffff", .48)

    def glide(self, jump=False):
        gap = self.target - self.scroll
        step = round(gap if jump or abs(gap) < 2 else gap * .25)
        if step:
            self.canvas.move("line", 0, -step)
            self.scroll += step

    def show(self, kind, lines, message="", mild=None):
        self.versions = (lines, mild if mild is not None else lines)
        lines = self.versions[1 if self.saved.get("eye_open", True) else 0]
        self.kind, self.lines, self.message, self.now, self.target = kind, lines, message, -1, 0
        self.pause = None
        self.plan()
        self.choose_style(draw=False)
        romanize.japanese = any("ぁ" <= c <= "ヿ" and c != "・" for x in lines for c in x[1])
        self.layout()

    # events
    def load(self, key, duration):
        for wait in (0, 4, 10, 20):
            time.sleep(wait)
            if key != self.key:
                return
            try:
                return self.events.put(("lyrics", key, *get_lyrics(*key, duration)))
            except Exception:
                self.events.put(("lyrics", key, "error", [], []))

    def on_state(self, s):
        self.state = s
        self.set_clock(s, bool(s) and (s["title"], s["artist"]) != self.key)
        if time.monotonic() > self.icon_hold:
            self.show_playing(bool(s and s["playing"]))
        key = (s["title"], s["artist"]) if s and s["title"] else None
        if key == self.key:
            return
        self.key, self.note_until, self.found_style, self.over = key, 0, None, None
        self.title["text"], self.artist["text"] = key or ("", "")
        if not key:
            self.show("none", [], "Play something on Spotify")
        elif not key[1] or key[0] == "Advertisement":
            self.show("none", [], "No lyrics for this")
        else:
            self.show("none", [], "Finding lyrics…")
            self.work(lambda: self.find_genre(key), "genre")
            threading.Thread(target=self.load, args=(key, s["duration"]), daemon=True).start()

    def tick(self):
        while not self.events.empty():
            what, *args = self.events.get()
            if what == "state":
                self.on_state(args[0])
            elif what == "fatal":
                self.show("none", [], args[0])
            elif what == "lyrics" and args[0] == self.key:
                _, kind, lines, mild = args
                self.show(kind, lines, {"none": "No lyrics found for this song", "instrumental": "Instrumental",
                                        "error": "Couldn't load lyrics. Retrying…"}.get(kind, ""), mild)
            elif what == "account":
                self.account_changed(args[0])
            elif what == "genre":
                if not isinstance(args[0], Exception) and args[0][0] == self.key and args[0][1]:
                    self.saved.setdefault("genres", {})[self.song()] = args[0][1]
                    self.save()
                    self.found_style = genre.match(args[0][1])
                    self.choose_style()
            elif what == "saved":
                self.note(f"Couldn't save: {args[0]}" if isinstance(args[0], Exception) else "Saved to Liked Songs")
            elif what == "languages":
                if isinstance(args[0], Exception):
                    self.note("Couldn't load Japanese and Chinese spelling", 5)
                elif self.popping():
                    self.pop()
            elif what == "picture":
                if isinstance(args[0], Exception):
                    self.note(f"Couldn't save the picture: {args[0]}", 5)
                else:
                    self.note(f"Saved in Pictures, Lyric Corner: {args[0].name}", 5)
                    if hasattr(os, "startfile"):
                        os.startfile(args[0])
            elif what == "photos":
                done, total = args
                self.note(f"Getting Landsat letters: {done} of {total}")
            elif what == "art" and args[0] == self.key:
                if args[1] == self.art:
                    continue
                try:
                    tint = tint_from(args[1])
                    im = Image.open(io.BytesIO(args[1])).convert("RGB").resize((round(44 * self.k),) * 2, Image.LANCZOS)
                except Exception:
                    continue
                self.art, self.tint = args[1], tint
                im.putalpha(skin.rounded(*im.size, round(im.width * .2), (0, 0, 0, 255)).getchannel("A"))
                self.thumb = ImageTk.PhotoImage(im)
                self.accent = scenery.accent(tint, self.style.colours[0])
                self.foot.redraw()
                self.layout()
                self.paint_scene()
                self.paint_frame()
            elif what == "frame":
                if not isinstance(args[0], Exception) and args[0][0] == self.rim_want:
                    self.show_frame(args[0][1])
            elif what == "scene":
                if not isinstance(args[0], Exception) and args[0][0] == self.scene_want and args[0][1]:
                    self.show_scene(args[0][1])
        t = time.monotonic()
        if self.note_until and t > self.note_until:
            self.note_until = 0
            self.artist["text"] = self.key[1] if self.key else ""
        if self.kind == "synced" and self.state:
            i, pause = self.scene()
            if (i, pause) != (self.now, self.pause):
                old, self.now, self.pause = self.now, i, pause
                if self.popping():
                    self.pop()
                for j in (old, i):
                    if j >= 0 and self.items:
                        self.canvas.itemconfig(self.items[j], fill=self.colour(j))
            if self.items and t > self.hold:
                self.target = self.tops[i] if i >= 0 else 0
        self.watch_mouse(t)
        self.drift_scene(t)
        self.draw_seekbar()
        if self.parts or self.dots or self.fx:
            self.animate()
        elif self.items:
            self.glide()
        self.root.after(16, self.tick)


def main():
    if sys.platform != "win32":
        sys.exit("This version runs on Windows only.")
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    lock = kernel.CreateMutexW(None, False, "LyricCornerRunning")  # held until the app exits
    if lock and ctypes.get_last_error() == 183:  # a second click does not open a second card
        return
    events = queue.Queue()
    media = Media(events)
    root = tk.Tk()
    Card(root, media, events)
    media.start()
    threading.Thread(target=landsat.download, daemon=True,
                     args=(lambda done, total: events.put(("photos", done, total)),)).start()
    root.mainloop()


if __name__ == "__main__":
    main()
