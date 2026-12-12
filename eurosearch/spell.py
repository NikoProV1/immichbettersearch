"""Spell correction and dictionary-based language detection.

Hunspell runs as a long-lived `hunspell -a` pipe per dictionary (fast, no Python bindings needed).
Finnish uses Voikko when available. A word is only corrected when it is unknown in the query language,
unknown in English (loanwords like "laptop", "pizza"), not a protected brand/model, and the best suggestion
is within a small edit distance. Anything uncertain is left as typed.
"""
import concurrent.futures
import os
import re
import subprocess
import threading
import unicodedata

from .languages import LANGUAGES

DICT_DIR = os.environ.get("HUNSPELL_DIR", "/usr/share/hunspell")
WORD = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*", re.UNICODE)
CYRILLIC = re.compile(r"[Ѐ-ӿ]")

# Brands and model words that dictionaries do not know but must never be "corrected".
PROTECTED = set("""
audi bmw mercedes benz volvo saab toyota volkswagen vw ford opel skoda škoda seat cupra peugeot citroen citroën renault
dacia fiat alfa romeo lancia ferrari lamborghini maserati porsche bugatti mclaren aston martin bentley rolls royce jaguar
tesla nissan honda mazda mitsubishi subaru suzuki hyundai kia lexus chevrolet chevy dodge jeep cadillac lada trabant
yamaha kawasaki ducati harley davidson triumph aprilia ktm husqvarna vespa piaggio tunturi solifer rieju derbi
iphone ipad macbook samsung galaxy pixel nokia playstation xbox nintendo lego ikea instagram
""".split())


def strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def edit_distance(a, b):
    """Damerau-Levenshtein (optimal string alignment)."""
    a, b = a.lower(), b.lower()
    d = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        d[i][0] = i
    for j in range(len(b) + 1):
        d[0][j] = j
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            c = 0 if a[i - 1] == b[j - 1] else 1
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + c)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[-1][-1]


