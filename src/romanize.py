"""Writes lyrics by sound in A-Z, so that songs in any language can be spelled in Landsat letters."""
import re, subprocess, sys
from functools import lru_cache

PACKAGES = ["anyascii", "pykakasi", "pypinyin"]
ready = False      # set once the word lists are loaded
japanese = False   # the song has kana, so its kanji are read as Japanese, not Chinese


def load():
    """Slow the first time: call from a background thread. Installs the packages if an older setup lacks them."""
    global ready
    try:
        _import()
    except ImportError:
        flags = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
        exe = re.sub(r"pythonw\.exe$", "python.exe", sys.executable, flags=re.I)
        subprocess.run([exe, "-m", "pip", "install", *PACKAGES], check=True, stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **flags)
        import importlib
        importlib.invalidate_caches()
        _import()
    ready = True


def _import():
    global _ascii, _kakasi, _pinyin
    from anyascii import anyascii
    from pykakasi import kakasi
    from pypinyin import lazy_pinyin
    _ascii, _kakasi, _pinyin = anyascii, kakasi(), lazy_pinyin
    _kakasi.convert("愛"); _pinyin("爱")


# ---------- Korean: Revised Romanization, as it is pronounced ----------
L = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
V = "a ae ya yae eo e yeo ye o wa wae oe yo u wo we wi yu eu ui i".split()
T = ["", *"ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ"]
FIRST = dict(zip(L, "g kk n d tt r m b pp s ss".split() + [""] + "j jj ch k t p h".split()))
SPLIT = {"ㄳ": "ㄱㅅ", "ㄵ": "ㄴㅈ", "ㄶ": "ㄴㅎ", "ㄺ": "ㄹㄱ", "ㄻ": "ㄹㅁ", "ㄼ": "ㄹㅂ", "ㄽ": "ㄹㅅ",
         "ㄾ": "ㄹㅌ", "ㄿ": "ㄹㅍ", "ㅀ": "ㄹㅎ", "ㅄ": "ㅂㅅ"}
CLOSE = {**dict.fromkeys("ㄱㄲㅋㄳㄺ", "k"), **dict.fromkeys("ㄴㄵㄶ", "n"), **dict.fromkeys("ㄷㅅㅆㅈㅊㅌㅎ", "t"),
         **dict.fromkeys("ㄹㄼㄽㄾㅀ", "l"), **dict.fromkeys("ㅁㄻ", "m"), **dict.fromkeys("ㅂㅍㅄㄿ", "p"), "ㅇ": "ng"}


