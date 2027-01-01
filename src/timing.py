"""When each word is sung, where the singer pauses, and when the next line should come in."""
import re
from bisect import bisect_right

REST = "♪"
FASTEST = 22      # letters per second; word timings quicker than this are wrong (some files have them)
LONG_PAUSE = 4.0  # seconds without singing before the line makes way for the countdown


def tokens(line):
    """Words, or single characters for writing without spaces (Japanese, Chinese)."""
    words = line.split()
    out = []
    for w in words:
        out += re.findall(r"[぀-ヿ一-鿿][ーぁぃぅぇぉっゃゅょァィゥェォッャュョ、。！？]*|[^぀-ヿ一-鿿]+", w)
    return out


def weight(word):
    return sum(c.isalnum() for c in word) + 1.2


def read_words(text):
    """LRCLIB's word-timed file -> [(line start, [(word start, word)])], in seconds."""
    lines, word_part, pending = [], False, None
    for row in text.split("\n"):
        if re.match(r"plain\s*:", row):
            break
        m = re.match(r"(\s*)- text: ?(.*)$", row)
        if m:
            value = m[2]
            if value[:1] == value[-1:] and value[:1] in ("'", '"') and len(value) > 1:
                value = value[1:-1].replace("''", "'").replace('\\"', '"')
            if m[1]:
                pending = value
            else:
                lines.append([None, []]); pending = None
            continue
        m = re.match(r"\s*start_ms: (\d+)", row)
        if m and lines:
            at = int(m[1]) / 1000
            if pending is not None:
                lines[-1][1].append((at, pending)); pending = None
            elif lines[-1][0] is None:
                lines[-1][0] = at
    out = []
    for start, parts in lines:
        words, joined = [], False
        for at, part in parts:  # "good-" + "good" is one word; a space ends a word
            if joined:
                words[-1] = (words[-1][0], words[-1][1] + part)
            elif part.strip():
                words.append((at, part))
            joined = bool(words) and not part.endswith(" ")
        if start is not None:
            out.append((start, [(a, w.strip()) for a, w in words]))
    return out


def attach(lines, text):
    """[(start, words)] -> [(start, words, word starts or None)]"""
    try:
        timed = sorted(read_words(text or ""), key=lambda x: x[0])
    except Exception:
        timed = []
    out = []
    for t, line in lines:
        near = min(timed, key=lambda x: abs(x[0] - t), default=None)
        starts = None
        if near and abs(near[0] - t) < .2 and len(near[1]) == len(line.split()) > 1:
            starts = [a for a, _ in near[1]]
            letters = sum(len(w) for _, w in near[1][:-1])
            if starts != sorted(starts) or (starts[-1] - starts[0]) * FASTEST < letters:
                starts = None
        out.append((t, line, starts))
    return out


class Line:
    def __init__(self, start, end, starts, words):
        self.start, self.end, self.appear, self.rest = start, end, start, False
        # known points: share of the line sung -> time
        weights = [weight(w) for w in words] or [1]
        total, done = sum(weights), 0
        self.points = []
        for i, w in enumerate(weights):
            at = starts[i] if starts else start + (end - start) * done / total
            self.points.append((done / total, at))
            done += w
        self.points.append((1, max(end, self.points[-1][1] + .1)))

    def spread(self, words):
        """Start times for these words, which may be spelled differently from the original."""
        total, done, out = sum(map(weight, words)) or 1, 0, []
        for w in words:
            share = done / total
            i = min(bisect_right(self.points, (share + 1e-9, 9e9)) - 1, len(self.points) - 2)
            (a, ta), (b, tb) = self.points[i], self.points[i + 1]
            out.append(ta + (tb - ta) * (share - a) / (b - a))
            done += w and weight(w)
        return out


def plan(lines, duration):
    """A Line for every timed lyric line."""
    size = lambda w: sum(map(weight, w.split()))
    nexts = [b[0] for b in lines[1:]] + [max(duration or 0, lines[-1][0] + 4)]
    pace = sorted((n - t) / size(w) for (t, w, _), n in zip(lines, nexts) if w != REST and .3 < n - t < 8)
    pace = min(max(pace[len(pace) * 2 // 5], .04), .28) if pace else .1  # this song's seconds per letter
    out = []
    for i, ((t, words, starts), n) in enumerate(zip(lines, nexts)):
        room = max(.1, n - t)
        if starts:
            end = min(n, starts[-1] + max(.25, pace * weight(words.split()[-1])))
        elif i + 1 < len(lines) and lines[i + 1][1] == REST:
            end = t + min(room * .96, max(1, pace * size(words) * 1.8))  # the file marks where the singing stops
        else:
            end = t + min(room * .93, max(.4, pace * size(words)))
        line = Line(t, end, starts, words.split())
        line.rest = words == REST
        if out and not line.rest:  # come in a little early when there is time, to read ahead
            free = t - (out[-1].start if out[-1].rest else out[-1].end)
            line.appear = t - min(.5, max(0, free * .6))
        elif not out:
            line.appear = max(0, t - .8)
        out.append(line)
    return out


def scene(lines, at):
    """(index of the line to show or -1, None or (start, end) of the pause we are in)"""
    i = -1
    for j, line in enumerate(lines):
        if line.appear > at:
            break
        i = j
    if i < 0:
        return -1, None
    after = lines[i + 1].appear if i + 1 < len(lines) else None
    if lines[i].rest:
        return i, (lines[i].start, after)
    begin = lines[i].end + .8
    if after and after - begin > LONG_PAUSE and at >= begin:
        return i, (begin, after)
    return i, None
