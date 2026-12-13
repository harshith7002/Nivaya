"""Fuzzy match a person's name (from Google) against a Crossref author list.

Handles the ways Indian names show up in paper metadata:
  - initials:            "K. Harshith"      vs "Harshith Kumar"
  - swapped order:       "Rao, Asha"        vs "Asha Rao"
  - joined initials:     "A.K. Sharma"      vs "Anil Kumar Sharma"
  - spelling variants:   "Harshit Reddy"    vs "Harshith Reddy"
  - accents/punctuation: "José Núñez"       vs "Jose Nunez"

Rules (each author is checked on their own):
  1. Every full word in the author's name must match a different word of the user's name
     (exactly, or with similarity >= 0.85 when both words have 4+ letters).
  2. Author initials must match the first letter of a still-unmatched user word (or a user
     initial). A user initial may also stand in for an author's full word ("G. Hinton").
     Extra author initials that match nothing (a middle initial) are tolerated.
  3. At least one full word must match, and if the user's name has 2+ words, at least 2
     tokens must match. A lone shared surname ("Rao" vs "Asha Rao") is not enough.
"""
import re
import unicodedata
from difflib import SequenceMatcher

FUZZY_MIN_LEN = 4
FUZZY_RATIO = 0.85
MAX_AUTHORS = 200


def tokens(name):
    """'A.K. Sharma-Rao' -> ['a', 'k', 'sharma', 'rao']"""
    if not name:
        return []
    text = unicodedata.normalize("NFKD", str(name))
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    out = []
    for part in re.split(r"[^a-z.]+", text):
        if not part:
            continue
        # "a.k." -> ["a", "k"]; "k." -> ["k"]; "kumar." -> ["kumar"]
        out.extend(p for p in part.split(".") if p)
    return out


def _word_match(a, b):
    if a == b:
        return True
    if len(a) >= FUZZY_MIN_LEN and len(b) >= FUZZY_MIN_LEN:
        return SequenceMatcher(None, a, b).ratio() >= FUZZY_RATIO
    return False


def name_matches(user_name, author_tokens):
    user = tokens(user_name)
    if not author_tokens or not any(len(t) > 1 for t in user):
        return False
    words = [t for t in author_tokens if len(t) > 1]
    initials = [t for t in author_tokens if len(t) == 1]
    if not words:
        return False

    free_words = [t for t in user if len(t) > 1]
    free_initials = [t for t in user if len(t) == 1]
    matched = full = 0
    # Full words first, longest first, each against its most similar user word.
    for w in sorted(words, key=len, reverse=True):
        best = max(free_words, key=lambda u: SequenceMatcher(None, w, u).ratio(), default=None)
        if best is not None and _word_match(w, best):
            free_words.remove(best)
            full += 1
        elif w[0] in free_initials:  # user wrote an initial, paper spells it out ("G. Hinton" vs "Geoffrey")
            free_initials.remove(w[0])
        else:
            return False
        matched += 1
    for i in initials:
        hit = next((u for u in free_words if u[0] == i), None)
        if hit:
            free_words.remove(hit)
            matched += 1
        elif i in free_initials:
            free_initials.remove(i)
            matched += 1
    return full >= 1 and matched >= min(2, len(user))


def author_tokens(author):
    """Crossref author dict -> tokens. Organisation authors (only 'name') are skipped."""
    if not isinstance(author, dict):
        return []
    return tokens(f"{author.get('given') or ''} {author.get('family') or ''}")


def is_author(user_name, authors):
    return any(name_matches(user_name, author_tokens(a)) for a in (authors or [])[:MAX_AUTHORS])