def korean(word):
    """One run of Hangul syllables."""
    parts = []
    for c in word:
        n = ord(c) - 0xAC00
        parts.append([L[n // 588], V[n % 588 // 28], T[n % 28]])
    for a, b in zip(parts, parts[1:]):
        end, start = a[2], b[0]
        if not end:
            continue
        if end in "ㅎㄶㅀ":  # h joins the next sound or disappears
            rest = SPLIT.get(end, "ㅎ")[:-1]
            if start in "ㄱㄷㅈ":
                a[2], b[0] = rest, dict(zip("ㄱㄷㅈ", "ㅋㅌㅊ"))[start]
            elif start == "ㅇ":
                a[2] = rest
            end, start = a[2], b[0]
            if not end:
                continue
        if start == "ㅇ" and end != "ㅇ":  # the final consonant slides over
            stay, move = SPLIT.get(end, " " + end)
            if b[1] == "i" and move in "ㄷㅌ":
                move = "ㅈ" if move == "ㄷ" else "ㅊ"
            a[2], b[0] = stay.strip(), move
    out = ""
    for i, (first, vowel, end) in enumerate(parts):
        sound, close = FIRST[first], CLOSE.get(end, "")
        before = CLOSE.get(parts[i - 1][2], "") if i else ""
        if first == "ㄹ" and before:
            sound = "l" if before in ("l", "n") else "n"
        elif first == "ㄴ" and before == "l":
            sound = "l"
        if i + 1 < len(parts) and close:
            follow = parts[i + 1][0]
            if follow in "ㄴㅁㄹ":
                close = {"k": "ng", "t": "n", "p": "m"}.get(close, close)
            if follow == "ㄹ" and close == "n" and end in "ㄴㄵㄶ":
                close = "l"
        out += sound + vowel + close
    return out


# ---------- Indian scripts: their Unicode blocks share one layout, 128 characters apart ----------
INDIC = "[\u0900-\u0963\u0966-\u0D7F\u200c\u200d]+"
VOWELS = {5: "a", 6: "aa", 7: "i", 8: "ee", 9: "u", 10: "oo", 11: "ri", 13: "e", 14: "e", 15: "e", 16: "ai",
          17: "o", 18: "o", 19: "o", 20: "au"}
SIGNS = {0x3E: "aa", 0x3F: "i", 0x40: "ee", 0x41: "u", 0x42: "oo", 0x43: "ri", 0x45: "e", 0x46: "e", 0x47: "e",
         0x48: "ai", 0x49: "o", 0x4A: "o", 0x4B: "o", 0x4C: "au", 0x57: "au"}
CONS = dict(zip(range(0x15, 0x3A), "k kh g gh ng ch chh j jh ny t th d dh n t th d dh n n p ph b bh m y r r l l zh v "
                                   "sh sh s h".split()))
NUKTA = {0x15: "q", 0x16: "kh", 0x17: "g", 0x1C: "z", 0x21: "r", 0x22: "rh", 0x2B: "f"}
EXTRA = dict(zip(range(0x58, 0x60), "q kh g z r rh f y".split()))
TAMIL_SOFT = {0x15: "g", 0x1A: "s", 0x1F: "d", 0x24: "dh", 0x2A: "b"}
TAMIL_HARD = {0x15: "k", 0x1A: "ch", 0x1F: "t", 0x24: "th", 0x2A: "p"}
NASAL = {0x19, 0x1E, 0x23, 0x28, 0x29, 0x2E}


def indic(word):
    chars = [(ord(c) - 0x900) % 128 for c in word if c not in "\u200c\u200d"]
    block = (ord(word[0]) - 0x900) // 128
    tamil, drops_a = block == 5, block in (0, 1, 2, 3)  # Hindi, Bengali, Punjabi, Gujarati leave off a final "a"
    out, i, n = [], 0, len(chars)
    while i < n:
        c = chars[i]
        after = chars[i + 1] if i + 1 < n else None
        if c in CONS or c in EXTRA and not tamil:
            sound = EXTRA.get(c) or CONS[c]
            if after == 0x3C:
                sound = NUKTA.get(c, sound)
                i += 1
                after = chars[i + 1] if i + 1 < n else None
            if tamil and c in TAMIL_HARD:
                joined = i > 1 and chars[i - 1] == 0x4D
                if joined and chars[i - 2] in NASAL:
                    sound = "j" if c == 0x1A else TAMIL_SOFT[c]
                elif joined or after == 0x4D:
                    sound = TAMIL_HARD[c]
                    if joined and chars[i - 2] == c and len(sound) == 2:
                        out[-1] = sound[0]  # "tth", "cch", not "thth", "chch"
                else:
                    sound = TAMIL_SOFT[c] if i or c == 0x1A else TAMIL_HARD[c]
            elif tamil and c == 0x31 and after == 0x4D and chars[i + 2:i + 3] == [0x31]:
                sound = "t"  # as in "kaatru"
            if after in SIGNS:
                out.append(sound + SIGNS[after]); i += 1
            elif after == 0x4D:
                out.append(sound); i += 1
            elif drops_a and len(out) and (after is None):
                out.append(sound)
            else:
                out.append(sound + "a")
        elif c in VOWELS:
            out.append(VOWELS[c])
        elif c in (1, 2):
            out.append("m" if after is None and block > 3 or after in (0x2A, 0x2B, 0x2C, 0x2D, 0x2E) else "n")
        elif c == 3:
            out.append("h")
        elif 0x66 <= c <= 0x6F:
            out.append(str(c - 0x66))
        elif 0x7A <= c <= 0x7F and block == 8:
            out.append("n n r l l k".split()[c - 0x7A])  # Malayalam letters that end a syllable
        i += 1
    text = re.sub("n[gy](?=[gkjc])", "n", "".join(out))  # thangam, panju
    return re.sub("aa$", "a", text) if drops_a else text


# ---------- Any line ----------
@lru_cache(maxsize=2000)
def _convert(line, as_japanese):
    line = re.sub("[가-힣]+", lambda m: korean(m[0]), line)
    line = re.sub(INDIC, lambda m: indic(m[0]), line)
    if line.isascii() or not ready:
        return line
    if re.search("[ぁ-ヿ一-鿿]", line):
        if as_japanese or re.search("[ぁ-ヿ]", line):
            line = " ".join(w["hepburn"] for w in _kakasi.convert(line))
        else:
            line = " ".join(_pinyin(line))
    return re.sub(r"\s+", " ", _ascii(line)).strip()


def latin(line):
    if not ready and re.search("[^\x00-\u02ff가-힣\u0900-\u0d7f\u2000-\u206f♪]", line):
        return line  # not cached: tried again once the word lists are in
    return _convert(line, japanese)
