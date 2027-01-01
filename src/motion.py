"""How each genre moves.

A move runs while a letter is being sung: move(u, n) with u from 0 to 1 and n the letter's number. It returns
(right, down, width, height, light): offsets in letter heights, sizes as a share of normal, light from 0 to 1.
An idle keeps lit letters moving afterwards: idle(t, n) -> (right, down), t in seconds.
A backdrop draws shapes behind the letters: shape(n, t) -> (x, y, size, strength), x and y as shares of the
window, size as a share of its height."""
from dataclasses import dataclass
from math import cos, floor, pi, sin


def noise(n):
    """A fixed random number from 0 to 1 for every n."""
    x = sin(n * 127.1 + 11.7) * 43758.5453
    return x - floor(x)


def ease(u):
    return 1 - (1 - u) ** 3


# ---------- moves ----------
def flip(u, n):
    return 0, -.06 * sin(pi * u), max(.06, abs(cos(pi * u))), 1 + .06 * sin(pi * u), float(u > .5)

def spin(u, n):
    return 0, -.1 * sin(pi * u), max(.06, abs(cos(3 * pi * u))), 1, float(u > .5)

def wave(u, n):
    return 0, -.3 * sin(pi * u), 1, 1, float(u > .15)

def pop(u, n):
    s = 1 + .38 * sin(pi * min(1, u * 1.25)) * (1 - u * .6) - .07 * sin(pi * max(0, u * 2 - 1))
    return 0, 0, s, s, 1

def heart(u, n):  # two quick beats
    s = 1 + .26 * abs(sin(2 * pi * u)) * (1 - u * .4)
    return 0, 0, s, s, 1

def drop(u, n):
    fall = (1 - u / .6) ** 2 if u < .6 else .12 * sin(pi * (u - .6) / .4)
    return 0, -.75 * fall, 1, 1, 1

def slam(u, n):
    s = 1 + .9 * (1 - u) ** 3
    return .05 * sin(u * 6 * pi) * (1 - u), 0, s, s, 1

def stomp(u, n):  # squashed flat, then up
    k = sin(pi * u) * (1 - u)
    return 0, .25 * k, 1 + .35 * k, 1 - .55 * k, 1

def shake(u, n):
    k = 1 - u
    return .16 * k * sin(u * 9 * pi + n), .1 * k * cos(u * 11 * pi + n), 1 + .2 * k, 1 + .2 * k, 1

def headbang(u, n):
    return 0, .28 * abs(sin(2 * pi * u)) * (1 - u), 1, 1 + .12 * sin(pi * u), 1

def glitch(u, n):  # jumps between places instead of moving smoothly
    step = floor(u * 7)
    k = 1 - u
    return ((noise(n * 9 + step) - .5) * .7 * k, (noise(n * 5 + step + 40) - .5) * .25 * k,
            1 + (noise(n + step * 3) - .5) * .7 * k, 1, float(noise(n * 3 + step) < .35 + u))

def scan(u, n):  # a thin line opens up like an old screen
    return 0, 0, min(1, .1 + u * 2), min(1, max(.05, u * 2 - 1)), 1

def glide(u, n):
    return -.5 * (1 - ease(u)), 0, 1, 1, ease(u)

def melt(u, n):
    return 0, .22 * (1 - ease(u)), 1, 1 + .18 * sin(pi * u), ease(u)

def swing(u, n):  # neighbours go opposite ways, late like a swung note
    v = u ** 1.6
    return .1 * sin(2 * pi * v) * (1 if n % 2 else -1), -.26 * sin(pi * v) * (1 if n % 2 else -1), 1, 1, min(1, v * 3)

def bloom(u, n):
    s = .82 + .18 * ease(u)
    return 0, 0, s, s, ease(u)

def rise(u, n):
    return 0, .3 * (1 - ease(u)), 1, 1, ease(u)

def hips(u, n):
    return .26 * sin(2 * pi * u) * (1 - u * .3), -.08 * abs(sin(2 * pi * u)), 1 + .08 * sin(4 * pi * u), 1, 1

