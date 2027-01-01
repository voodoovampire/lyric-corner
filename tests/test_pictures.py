"""Every style, frame and background can be drawn."""
import frames
import motion
import places
import pytest
import scenery


@pytest.mark.parametrize("name", motion.STYLES)
def test_moves_end_at_rest(name):
    style = motion.STYLES[name]
    for move in style.moves:
        right, down, wide, tall, light = move(.9999, 1)
        assert abs(right) + abs(down) < .03 and abs(wide - 1) + abs(tall - 1) < .03 and light > .98
    for n in range(style.count):
        assert len(style.backdrop(n, 12.5)) == 4


@pytest.mark.parametrize("kind", frames.DRAW)
def test_frames(kind):
    assert frames.make(kind, 500, 300, 1, "#ff8040", "#40a0ff").size == (500, 300)


@pytest.mark.parametrize("kind", ["aurora", "orbit", "plain"])
def test_backgrounds(kind):
    assert scenery.make(kind, 463, 281, None, "#522015", "song").size == (556, 337)


def test_every_style_has_a_frame():
    assert set(frames.MATCH) == set(motion.STYLES) and set(frames.MATCH.values()) <= set(frames.KINDS)


def test_places():
    assert len(places.PLACES) == 117
    assert all(-90 <= lat <= 90 and -180 <= lon <= 180 for _, lat, lon in places.PLACES.values())
