"""immich-eurosearch: multilingual smart search proxy for Immich.

Sits in front of POST /api/search/smart only (everything else goes straight to Immich via your reverse
proxy). For each query it:
  1. picks the language (app language, or dictionary detection when the app is in English),
  2. fixes typos with Hunspell/Voikko,
  3. translates to English with a local OPUS-MT model (hallucination check included),
  4. turns time expressions and place names into Immich filters,
  5. searches with the English text and, for multilingual CLIP models, also with the original text,
     and merges the two rankings (reciprocal rank fusion).
If anything fails, the original request goes to Immich unchanged.
"""
import dataclasses
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import dates, places, spell
from .languages import LANGUAGES, normalize
from .translate import Models

IMMICH = os.environ.get("IMMICH_URL", "http://immich-server:2283").rstrip("/")
PORT = int(os.environ.get("PORT", "3011"))
LISTEN = os.environ.get("LISTEN", "0.0.0.0")
DEFAULT_LANGUAGE = normalize(os.environ.get("DEFAULT_LANGUAGE", "")) or None
FUSE_WEIGHT = float(os.environ.get("FUSE_WEIGHT", "0.5"))  # tuned on the dev set (SigLIP2)
ALT_WEIGHT = float(os.environ.get("ALT_WEIGHT", "0.5"))   # other translations of 1-2 word queries
ALT_MAX_WORDS = int(os.environ.get("ALT_MAX_WORDS", "2"))
FUSE_SINGLE = os.environ.get("FUSE_SINGLE", "1") != "0"  # also search the untranslated text of one-word queries
USE_SPELL = os.environ.get("SPELL", "1") != "0"
USE_PLACES = os.environ.get("PLACES", "1") != "0"
USE_DETECT = os.environ.get("DETECT", "1") != "0"
# When detection ties between languages (Swedish / Danish / Norwegian), up to this many are translated and
# the query is used if they all agree (0 = off)
MAX_TIED = int(os.environ.get("MAX_TIED", "3"))
RRF_K = 60
# Languages handed to another search proxy unchanged, e.g. "fi=http://127.0.0.1:2295"
DELEGATE = {normalize(k): v.strip().rstrip("/") for k, _, v in
            (x.partition("=") for x in os.environ.get("DELEGATE", "").split(",") if "=" in x) if normalize(k)}
AUTH = places.AUTH

MODELS = Models()
_enabled = os.environ.get("LANGUAGES", "").replace(" ", "")
ENABLED = [l for l in (_enabled.split(",") if _enabled else LANGUAGES) if l in LANGUAGES]
BRANDS = spell.PROTECTED
QUOTED = re.compile(r'^\s*["“”„«](.+?)["“”»]\s*$')


@dataclasses.dataclass
class Plan:
    query: str
    lang: str = None            # language of the query (None = English / unknown)
    native: str = ""            # corrected text in the query language, places removed
    english: str = ""           # text sent to the CLIP model
    fixes: list = dataclasses.field(default_factory=list)
    how: str = ""
    years: set = dataclasses.field(default_factory=set)
    months: set = dataclasses.field(default_factory=set)
    place: dict = None
    ocr: str = None
    alts: list = dataclasses.field(default_factory=list)  # other likely translations (short queries)
    passthrough: str = None     # untranslated language (e.g. Luxembourgish, Japanese): Immich gets it as sent
    delegate: str = None        # URL of another search proxy that gets the request unchanged (DELEGATE)


def after_brand(prefix):
    w = prefix.split()
    return bool(w) and w[-1].lower().strip(",") in BRANDS


def resolve_language(query, requested):
    lang = normalize(requested) or DEFAULT_LANGUAGE
    if lang in DELEGATE or (lang in ENABLED and MODELS.available(lang)):
        return lang
    if USE_DETECT and plain_english(requested):  # app in English but the user typed in another language
        cands = [l for l in ENABLED if MODELS.available(l) and l not in DELEGATE] + list(DELEGATE)
        tied = spell.detect_tied(query, cands, preferred=DEFAULT_LANGUAGE)
        if len(tied) == 1:
            return tied[0]
        if 1 < len(tied) <= MAX_TIED and not set(tied) & set(DELEGATE) and agree(query, tied):
            return tied[0]  # "hund på stranden": Swedish, Danish and Norwegian all say "dog on the beach"
    return None


def agree(query, langs):
    """True when every tied language translates the query the same way, so the choice does not matter."""
    seen = set()
    for lang in langs:
        try:
            english, how = MODELS.translate(query, lang)
        except Exception:
            return False
        if how != "model":
            return False
        seen.add(re.sub(r"[^\w ]+", "", english.lower()).strip())
        if len(seen) > 1:
            return False
    return True


def plain_english(requested):
    return normalize(requested) in (None, "en") and (not requested or str(requested).lower().startswith("en"))