def twirl(u, n):
    return .2 * sin(2 * pi * u), -.2 * sin(pi * u), max(.06, abs(cos(2 * pi * u))), 1, float(u > .25)

def lazy(u, n):  # waits for the off-beat
    v = max(0, u - .25) / .75
    return 0, -.16 * sin(pi * v), 1, 1, min(1, v * 4)

def trot(u, n):
    return .06 * sin(4 * pi * u), -.16 * abs(sin(2 * pi * u)), 1, 1, 1

def toss(u, n):  # thrown up and turned over, like a pancake
    return 0, -.5 * sin(pi * u), 1, max(.06, abs(cos(2 * pi * u))), 1

def strut(u, n):
    return .12 * sin(2 * pi * u) * (1 if n % 2 else -1), 0, 1 + .18 * sin(2 * pi * u) * (1 - u), 1 - .18 * sin(2 * pi * u) * (1 - u), 1

def drumbeat(u, n):  # three hits, each softer
    k = abs(sin(3 * pi * u)) * (1 - u)
    return 0, -.32 * k, 1, 1, 1

def dash(u, n):  # shoots in from the side
    return -1.3 * (1 - ease(min(1, u * 1.4))), 0, 1 + .5 * max(0, 1 - u * 2), 1, 1

def breathe(u, n):
    s = 1 + .05 * sin(pi * u)
    return 0, 0, s, s, ease(u)

def fade(u, n):
    return 0, 0, 1, 1, u

def still(u, n):
    return 0, 0, 1, 1, 1


# ---------- idles ----------
def calm(t, n): return 0, 0
def bob(t, n): return 0, -.035 * abs(sin(t * 2 * pi * 1.0))
def ripple(t, n): return 0, .035 * sin(t * 4 - n * .55)
def nod(t, n): return 0, .045 * max(0, sin(t * 2 * pi * .75)) ** 3
def sway(t, n): return .05 * sin(t * 1.5 - n * .12), .015 * sin(t * 3)
def float_(t, n): return .03 * sin(t * .7 + n), .06 * sin(t * .9 + n * 1.7)
def buzz(t, n): return (.05 * (noise(n + floor(t * 12)) - .5), 0) if noise(n * 7 + floor(t * 3)) > .8 else (0, 0)
def rumble(t, n): return .022 * sin(t * 31 + n * 2), .022 * cos(t * 37 + n * 3)
def swung(t, n): return 0, .04 * sin(t * 2 * pi * .8 + (pi if n % 2 else 0))
def salsa(t, n): return .06 * sin(t * 2 * pi * .8), .02 * sin(t * 4 * pi * .8)
def groove(t, n): return .03 * sin(t * 2 * pi), -.04 * abs(sin(t * 2 * pi + (n % 3) * .7))
def poly(t, n): return 0, -.045 * max(0, sin(t * 2 * pi * (.8 if n % 2 else 1.2))) ** 2
def jump(t, n): return 0, -.06 * abs(sin(t * 2 * pi * 1.1 + n * .25))
def tide(t, n): return .03 * sin(t * .9), .05 * sin(t * .9 - n * .3)
def skank(t, n): return 0, -.05 * max(0, sin(t * 2 * pi * .6 + pi)) ** 2


# ---------- backdrops ----------
def bubbles(n, t):
    a, speed = noise(n), .05 + .07 * noise(n + 50)
    y = 1.1 - (t * speed + noise(n + 9)) % 1.2
    return a + .02 * sin(t + n), y, .012 + .035 * noise(n + 20), .5

def stars(n, t):
    return noise(n), noise(n + 31), .012 + .028 * noise(n + 7), max(0, sin(t * (1 + 2 * noise(n + 3)) + n * 2)) * .9

def bars(n, t):  # drawn from the floor up, see BARS
    high = .05 + .2 * abs(sin(t * (2.1 + noise(n) * 2.4) + n * 1.3)) * (.5 + .5 * abs(sin(t * 4.7)))
    return (n + .5) / 24, 1, high, .28

