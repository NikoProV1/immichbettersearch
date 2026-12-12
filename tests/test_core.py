"""Unit tests that need no models, dictionaries or Immich (CI-safe)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from eurosearch import dates, places, spell  # noqa: E402
from eurosearch.languages import LANGUAGES, normalize  # noqa: E402
from eurosearch.translate import Models, content_words  # noqa: E402


class Languages(unittest.TestCase):
    def test_count_and_no_arabic(self):
        self.assertEqual(len(LANGUAGES), 36)  # translated; English and Luxembourgish pass through = 38
        self.assertNotIn("ar", LANGUAGES)

    def test_normalize(self):
        self.assertEqual(normalize("pt-BR"), "pt")
        self.assertEqual(normalize("nb_NO"), "no")
        self.assertEqual(normalize("nn"), "no")
        self.assertEqual(normalize("en-GB"), "en")
        self.assertIsNone(normalize("ar"))
        self.assertIsNone(normalize(""))


class Dates(unittest.TestCase):
    def p(self, s):
        return dates.parse(s, lambda prefix: prefix.split()[-1].lower() in spell.PROTECTED if prefix.split() else False)

    def test_season(self):
        self.assertEqual(self.p("dog in winter"), ("dog", set(), {12, 1, 2}))

    def test_season_adjective_is_kept(self):
        self.assertEqual(self.p("winter forest"), ("winter forest", set(), set()))
        self.assertEqual(self.p("summer cottage"), ("summer cottage", set(), set()))
        self.assertEqual(self.p("trees in autumn colours"), ("trees in autumn colours", set(), set()))
        self.assertEqual(self.p("dog in the snow in winter"), ("dog in the snow", set(), {12, 1, 2}))
        self.assertEqual(self.p("Dog in Paris for Winter"), ("Dog in Paris", set(), {12, 1, 2}))

    def test_month_and_year(self):
        self.assertEqual(self.p("beach in July 2023"), ("beach", {2023}, {7}))
        self.assertEqual(self.p("car in 2019"), ("car", {2019}, set()))

    def test_may_is_not_a_month_without_preposition(self):
        self.assertEqual(self.p("you may see a cat")[2], set())

    def test_car_model_number_is_not_a_year(self):
        self.assertEqual(self.p("peugeot 2008"), ("peugeot 2008", set(), set()))
        self.assertEqual(self.p("volvo 240")[1], set())

    def test_trailing_year(self):
        self.assertEqual(self.p("christmas tree 2021"), ("christmas tree", {2021}, set()))

    def test_range_wraps_winter(self):
        self.assertEqual(dates.time_range({2023}, {12, 1, 2}), ("2022-12-01T00:00:00.000Z", "2024-03-01T00:00:00.000Z"))
        self.assertEqual(dates.time_range({2023}, set()), ("2023-01-01T00:00:00.000Z", "2024-01-01T00:00:00.000Z"))


class Places(unittest.TestCase):
    names = {places.norm(n): (k, n) for k, n in [("city", "Paris"), ("city", "Nice"), ("country", "Italy"),
                                                  ("city", "Los Angeles"), ("city", "München")]}

    def test_city_after_preposition(self):
        self.assertEqual(places.extract("dog in Paris", self.names), ("dog", {"city": ["Paris"], "country": []}))

    def test_adjective_is_not_a_city(self):
        self.assertEqual(places.extract("a nice view", self.names), ("a nice view", None))

    def test_multiword_and_accents(self):
        self.assertEqual(places.extract("beach in los angeles", self.names)[1]["city"], ["Los Angeles"])
        self.assertEqual(places.extract("beer in Munchen", self.names)[1]["city"], ["München"])

    def test_country(self):
        self.assertEqual(places.extract("sauna in Italy", self.names), ("sauna", {"city": [], "country": ["Italy"]}))


class PlacesCache(unittest.TestCase):
    def test_each_user_has_own_key_whatever_the_header(self):
        k = places.cache_key
        self.assertNotEqual(k({"x-immich-user-token": "a"}), k({"x-immich-user-token": "b"}))
        self.assertNotEqual(k({"x-immich-session-token": "a"}), k({}))
        self.assertEqual(k({"Authorization": "Bearer a"}), k({"authorization": "Bearer a"}))
        self.assertEqual(k({"x-api-key": "a", "Accept": "x"}), k({"x-api-key": "a"}))
        self.assertNotIn("secret", k({"x-api-key": "secret"}))

    def test_expired_entries_are_dropped(self):
        import time
        saved = dict(places._cache)
        places._cache.clear()
        places._cache["old"] = (time.time() - places.TTL - 1, {})
        try:
            places.load("http://127.0.0.1:9", {"x-api-key": "k"})
            self.assertNotIn("old", places._cache)
            self.assertIn(places.cache_key({"x-api-key": "k"}), places._cache)
        finally:
            places._cache.clear()
            places._cache.update(saved)


class Spell(unittest.TestCase):
    def test_edit_distance(self):
        self.assertEqual(spell.edit_distance("kiora", "koira"), 1)  # transposition
        self.assertEqual(spell.edit_distance("lumesa", "lumessa"), 1)
        self.assertEqual(spell.edit_distance("abc", "xyz"), 3)

    def test_typing_cost_prefers_doubled_letters(self):
        self.assertLess(spell.typing_cost("lumesa", "lumessa"), spell.typing_cost("lumesa", "lumensa"))
        self.assertLess(spell.typing_cost("kiora", "koira"), spell.typing_cost("kiora", "kiosk"))

    def test_protected(self):
        self.assertTrue(spell.is_protected("Škoda"))
        self.assertTrue(spell.is_protected("porsche"))
        self.assertFalse(spell.is_protected("koira"))

    def test_no_dictionary_means_no_change(self):
        self.assertEqual(spell.correct("whatever text", "xx"), ("whatever text", []))


class FakeModels(Models):
    """Translation table instead of a model, to test the hallucination check."""
    table = {"luminen metsä": "Common fisheries policy", "luminen": "snowy", "metsä": "forest",
             "koira lumessa": "dog in the snow", "koira": "dog", "lumessa": "in the snow"}

    def raw(self, texts, lang):
        return [self.table[t] for t in texts]


class Translate(unittest.TestCase):
    def test_content_words(self):
        self.assertEqual(content_words("a dog in the snow"), {"dog", "snow"})

    def test_hallucination_falls_back_to_words(self):
        self.assertEqual(FakeModels(root="/nonexistent").translate("luminen metsä", "fi"), ("snowy forest", "words"))

    def test_good_translation_kept(self):
        self.assertEqual(FakeModels(root="/nonexistent").translate("koira lumessa", "fi"), ("dog in the snow", "model"))


class TranslateGuard(unittest.TestCase):
    def test_runaway(self):
        from eurosearch.translate import runaway
        self.assertFalse(runaway("a dog on the beach", 3))
        self.assertTrue(runaway("Federalhealth Garlic Amnesty Grooming Greatest slap irresponsible MG", 1))


class Scripts(unittest.TestCase):
    def test_scripts_of(self):
        self.assertEqual(spell.scripts_of("cows graing in a meadow"), {"latn"})
        self.assertEqual(spell.scripts_of("собака на пляжі"), {"cyrl"})
        self.assertEqual(spell.scripts_of("σκύλος"), {"grek"})

    def test_latin_query_never_detected_as_cyrillic(self):
        class AllWords:
            def check(self, w):
                return (True,)
        orig = spell.dictionary
        spell.dictionary = lambda lang, text: AllWords() if lang == "uk" else None
        try:
            self.assertIsNone(spell.detect("cows graing in a meadow", ["uk"]))
            self.assertEqual(spell.detect("собака на пляжі", ["uk"]), "uk")
        finally:
            spell.dictionary = orig


class ScandinavianTie(unittest.TestCase):
    """Swedish, Danish and Norwegian share most words: a tie is resolved only if all translations agree."""

    def setUp(self):
        from eurosearch import server
        self.server = server

        class Known:
            def check(self, w):
                return (w in {"hund", "på", "stranden", "katt"},)

        class M:
            out = {"sv": "Dog on the beach.", "da": "dog on the beach", "no": "Dog on the beach"}

            def available(self, lang):
                return lang in ("sv", "da", "no")

            def translate(self, text, lang):
                return (self.out[lang] if text == "hund på stranden" else lang + " cat"), "model"
        self.saved = (spell.dictionary, server.MODELS, server.ENABLED, server.DELEGATE, server.DEFAULT_LANGUAGE)
        spell.dictionary = lambda lang, text=None: Known() if lang in ("sv", "da", "no") else None
        server.MODELS, server.ENABLED, server.DELEGATE, server.DEFAULT_LANGUAGE = M(), ["sv", "da", "no"], {}, None

    def tearDown(self):
        spell.dictionary, s = self.saved[0], self.server
        s.MODELS, s.ENABLED, s.DELEGATE, s.DEFAULT_LANGUAGE = self.saved[1:]

    def test_agreeing_translations_pick_a_language(self):
        self.assertEqual(spell.detect("hund på stranden", ["sv", "da", "no"]), None)
        self.assertIn(self.server.resolve_language("hund på stranden", "en"), ("sv", "da", "no"))

    def test_disagreeing_translations_stay_undetected(self):
        self.assertIsNone(self.server.resolve_language("hund katt", "en"))

    def test_delegated_language_in_tie_is_not_guessed(self):
        self.server.DELEGATE = {"no": "http://x"}
        self.assertIsNone(self.server.resolve_language("hund på stranden", "en"))


class EnglishTypos(unittest.TestCase):
    def test_cheap_typos_only(self):
        self.assertEqual(spell.typing_cost("motorrcycle", "motorcycle"), 0.5)
        self.assertEqual(spell.typing_cost("Hund", "Hind"), 1.0)


class GermanNouns(unittest.TestCase):
    """German capitalises every noun: a capitalised word mid-sentence may be a typo, not a name."""

    def test_only_cheap_typos_in_capitalised_words(self):
        class D:
            known = {"Hund", "am", "Strand", "mit"}
            sugg = {"Stradn": ["Strand"], "Kati": ["Kate", "Kat"]}

            def check(self, w):
                return (w in self.known, self.sugg.get(w, []))
        orig = spell.dictionary
        spell.dictionary = lambda lang, text=None: D() if lang == "de" else None
        try:
            self.assertEqual(spell.correct("Hund am Stradn", "de"), ("Hund am Strand", [("Stradn", "Strand")]))
            self.assertEqual(spell.correct("Hund mit Kati", "de"), ("Hund mit Kati", []))  # a name stays
            self.assertEqual(spell.correct("dog with Stradn", "fi")[1], [])  # other languages: names are protected
        finally:
            spell.dictionary = orig


class Passthrough(unittest.TestCase):
    def test_plain_english(self):
        from eurosearch.server import plain_english
        self.assertTrue(plain_english(None))
        self.assertTrue(plain_english("en-GB"))
        self.assertFalse(plain_english("lb"))
        self.assertFalse(plain_english("ja"))

    def test_untranslated_language_keeps_its_code(self):
        from eurosearch import server
        p = server.make_plan("e Glas kaalt Béier", "lb")
        self.assertEqual((p.lang, p.passthrough, p.english, p.fixes), (None, "lb", "e Glas kaalt Béier", []))


class FakeImmich:
    """Minimal Immich: smart search returns photos named after the query words; records every request."""

    def __init__(self):
        import http.server
        import json
        import threading
        self.requests = []
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
                outer.requests.append((self.path, body, self.headers.get("x-api-key")))
                if outer.fail:
                    self.send_response(500)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                q = str(body.get("query", "")).lower()
                items = [{"id": f"{q}-{i}"} for i in range(5)]
                out = json.dumps({"assets": {"items": items, "total": 5, "count": 5, "nextPage": None}}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                self.wfile.write(out)

        self.fail = False
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"


class Proxy(unittest.TestCase):
    """The HTTP proxy end to end, with a fake Immich and a fake translation model."""

    @classmethod
    def setUpClass(cls):
        import http.server
        import threading
        from eurosearch import server

        class M:
            def available(self, lang):
                return lang == "es"

            def translate(self, text, lang):
                return {"faro": "Headlight", "perro en la playa": "dog on the beach"}.get(text, text), "model"

            def alternatives(self, text, lang):
                return ["Lighthouse"] if text == "faro" else []

        cls.server = server
        cls.saved = (server.IMMICH, server.MODELS, server.USE_PLACES, server.USE_SPELL, server.FUSE_WEIGHT, server.ALT_WEIGHT)
        cls.immich = FakeImmich()
        server.IMMICH, server.MODELS, server.USE_PLACES, server.USE_SPELL = cls.immich.url, M(), False, False
        server.FUSE_WEIGHT, server.ALT_WEIGHT = 0.5, 0.5
        cls.proxy = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=cls.proxy.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.proxy.shutdown()
        cls.immich.server.shutdown()
        s = cls.server
        s.IMMICH, s.MODELS, s.USE_PLACES, s.USE_SPELL, s.FUSE_WEIGHT, s.ALT_WEIGHT = cls.saved

    def search(self, body):
        import json
        import urllib.request
        self.immich.requests.clear()
        r = urllib.request.Request(f"http://127.0.0.1:{self.proxy.server_port}/api/search/smart",
                                   data=json.dumps(body).encode(), method="POST",
                                   headers={"Content-Type": "application/json", "x-api-key": "k1"})
        with urllib.request.urlopen(r, timeout=10) as resp:
            return resp.status, json.loads(resp.read())

    def test_translated_and_fused(self):
        st, out = self.search({"query": "perro en la playa", "language": "es", "size": 4})
        sent = [(b["query"], b["language"]) for _, b, _ in self.immich.requests]
        self.assertEqual(sent, [("dog on the beach", "en"), ("perro en la playa", "es")])
        self.assertTrue(all(k == "k1" for _, _, k in self.immich.requests))  # the user's own credentials
        ids = [a["id"] for a in out["assets"]["items"]]
        self.assertEqual(len(ids), 4)
        self.assertEqual(ids[0], "dog on the beach-0")  # the English search has the highest weight

    def test_alternative_translations_are_searched(self):
        st, out = self.search({"query": "faro", "language": "es", "size": 10})
        sent = {b["query"] for _, b, _ in self.immich.requests}
        self.assertEqual(sent, {"Headlight", "Lighthouse", "faro"})
        ids = [a["id"] for a in out["assets"]["items"]]
        self.assertEqual(ids[:5], [f"headlight-{i}" for i in range(5)])  # main translation first (weight 1)
        self.assertEqual(ids[5], "lighthouse-0")  # then the alternative, ahead of the untranslated word

    def test_english_passes_straight_through(self):
        st, out = self.search({"query": "red car", "language": "en"})
        self.assertEqual([(b["query"], b["language"]) for _, b, _ in self.immich.requests], [("red car", "en")])

    def test_image_search_untouched(self):
        st, out = self.search({"queryAssetId": "abc"})
        self.assertEqual(self.immich.requests[0][1], {"queryAssetId": "abc"})

    def test_error_from_immich_is_returned(self):
        import urllib.error
        self.immich.fail = True
        try:
            with self.assertRaises(urllib.error.HTTPError) as e:
                self.search({"query": "perro en la playa", "language": "es"})
            self.assertEqual(e.exception.code, 500)
        finally:
            self.immich.fail = False

    def test_delegated_language_goes_unchanged_to_other_proxy(self):
        other = FakeImmich()
        self.server.DELEGATE = {"fi": other.url}
        try:
            self.search({"query": "koira rannalla", "language": "fi", "size": 3})
            self.assertEqual(self.immich.requests, [])
            self.assertEqual(other.requests[0][1], {"query": "koira rannalla", "language": "fi", "size": 3})
            self.assertEqual(other.requests[0][2], "k1")
            self.search({"query": "perro en la playa", "language": "es"})  # other languages: not delegated
            self.assertEqual(len(other.requests), 1)
        finally:
            self.server.DELEGATE = {}
            other.server.shutdown()

    def test_delegate_down_falls_back_to_immich(self):
        self.server.DELEGATE = {"fi": "http://127.0.0.1:9"}
        try:
            st, out = self.search({"query": "koira rannalla", "language": "fi"})
        finally:
            self.server.DELEGATE = {}
        self.assertEqual(st, 200)
        self.assertEqual([b["query"] for _, b, _ in self.immich.requests], ["koira rannalla"])

    def test_internal_error_falls_back_to_original_request(self):
        orig = self.server.MODELS.translate
        self.server.MODELS.translate = lambda *a: 1 / 0
        try:
            st, out = self.search({"query": "perro en la playa", "language": "es"})
        finally:
            self.server.MODELS.translate = orig
        self.assertEqual(st, 200)
        self.assertEqual([b["query"] for _, b, _ in self.immich.requests], ["perro en la playa"])

    def test_health(self):
        import urllib.request
        for path in ("/health", "/api/server/ping"):
            with urllib.request.urlopen(f"http://127.0.0.1:{self.proxy.server_port}{path}", timeout=5) as r:
                self.assertEqual((r.status, r.read()), (200, b'{"res":"pong"}'))

    def test_error_closes_connection(self):
        import http.client
        c = http.client.HTTPConnection("127.0.0.1", self.proxy.server_port, timeout=5)
        c.request("POST", "/api/other", body=b"x" * 100)
        r = c.getresponse()
        r.read()
        self.assertEqual((r.status, r.getheader("Connection")), (404, "close"))
        c.close()


if __name__ == "__main__":
    unittest.main()
