"""Small profanity filter for report comments (English + common Hindi/Hinglish abuse).

Deliberately conservative: it blocks obvious abuse, including simple leetspeak
(f*ck -> fck is not caught, f0ck / fuuuck are), without tripping on ordinary words
like "Gandhi", "Scunthorpe" or "assessment".
"""
import re

# Matched as the START of a word, so "fucking" and "chutiye" are caught.
STEMS = (
    "fuck", "fuk", "fock", "fcuk", "phuck", "motherfuck", "shit", "bullshit", "bitch", "bastard", "asshole", "cunt", "whore",
    "slut", "dickhead",
    "chutiy", "chutya", "madarchod", "maderchod", "behenchod", "bhenchod", "benchod", "bhosd", "bhosad",
    "harami", "jhaat", "lavd",
)
# Matched as whole words only (prefix matching these would hit "retardant", "laudable", "randint"...).
WORDS = {
    "dick", "dicks", "retard", "retarded", "retards", "gandu", "gaand", "chod", "bsdk", "lodu", "lauda",
    "lund", "randi", "kutti", "kamina", "kamine", "wtf", "stfu",
}

_LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s", "!": "i"})


def _normalise(text):
    text = text.lower().translate(_LEET)
    return re.sub(r"(.)\1{2,}", r"\1", text)  # fuuuuck -> fuck


def contains_profanity(text):
    if not text:
        return False
    for word in re.findall(r"[a-z]+", _normalise(text)):
        if word in WORDS or word.startswith(STEMS):
            return True
    return False