def glows(n, t):
    return .5 + .5 * sin(t * .13 * (1 + noise(n)) + n * 2.1), .5 + .16 * cos(t * .11 + n * 1.3), .2 + .13 * noise(n), .16

def rings(n, t):
    grow = (t * .09 + n / 7) % 1
    return .5, .5, grow * .95, .45 * (1 - grow)

def grid(n, t):  # lines rushing towards you
    return 0, .55 + .45 * ((n / 9 + t * .28) % 1) ** 2, 0, .55

def sparks(n, t):
    life = (t * (.5 + .5 * noise(n + 4)) + noise(n)) % 1
    round_ = floor(t * (.5 + .5 * noise(n + 4)) + noise(n))
    x = noise(n * 3 + round_)
    return x + (noise(n + 8) - .5) * .25 * life, 1.02 - .9 * life + .35 * life * life, .007 + .012 * (1 - life), .95 * (1 - life)

def notes(n, t):
    y = 1.1 - (t * (.035 + .03 * noise(n)) + noise(n + 2)) % 1.2
    return noise(n + 5) + .03 * sin(t * 1.3 + n), y, .05 + .04 * noise(n + 6), .5

def staff(n, t):
    return 0, .3 + n * .1, .05, .4

def dust(n, t):
    return (noise(n) + t * .006 * (1 + noise(n + 1))) % 1, noise(n + 14) + .03 * sin(t * .4 + n), .003 + .008 * noise(n + 2), .35 + .45 * sin(t * .8 + n * 3)

def petals(n, t):
    y = (t * (.05 + .05 * noise(n)) + noise(n + 2)) % 1.2 - .1
    return noise(n + 5) + .05 * sin(t * 1.2 + n * 2), y, .012 + .016 * noise(n + 6), .8

def stripes(n, t):
    return 0, (n + .5) / 6, .035 + .012 * sin(t * 1.9 + n * .9), .3

def fireflies(n, t):
    return noise(n) + .05 * sin(t * .5 + n * 3), noise(n + 14) + .05 * cos(t * .6 + n), .007 + .006 * noise(n + 2), max(0, sin(t * .9 + n * 2.3)) ** 2

