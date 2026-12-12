"""Place names -> Immich city/country filters ("dog in Paris", "koira Pariisissa", "Hund in München").

Matching runs on the English translation, where the MT model has already turned inflected or local
names into one form ("Pariisissa", "à Paris", "в Париже" -> "in Paris"). A single word only counts
as a place after a preposition or when capitalised mid-sentence, so "a nice view" never becomes Nice.
The place list comes from the user's own library (Immich search suggestions), refreshed every 30 min.
"""
import hashlib
import json
import re
import threading
import time
import urllib.request

from .spell import strip_accents

TTL = 1800
AUTH = ("cookie", "authorization", "x-api-key", "x-immich-user-token", "x-immich-session-token")
PREPS = {"in", "at", "near", "from", "to", "around", "outside", "inside", "on"}
_cache, _lock = {}, threading.Lock()


def norm(s):
    return re.sub(r"\s+", " ", strip_accents(s.lower())).strip()


def cache_key(headers):
    """One key per set of credentials, whichever header carries them; a hash, so no token is kept."""
    auth = sorted((k.lower(), v) for k, v in headers.items() if k.lower() in AUTH)
    return hashlib.sha256(json.dumps(auth).encode()).hexdigest()


def load(immich_url, headers):
    """{normalised name: ("city"|"country", original)} for this user's library."""
    key = cache_key(headers)
    with _lock:
        hit = _cache.get(key)
        if hit and time.time() - hit[0] < TTL:
            return hit[1]
    names = {}
    for kind in ("country", "city"):
        try:
            req = urllib.request.Request(f"{immich_url}/api/search/suggestions?type={kind}", headers=headers)
            for v in json.load(urllib.request.urlopen(req, timeout=15)):
                if v and len(v) >= 3:
                    names[norm(v)] = (kind, v)
        except Exception:
            pass
    now = time.time()
    with _lock:
        for k in [k for k, (t, _) in _cache.items() if now - t >= TTL]:  # forget logged-out sessions
            del _cache[k]
        _cache[key] = (now, names)
    return names


def extract(english, names):
    """Returns (english_without_place, {"city": [...], "country": [...]}) or (english, None)."""
    if not names:
        return english, None
    words = english.split()
    found = {"city": [], "country": []}
    i, keep = 0, []
    while i < len(words):
        hit = None
        for n in (3, 2, 1):
            if i + n > len(words):
                continue
            span = " ".join(words[i:i + n]).strip(",.")
            k = norm(span)
            if k not in names:
                continue
            prev = words[i - 1].lower() if i else ""
            capital = span[:1].isupper() and i > 0
            if n > 1 or prev in PREPS or capital:
                hit = (n, names[k])
                break
        if hit:
            n, (kind, original) = hit
            found[kind].append(original)
            if keep and keep[-1].lower() in PREPS:
                keep.pop()
            i += n
        else:
            keep.append(words[i])
            i += 1
    if not (found["city"] or found["country"]):
        return english, None
    return " ".join(keep), found