def typing_cost(typed, word):
    """Edit distance where the most common phone typos are cheaper: a missing or extra doubled letter
    ("lumesa" -> "lumessa") and two swapped neighbours ("kiora" -> "koira") cost 0.5 instead of 1."""
    a, b = typed.lower(), word.lower()
    d = [[0.0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        d[i][0] = float(i)
    for j in range(len(b) + 1):
        d[0][j] = float(j)
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            dele = 0.5 if (i > 1 and a[i - 1] == a[i - 2]) or (i < len(a) and a[i - 1] == a[i]) else 1.0
            ins = 0.5 if (j > 1 and b[j - 1] == b[j - 2]) or (j < len(b) and b[j - 1] == b[j]) else 1.0
            d[i][j] = min(d[i - 1][j] + dele, d[i][j - 1] + ins, d[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 0.5)
    return d[-1][-1]


class Hunspell:
    """One `hunspell -a` process. Thread-safe; restarts itself if the process dies."""

    def __init__(self, name):
        self.name, self.lock, self.proc, self.cache = name, threading.Lock(), None, {}

    def _start(self):
        path = os.path.join(DICT_DIR, self.name)
        self.proc = subprocess.Popen(["hunspell", "-a", "-i", "utf-8", "-d", path], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                                     bufsize=1)
        self.proc.stdout.readline()  # banner

    def check(self, word):
        """Returns (known, [suggestions])."""
        if word in self.cache:
            return self.cache[word]
        with self.lock:
            for attempt in (1, 2):
                try:
                    if self.proc is None or self.proc.poll() is not None:
                        self._start()
                    # "^" escapes the line so words starting with hunspell commands are checked as words
                    self.proc.stdin.write("^" + word + "\n")
                    self.proc.stdin.flush()
                    lines = []
                    while True:
                        line = self.proc.stdout.readline()
                        if line == "":
                            raise BrokenPipeError
                        if line == "\n":
                            break
                        lines.append(line.rstrip("\n"))
                    break
                except (BrokenPipeError, OSError):
                    self.proc = None
                    if attempt == 2:
                        return True, []  # fail open: never block a search because of the spell checker
        known, sugg = True, []
        for line in lines:
            if line[:1] == "&":
                known = False
                sugg = [s.strip() for s in line.split(":", 1)[1].split(",")]
            elif line[:1] == "#":
                known = False
        if len(self.cache) > 20000:
            self.cache.clear()
        self.cache[word] = (known, sugg)
        return known, sugg


class Voikko:
    def __init__(self):
        import libvoikko
        self.v, self.lock = libvoikko.Voikko("fi"), threading.Lock()

    def check(self, word):
        with self.lock:
            if self.v.spell(word):
                return True, []
            return False, list(self.v.suggest(word))[:8]


_dicts, _dlock = {}, threading.Lock()
_POOL = concurrent.futures.ThreadPoolExecutor(max_workers=16, thread_name_prefix="dict")


def warm_up(langs):
    """Start every dictionary process now, so the first search does not pay for it."""
    def start(lang, text):
        d = dictionary(lang, text)
        if d is not None:
            d.check("test")
    jobs = [(l, "") for l in list(langs) + ["en"]] + ([("sr", "ш")] if "sr" in langs else [])
    list(_POOL.map(lambda j: start(*j), jobs))


def available(name):
    if name == "voikko":
        try:
            import libvoikko  # noqa: F401
            return True
        except Exception:
            return False
    return os.path.exists(os.path.join(DICT_DIR, name + ".dic"))


def dictionary(lang, text=""):
    """Spell checker for a language (or 'en'), or None if no dictionary is installed."""
    name = "en_US" if lang == "en" else (LANGUAGES.get(lang, (None, None, None))[2])
    if lang == "sr" and CYRILLIC.search(text or ""):
        name = "sr_RS"
    if not name or not available(name):
        return None
    with _dlock:
        if name not in _dicts:
            _dicts[name] = Voikko() if name == "voikko" else Hunspell(name)
        return _dicts[name]


def is_protected(word):
    w = word.lower()
    return w in PROTECTED or strip_accents(w) in PROTECTED


NOUN_CAPS = {"de"}  # languages that capitalise every noun


def correct(text, lang, max_cost=None):
    """Returns (corrected_text, [(wrong, right), ...]). max_cost limits fixes to cheap typos (see typing_cost).
    Languages without a dictionary (Irish, Maltese, ...) only get cheap fixes towards English words
    ("laaptop" -> "laptop"), since photo queries are full of English loanwords."""
    d = dictionary(lang, text)
    en = dictionary("en")
    if d is None and en is None:
        return text, []
    fixes = []

    def fix(m):
        w = m.group(0)
        capital = w[0].isupper() and not text.istitle() and w != text.split()[0]
        if len(w) < 4 or is_protected(w) or (capital and lang not in NOUN_CAPS):
            return w  # short words, brands, Proper Names typed in the middle of a sentence
        known, sugg = d.check(w) if d is not None else (False, [])
        if known:
            return w
        en_known, en_sugg = en.check(w) if en is not None else (False, [])
        if en_known:
            return w  # English loanword ("laptop", "sushi")
        if d is None:
            sugg, cap = en_sugg, 0.5
        else:
            cap = max_cost
        if capital:  # German noun or a proper name: only the cheapest typos ("Stradn" -> "Strand")
            cap = 0.5 if cap is None else min(cap, 0.5)
        en_set = {x.lower() for x in en_sugg}
        limit = 1 if len(w) < 6 else 2
        cands = []
        for i, s in enumerate(sugg[:10]):
            if " " in s or ("-" in s and "-" not in w) or s.lower() == w.lower():
                continue
            dist = edit_distance(w, s)
            if dist > limit:
                continue
            cost = typing_cost(w, s) - (0.25 if d is not None and s.lower() in en_set else 0)  # loanword hint
            if cap is None or cost <= cap:
                cands.append((cost, dist, i, s))  # cheapest typo, then plain distance, then dictionary order
        if any(s.lower() == w.lower() for s in sugg) and (not cands or min(cands)[0] > 0.5):
            return w  # only the capitalisation differs (proper names typed in lower case)
        if not cands:
            return w
        s = min(cands)[3]
        s = s.lower() if w.islower() else s
        fixes.append((w, s))
        return s

    return WORD.sub(fix, text), fixes


GREEK = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]")
LATIN = re.compile(r"[a-zA-Z\u00c0-\u024f]")
SCRIPTS = {"ru": "cyrl", "uk": "cyrl", "be": "cyrl", "bg": "cyrl", "mk": "cyrl", "el": "grek", "sr": "cyrl latn"}


def scripts_of(text):
    return {n for n, r in (("cyrl", CYRILLIC), ("grek", GREEK), ("latn", LATIN)) if r.search(text)}


def mostly_english(text):
    """More than half of the longer words are English: then a remaining unknown word is likely a typo,
    not a word of a language we could not detect (which must not be "corrected" into English)."""
    if scripts_of(text) != {"latn"}:
        return False
    d = dictionary("en")
    words = [w for w in WORD.findall(text) if len(w) >= 3 and not is_protected(w)]
    if d is None or not words:
        return False
    return sum(1 for w in words if d.check(w)[0]) * 2 > len(words)


def detect(text, candidates, preferred=None):
    """Picks the language among `candidates` whose dictionary knows the most words of `text`.
    Used when the app language is English (or missing) but the query is typed in another language.
    Returns None when the evidence is weak or several languages tie; never overrides a clear English query."""
    tied = detect_tied(text, candidates, preferred)
    return tied[0] if len(tied) == 1 else None


def detect_tied(text, candidates, preferred=None):
    """Like detect(), but returns every language that ties for the best score ([] = no guess).
    The preferred language wins a tie on its own; otherwise the caller decides (see server.resolve_language)."""
    words = [w for w in WORD.findall(text) if len(w) >= 3 and not is_protected(w)]
    if not words:
        return []
    have = scripts_of(text)
    # a dictionary may list foreign words ("cows" in Ukrainian): only languages written in the query's script count
    candidates = [l for l in candidates if have & set(SCRIPTS.get(l, "latn").split())]
    def score(lang):
        d = dictionary(lang, text)
        return None if d is None else sum(1 for w in words if d.check(w)[0]) / len(words)

    en = score("en")
    if en == 1.0:
        return []  # every word is English: no other language can win (see the rule below)
    scores = {"en": en} if en is not None else {}
    # each dictionary is its own process: ask them all at once
    for lang, v in zip(candidates, _POOL.map(score, candidates)):
        if v is not None:
            scores[lang] = v
    if not scores:
        return []
    best = max(scores, key=lambda l: (scores[l], l == preferred))
    if best == "en" or scores[best] < 0.5 or scores[best] <= scores.get("en", 0):
        return []
    if best == preferred:
        return [best]
    # "Hund am Strand" is valid German, Swedish and Danish: a wrong guess is worse than none
    return [l for l in scores if l != "en" and scores[l] == scores[best]]