def rangoli(n, t):  # turning circles of dots
    ring = n % 3
    count, r = (10, 16, 22)[ring], (.2, .33, .46)[ring]
    a = 2 * pi * (n // 3) / count + t * (.16, -.11, .08)[ring]
    return .5, .5, r, a  # placed by the "orbit" shape


def leaves(n, t):
    y = (t * (.035 + .03 * noise(n)) + noise(n + 2)) % 1.2 - .1
    return noise(n + 5) + .09 * sin(t * .8 + n * 2), y, .013 + .014 * noise(n + 6), .75

def zigzags(n, t):
    return (t * .03 * (1 if n % 2 else -1)) % 1, (.06, .13, .87, .94)[n], .025, .6

def soundwave(n, t):
    return 0, .5, .05 + .1 * abs(sin(t * .7 + n * .6)), .5 - .07 * n

def speed(n, t):  # lines bursting from the middle
    return noise(n), noise(n + floor(t * 5) * 13), .04 + .05 * noise(n + 3), .5

def crosses(n, t):
    beat = floor(t * 1.5 + noise(n))
    return noise(n + beat * 7), noise(n * 3 + beat), .04 + .06 * noise(n + 1), .8 * (1 - (t * 1.5 + noise(n)) % 1)

def sea(n, t):
    return 0, .74 + n * .065 + .01 * sin(t * .9 + n), .022, .6 - .06 * n

def bolts(n, t):  # one at a time, each fading out slowly
    beat = t * .45 + n / 3
    return noise(n + floor(beat) * 5), 0, .9, .9 * max(0, 1 - (beat % 1) * 2.2)

def rain(n, t):
    y = (t * (.55 + .3 * noise(n)) + noise(n + 2)) % 1.2 - .1
    return noise(n + 5), y, .03 + .03 * noise(n + 6), .45

def floor_lights(n, t):  # a dance floor: 12 x 5 squares
    glow = max(0, sin(t * 2.2 + noise(n) * 6.3))
    return (n % 12 + .5) / 12, (n // 12 + .5) / 5, .085, .1 + .4 * glow

def hearts(n, t):
    a, y, size, _ = bubbles(n, t)
    return a, y, .045 + .06 * noise(n + 20) + .006 * sin(t * 5 + n), .7

def night(n, t):
    return noise(n), noise(n + 31), .03 + .035 * noise(n + 7), .3 + .3 * sin(t * (.3 + .3 * noise(n + 3)) + n * 2)

def confetti(n, t):
    y = (t * (.12 + .12 * noise(n)) + noise(n + 2)) % 1.2 - .1
    return noise(n + 5) + .03 * sin(t * 3 + n), y, .009 + .008 * noise(n + 6), .95

def slow_waves(n, t):
    return 0, .2 + n * .15, .05 + .015 * sin(t * .3 + n), .35

def halo(n, t):  # one ring, breathing in and out every eight seconds
    return .5, .5, .3 + n * .1 + .03 * sin(t * 2 * pi / 8), .22 - .05 * n

def steam(n, t):
    y = 1.05 - (t * .07 + noise(n + 2)) % 1.1
    return .08 + .84 * noise(n + 5) + .025 * sin(t * 1.4 + n + y * 7), y, .02 + .05 * (1 - y), .3 * max(0, min(1, y * 1.3))

def meadow(n, t):
    return noise(n + 5) + .02 * sin(t * .9 + n), .35 + .6 * noise(n + 9) + .015 * sin(t * .7 + n * 2), .04 + .04 * noise(n + 6), .6

def road(n, t):  # dashes passing by
    return (n / 7 - t * .22) % 1.15 - .07, .9, .014, .8

def pixels(n, t):
    step = floor(t * 3 + noise(n) * 3)
    return floor(noise(n + step * 3) * 32) / 32, floor(noise(n * 5 + step) * 18) / 18, .014, .7


@dataclass
class Style:
    moves: list
    idle: object
    length: float        # seconds a move takes
    backdrop: object
    shape: str           # oval, star, petal, bar, line, curve, stripe, orbit, square, rain, bolt, zig, burst, dash, or characters to draw
    count: int
    colours: tuple


STYLES = {
    "Pop": Style([pop, wave, flip, drop], bob, .42, bubbles, "oval", 18, ("#ff7eb6", "#ffd166", "#7ee0ff")),
    "K-Pop": Style([heart, spin, pop, flip, wave], ripple, .46, stars, "star", 30, ("#ff8ad8", "#b79cff", "#8af3ff")),
    "Hip-Hop": Style([slam, stomp, drop], nod, .36, bars, "bar", 24, ("#ffb000", "#ff5d3b")),
    "R&B": Style([glide, melt], sway, .7, glows, "glow", 6, ("#b04cff", "#ff4f8b", "#5a5cff")),
    "Soul": Style([melt, hips, rise], sway, .65, rings, "ring", 7, ("#ffb45e", "#ff7d4d")),
    "Electronic": Style([glitch, scan, flip], buzz, .34, grid, "line", 9, ("#19f0ff", "#ff2bd6")),
    "Rock": Style([shake, headbang, slam], rumble, .38, sparks, "oval", 34, ("#ff6a2b", "#ffd23f", "#ff3030")),
    "Jazz": Style([swing, twirl, lazy], swung, .6, notes, "♪♫♩", 12, ("#f4c76a", "#8fc7d8")),
    "Classical": Style([bloom, rise], float_, .9, staff, "curve", 5, ("#f3e9cf",)),
    "Ambient": Style([bloom, melt], float_, 1.2, dust, "oval", 46, ("#d8f1ff", "#b8c6ff")),
    "Latin": Style([hips, twirl, pop], salsa, .5, petals, "petal", 24, ("#ff4d4d", "#ffb703", "#ff6fb1")),
    "Reggae": Style([lazy, wave], skank, .55, stripes, "stripe", 6, ("#2fbf5b", "#ffd23f", "#e5383b")),
    "Country": Style([trot, rise, wave], sway, .5, fireflies, "oval", 24, ("#ffe08a", "#ffc24b")),
    "Indian": Style([twirl, bloom, hips], ripple, .55, rangoli, "orbit", 48, ("#ff9f1c", "#ffd23f", "#ff4f79")),
    "Folk & Acoustic": Style([rise, trot, glide], sway, .6, leaves, "petal", 20, ("#c98b3c", "#8fae5d", "#d9683c")),
    "Afro": Style([drumbeat, hips, stomp], poly, .46, zigzags, "zig", 4, ("#ffb703", "#2fbf71", "#e4572e")),
    "Caribbean": Style([hips, lazy, drumbeat], tide, .55, sea, "curve", 4, ("#25d0c9", "#3aa0ff", "#ffe08a")),
    "Instrumental": Style([bloom, glide, wave], ripple, .7, soundwave, "curve", 5, ("#9fd3ff", "#d3b6ff")),
    "Anime": Style([dash, spin, slam, heart], bob, .42, speed, "burst", 26, ("#ffffff", "#ffe45e", "#ff8ac2")),
    "Punk": Style([shake, glitch, stomp], buzz, .32, crosses, "✖", 9, ("#ff2e63", "#d8ff3e", "#ffffff")),
    "Metal": Style([slam, headbang, shake], rumble, .34, bolts, "bolt", 3, ("#cfd8ff", "#ff4b4b")),
    "Blues": Style([melt, lazy, swing], sway, .75, rain, "rain", 40, ("#6ea8ff", "#9bb8d9")),
    "Funk & Disco": Style([strut, twirl, pop], groove, .46, floor_lights, "square", 60, ("#ff3ea5", "#ffc53e", "#3ec9ff", "#9d5cff")),
}
# Moods are chosen by the person and stay on for every song.
MOODS = {
    "Love": Style([heart, melt, glide], sway, .7, hearts, "♥", 16, ("#ff5c8a", "#ff9ab5", "#e0336b")),
    "Party": Style([pop, drop, spin, strut], jump, .4, confetti, "square", 46, ("#ff3ea5", "#ffd23f", "#3ec9ff", "#6bff8a")),
    "Chill": Style([melt, glide, breathe], tide, .8, slow_waves, "curve", 5, ("#8ad7c9", "#a9b8ff")),
    "Mood": Style([fade, melt], float_, .9, glows, "glow", 6, ("#4b3bff", "#a0307e", "#1f6f8b")),
    "Sleep": Style([fade, breathe], calm, 1.5, night, "★☾", 22, ("#cfd6ff", "#ffeebb")),
    "Focus": Style([fade], calm, .5, halo, "ring", 2, ("#bcd4e6",)),
    "Workout": Style([slam, headbang, stomp, dash], jump, .34, bars, "bar", 24, ("#ff3b3b", "#ffb000")),
    "Cooking & Dining": Style([toss, pop, lazy], bob, .55, steam, "oval", 16, ("#fff3e0", "#ffd9a8")),
    "Nature & Noise": Style([rise, wave, breathe], tide, .8, meadow, "✿❀", 22, ("#8fd694", "#f7d6e0", "#c3e88d")),
    "Travel": Style([dash, glide, wave], bob, .5, road, "dash", 8, ("#ffe08a",)),
    "Gaming": Style([glitch, scan, pop], buzz, .36, pixels, "square", 34, ("#39ff88", "#ff4bd8", "#4bc8ff")),
    "Rainy Day": Style([melt, fade, rise], calm, .8, rain, "rain", 60, ("#a8c4dc", "#7f9bb5")),
}
GENRES = STYLES
STYLES = {**GENRES, **MOODS}
DEFAULT = "Pop"
