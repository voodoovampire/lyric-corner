"""Spelling other languages in A-Z, clean wording and genres."""
import genre
import landsat
import pytest
import romanize
import wording


@pytest.mark.parametrize("korean, sound", [
    ("같이", "gachi"), ("독립", "dongnip"), ("좋아", "joa"), ("없어", "eopseo"), ("합니다", "hamnida"),
    ("신라", "silla"), ("먹는", "meongneun"), ("좋다", "jota"), ("종로", "jongno"), ("싫어", "sireo"),
])
def test_korean_is_written_as_it_sounds(korean, sound):
    assert romanize.latin(korean) == sound


@pytest.mark.parametrize("text, sound", [
    ("வணக்கம்", "vanakkam"), ("தங்கம்", "thangam"), ("காற்று", "kaatru"), ("मेरा गाना", "mera gaana"),
    ("ప్రేమ", "prema"), ("മലയാളം", "malayaalam"),
])
def test_indian_scripts(text, sound):
    assert romanize.latin(text) == sound


def test_soften_keeps_the_number_of_words():
    line = "well damn, that is a badass hill"
    assert wording.explicit(line) == 2
    assert wording.soften(line).split()[1] == "dang,"
    assert len(wording.soften(line).split()) == len(line.split())
    assert wording.explicit("a classic passion for grass") == 0


@pytest.mark.parametrize("name, style", [
    ("K-Pop", "K-Pop"), ("Hip-Hop/Rap", "Hip-Hop"), ("Reggaeton", "Latin"), ("Heavy Metal", "Metal"),
    ("Singer/Songwriter", "Folk & Acoustic"), ("Tamil", "Indian"), ("Pop Punk", "Punk"), ("Something else", None),
])
def test_genre_names(name, style):
    assert genre.match(name) == style


def test_spell_and_arrange():
    words = landsat.spell("Café, it's 1000 hills!")
    assert words == ["cafe", "its", "1000", "hills"]
    width, height, spots = landsat.arrange(words, 800, 300, 260)
    assert "".join(c for c, _, _ in spots) == "".join(words)
    assert all(0 <= x and x + width <= 800 and 0 <= y and y + height <= 300 for _, x, y in spots)
