"""Finds a song's genre with Apple's public search (no login) and picks one of our styles for it."""
import json, re, urllib.parse, urllib.request
from collections import Counter

# first match wins, so narrow names come before broad ones ("K-Pop" before "Pop")
RULES = [
    ("Anime", r"anime|j-?pop|japanese|vocaloid"),
    ("K-Pop", r"k-?pop|korean|mandopop|cantopop|c-?pop|chinese|thai pop"),
    ("Indian", r"bollywood|indian|tamil|telugu|hindi|punjabi|malayalam|kannada|bengali|marathi|gujarati|devotional|"
               r"carnatic|hindustani|ghazal|sufi|bhangra"),
    ("Caribbean", r"caribbean|soca|calypso|dancehall|zouk|kompa|steelpan"),
    ("Reggae", r"reggae\b|ska\b|dub\b"),
    ("Afro", r"afro|african|amapiano|highlife|soukous|worldwide|world\b"),
    ("Latin", r"latin|reggaeton|salsa|bachata|m[uú]sica\b|urbano|cumbia|tango|flamenco|samba|bossa|mpb|sertanejo|brazil|regional mex"),
    ("Hip-Hop", r"hip.?hop|rap\b|trap|drill|grime"),
    ("Funk & Disco", r"funk|disco|boogie"),
    ("R&B", r"r&b|rhythm"),
    ("Soul", r"soul|gospel|motown|christian"),
    ("Ambient", r"ambient|new age|chill|lo-?fi|downtempo|meditation|sleep|environment"),
    ("Electronic", r"electronic|dance|house|techno|trance|edm|dubstep|drum|jungle|garage|electro|industrial"),
    ("Blues", r"blues"),
    ("Jazz", r"jazz|swing|big band|vocal|easy listening|lounge"),
    ("Instrumental", r"instrumental|score|guitar"),
    ("Classical", r"classical|opera|orchestral|chamber|piano|baroque|romantic era"),
    ("Metal", r"metal|hardcore|deathcore|djent"),
    ("Punk", r"punk|emo\b|screamo"),
    ("Folk & Acoustic", r"folk|acoustic|singer|celtic"),
    ("Country", r"country|americana|bluegrass"),
    ("Rock", r"rock|alternative|indie|grunge"),
    ("Pop", r"pop"),
]


def match(name):
    for style, words in RULES:
        if re.search(words, name or "", re.I):
            return style
    return None


def from_words(text):
    """A guess from the writing of the lyrics, for songs the search does not know."""
    letters = [c for c in text if c.isalpha()]
    share = lambda a, b: sum(a <= c <= b for c in letters) / max(1, len(letters))
    if share("가", "힣") > .15:
        return "K-Pop"
    if share("ぁ", "ヿ") > .15:
        return "Anime"
    if share("\u0900", "\u0d7f") > .15:
        return "Indian"
    return None


def lookup(title, artist):
    """Apple's own genre name, or None."""
    url = "https://itunes.apple.com/search?" + urllib.parse.urlencode(
        dict(term=f"{title} {artist}", entity="song", limit=10))
    req = urllib.request.Request(url, headers={"User-Agent": "LyricCorner/3.0 (personal desktop widget)"})
    with urllib.request.urlopen(req, timeout=15) as r:
        rows = json.load(r).get("results", [])
    plain = lambda s: re.sub(r"\W", "", s or "").lower()
    rows = [r for r in rows if plain(artist) and (plain(artist) in plain(r.get("artistName"))
                                                  or plain(r.get("artistName")) in plain(artist))]
    exact = [r for r in rows if plain(title) in plain(r.get("trackName"))] or rows
    names = Counter(r["primaryGenreName"] for r in exact if r.get("primaryGenreName"))
    return names.most_common(1)[0][0] if names else None
