"""Spell correction and dictionary-based language detection.

Hunspell runs as a long-lived `hunspell -a` pipe per dictionary (fast, no Python bindings needed).
Finnish uses Voikko when available. A word is only corrected when it is unknown in the query language,
unknown in English (loanwords like "laptop", "pizza"), not a protected brand/model, and the best suggestion
is within a small edit distance. Anything uncertain is left as typed.
"""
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


def correct(text, lang):
    """Returns (corrected_text, [(wrong, right), ...])."""
    d = dictionary(lang, text)
    if d is None:
        return text, []
    en = dictionary("en")
    fixes = []

    def fix(m):
        w = m.group(0)
        if len(w) < 4 or is_protected(w) or (w[0].isupper() and not text.istitle() and w != text.split()[0]):
            return w  # short words, brands, Proper Names typed in the middle of a sentence
        known, sugg = d.check(w)
        if known or not sugg:
            return w
        if en is not None and en.check(w)[0]:
            return w  # English loanword ("laptop", "sushi")
        limit = 1 if len(w) < 6 else 2
        for s in sugg[:5]:
            if " " in s or "-" in s and "-" not in w:
                continue
            if edit_distance(w, s) <= limit:
                s = s if not w.islower() else s.lower()
                fixes.append((w, s))
                return s
        return w

    return WORD.sub(fix, text), fixes


def detect(text, candidates, preferred=None):
    """Picks the language among `candidates` whose dictionary knows the most words of `text`.
    Used when the app language is English (or missing) but the query is typed in another language.
    Returns None when the evidence is weak; never overrides a clear English query."""
    words = [w for w in WORD.findall(text) if len(w) >= 3 and not is_protected(w)]
    if not words:
        return None
    scores = {}
    for lang in list(candidates) + ["en"]:
        d = dictionary(lang, text)
        if d is not None:
            scores[lang] = sum(1 for w in words if d.check(w)[0]) / len(words)
    if not scores:
        return None
    best = max(scores, key=lambda l: (scores[l], l == preferred))
    if best == "en" or scores[best] < 0.5 or scores[best] <= scores.get("en", 0):
        return None
    return best
