"""Tells explicit lyrics from clean ones, and softens a line when a song has no clean version."""
import re

SOFT = {"bitch": "chick", "bitches": "chicks", "fucking": "freaking", "fuckin": "freakin", "motherfucker": "trouble",
        "motherfuckers": "troubles", "bullshit": "nonsense", "shit": "stuff", "ass": "butt", "damn": "dang",
        "goddamn": "dang", "asshole": "jerk", "assholes": "jerks"}
STRONG = (r"\b(?:\w*fuck\w*|\w*shit\w*|bitch\w*|nigg\w+|ass|asses|badass|dumbass|assholes?|puss(?:y|ies)|dick|dicks|"
          r"cocks?|cunts?|hoes?|whores?|sluts?|fagg?\w*|(?:god)?damn|titties|tits|cum)\b")
WORDS = re.compile(STRONG, re.I)
HIDDEN = re.compile(r"\*{2,}|\w\*+\w*|\b[a-z]-(?=\s|$|[,.?!])", re.I)  # f***, n-


def explicit(text):
    return len(WORDS.findall(text))


def hidden(text):
    return len(HIDDEN.findall(text))


def soften(text):
    def swap(m):
        word = m[0]
        new = SOFT.get(word.lower(), word[0] + "-")
        return new.capitalize() if word[0].isupper() and len(new) > 2 else new
    return WORDS.sub(swap, text)