def make_plan(query, requested_lang, place_names=None):
    p = Plan(query=query)
    m = QUOTED.match(query)
    if m:
        p.ocr = m.group(1).strip()
    p.lang = resolve_language(query, requested_lang)
    if p.lang in DELEGATE:
        p.delegate = DELEGATE[p.lang]
        return p
    text = query.strip()
    if p.lang:
        if USE_SPELL:
            text, p.fixes = spell.correct(text, p.lang)
        p.native = text
        p.english, p.how = MODELS.translate(text, p.lang)
        if ALT_WEIGHT > 0 and p.how == "model" and len(text.split()) <= ALT_MAX_WORDS:
            p.alts = [a for a in MODELS.alternatives(text, p.lang) if a.lower() != p.english.lower()]
    else:
        p.passthrough = requested_lang if not plain_english(requested_lang) else None
        if USE_SPELL and not p.passthrough and spell.scripts_of(text) == {"latn"}:  # English typos hurt CLIP just as much
            # an undetected other language ("Hund am Strand") must not be "corrected" into English words,
            # so unless the query is clearly English only a doubled letter or swapped neighbours is fixed
            text, p.fixes = spell.correct(text, "en", None if spell.mostly_english(text) else 0.5)
        p.native, p.english, p.how = text, text, "none"
    p.english, p.years, p.months = dates.parse(p.english, after_brand)
    if USE_PLACES and place_names:
        p.english, p.place = places.extract(p.english, place_names)
    # Note: when dates or places became filters, the native text still contains them, so the
    # native-language search (fusion) is skipped for those queries (see Handler.answer).
    if not p.english.strip():
        p.english = "a photo"
    return p


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def handle(self):
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError):
            pass

    def auth_headers(self):
        return {k: v for k, v in self.headers.items() if k.lower() in AUTH}

    def upstream(self, path, body, base=None):
        h = {k: v for k, v in self.headers.items()
             if k.lower() not in ("host", "content-length", "connection", "accept-encoding", "transfer-encoding")}
        h["Content-Length"] = str(len(body))
        h["Content-Type"] = "application/json"
        try:
            r = urllib.request.urlopen(urllib.request.Request((base or IMMICH) + path, data=body, headers=h, method="POST"), timeout=120)
            return r.status, r.read(), dict(r.headers)
        except urllib.error.HTTPError as e:
            return e.code, e.read(), dict(e.headers)

    def send(self, status, body, headers=None):
        self.send_response(status)
        for k, v in (headers or {"Content-Type": "application/json; charset=utf-8"}).items():
            if k.lower() not in ("content-length", "connection", "transfer-encoding", "keep-alive", "content-encoding"):
                self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        if self.close_connection:
            self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def error(self, status, msg):
        self.close_connection = True  # the request body may be unread: never reuse this connection
        self.send(status, json.dumps({"message": f"eurosearch: {msg}"}).encode())

    def search(self, data):
        st, body, h = self.upstream("/api/search/smart", json.dumps(data).encode())
        return st, (json.loads(body) if st == 200 else body), h

    def do_GET(self):
        # Same path as Immich's own ping, so one health check in Caddy works for both upstreams
        if self.path.split("?")[0] in ("/api/server/ping", "/health"):
            return self.send(200, b'{"res":"pong"}')
        self.error(404, "only POST /api/search/smart is handled here")

    def do_POST(self):
        if self.path.split("?")[0] != "/api/search/smart":
            return self.error(404, "only POST /api/search/smart is handled here")
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self.error(400, "bad Content-Length")
        if n < 0 or n > 65536:
            return self.error(413, "request too large")
        raw = self.rfile.read(n) if n else b""
        t0 = time.time()
        try:
            data = json.loads(raw)
            q = data.get("query")
            if not isinstance(q, str) or not q.strip():
                raise ValueError("no text query")
        except Exception:
            st, body, h = self.upstream(self.path, raw)  # image search, malformed body, ...: pass through
            return self.send(st, body, h)
        try:
            names = places.load(IMMICH, self.auth_headers()) if USE_PLACES else None
            plan = make_plan(q, data.get("language"), names)
            if plan.delegate:  # if that proxy is down, the except below sends the request to Immich
                st, body, h = self.upstream(self.path, raw, plan.delegate)
                print(f"[{plan.lang}] {q!r} -> {plan.delegate} ({st}, {time.time() - t0:.2f}s)", flush=True)
                return self.send(st, body, h)
            if plan.ocr and self.ocr_search(data, plan.ocr):
                print(f"{q!r} -> OCR {plan.ocr!r} ({time.time() - t0:.2f}s)", flush=True)
                return
            self.answer(data, plan, t0)
        except Exception as e:  # never break search: fall back to the untouched request
            print(f"error for {q!r}: {e!r}; passing through", file=sys.stderr, flush=True)
            st, body, h = self.upstream(self.path, raw)
            self.send(st, body, h)

    def ocr_search(self, data, text):
        md = {k: v for k, v in data.items() if k not in ("query", "language", "queryAssetId")}
        md["ocr"] = text
        st, body, h = self.upstream("/api/search/metadata", json.dumps(md).encode())
        try:
            if st == 200 and json.loads(body)["assets"]["items"]:
                self.send(st, body, h)
                return True
        except Exception:
            pass
        return False

    def answer(self, data, plan, t0):
        page = max(1, int(data.get("page") or 1))
        size = max(1, int(data.get("size") or 100))
        base = dict(data)
        if plan.place:
            if plan.place["city"]:
                base["city"] = plan.place["city"][0]
            elif plan.place["country"]:
                base["country"] = plan.place["country"][0]
        after, before = dates.time_range(plan.years, plan.months)
        if after and not (data.get("takenAfter") or data.get("takenBefore")):
            base["takenAfter"], base["takenBefore"] = after, before
        fuse = (FUSE_WEIGHT > 0 and plan.lang and plan.native and plan.how != "none"
                and (FUSE_SINGLE or len(plan.native.split()) > 1)
                and plan.native.lower() != plan.english.lower() and not (plan.years or plan.months or plan.place))
        need = 1000 if plan.months else min(1000, page * size)
        lang = plan.passthrough or "en"  # a language we do not translate keeps its code (multilingual models use it)
        alts = plan.alts if not (plan.years or plan.months or plan.place) else []
        queries = [(dict(base, query=plan.english, language=lang, page=1, size=need), 1.0)]
        queries += [(dict(base, query=a, language="en", page=1, size=need), ALT_WEIGHT) for a in alts]
        if fuse:
            queries.append((dict(base, query=plan.native, language=plan.lang, page=1, size=need), FUSE_WEIGHT))
        if not plan.months and len(queries) == 1:  # simple case: let Immich page itself
            st, body, h = self.upstream("/api/search/smart", json.dumps(dict(base, query=plan.english, language=lang)).encode())
            self.send(st, body, h)
            return self.log(plan, st, t0)
        results = []
        for qd, _ in queries:
            st, v, h = self.search(qd)
            if st != 200:
                self.send(st, v if isinstance(v, bytes) else json.dumps(v).encode(), h)
                return self.log(plan, st, t0)
            results.append(v)
        score, items = {}, {}
        for (_, w), v in zip(queries, results):
            for rank, a in enumerate(v["assets"]["items"]):
                score[a["id"]] = score.get(a["id"], 0) + w / (RRF_K + rank)
                items.setdefault(a["id"], a)
        order = sorted(score, key=score.get, reverse=True)
        if plan.months:
            order = [i for i in order if int((items[i].get("localDateTime") or items[i].get("fileCreatedAt") or "0000-00")[5:7] or 0) in plan.months]
        part = [items[i] for i in order[(page - 1) * size: page * size]]
        v = results[0]
        v["assets"].update(items=part, count=len(part), total=len(part),
                           nextPage=str(page + 1) if len(order) > page * size and need < 1000 else None)
        self.send(200, json.dumps(v).encode())
        self.log(plan, 200, t0, fused=fuse)

    def log(self, plan, status, t0, fused=False):
        extra = []
        if plan.fixes:
            extra.append("typos " + ", ".join(f"{a}->{b}" for a, b in plan.fixes))
        if plan.years or plan.months:
            extra.append(f"years={sorted(plan.years)} months={sorted(plan.months)}")
        if plan.place:
            extra.append(f"place={plan.place}")
        if plan.alts:
            extra.append("alts " + " | ".join(plan.alts))
        if fused:
            extra.append(f"+ {plan.native!r} [{plan.lang}]")
        if plan.how == "words":
            extra.append("word-by-word (suspicious MT)")
        print(f"[{plan.lang or 'en'}] {plan.query!r} -> {plan.english!r} {' '.join(extra)} ({status}, {time.time() - t0:.2f}s)", flush=True)


def warm_up():
    for lang in ENABLED[:3]:
        try:
            if MODELS.available(lang):
                MODELS.raw(["test"], lang)
        except Exception:
            pass


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--try":  # python -m eurosearch.server --try fi "koira lumessa"
        lang = sys.argv[2]
        for q in sys.argv[3:]:
            p = make_plan(q, lang)
            print(f"{q!r} -> {p.english!r} lang={p.lang} fixes={p.fixes} years={sorted(p.years)} months={sorted(p.months)} how={p.how} alts={p.alts}")
        return
    langs = [l for l in ENABLED if MODELS.available(l)]
    missing = [l for l in ENABLED if not MODELS.available(l)]
    print(f"eurosearch on {LISTEN}:{PORT} -> {IMMICH}; languages: {','.join(langs)}"
          + (f"; no model for: {','.join(missing)}" if missing else ""), flush=True)
    if USE_DETECT or USE_SPELL:  # before listening: the first search must not wait for 38 dictionaries
        t = time.time()
        spell.warm_up(langs)
        print(f"dictionaries ready in {time.time() - t:.1f}s", flush=True)
    threading.Thread(target=warm_up, daemon=True).start()
    ThreadingHTTPServer((LISTEN, PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
