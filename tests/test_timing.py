"""When words light up, and where the pauses are."""
import timing

SONG = [(1.0, "one two three"), (4.0, "four five six"), (7.0, "seven eight"), (10.0, timing.REST), (20.0, "nine ten")]


def plan():
    return timing.plan([(t, words, None) for t, words in SONG], 30)


def test_words_stay_inside_their_line():
    lines = plan()
    for (start, words), line, after in zip(SONG, lines, lines[1:]):
        when = line.spread(words.split())
        assert when[0] == start and when == sorted(when)
        assert line.end <= after.start + .5


def test_pause_is_found():
    lines = plan()
    assert timing.scene(lines, 0)[0] == -1
    assert timing.scene(lines, 4.5) == (1, None)
    index, pause = timing.scene(lines, 15)
    assert pause and pause[0] == 10 and 19 < pause[1] <= 20


FILE = """lines:
- text: one two-three
  start_ms: 1000
  words:
  - text: 'one '
    start_ms: 1000
  - text: two-
    start_ms: 1900
  - text: three
    start_ms: 2300
plain: |-
  x
"""


def test_word_times_are_used_when_they_are_possible():
    assert timing.attach([(1.02, "one two-three")], FILE)[0][2] == [1.0, 1.9]
    too_fast = FILE.replace("1900", "1010").replace("2300", "1020")
    assert timing.attach([(1.02, "one two-three")], too_fast)[0][2] is None
