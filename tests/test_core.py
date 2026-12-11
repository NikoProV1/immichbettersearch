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


if __name__ == "__main__":
    unittest.main()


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


class EnglishTypos(unittest.TestCase):
    def test_cheap_typos_only(self):
        self.assertEqual(spell.typing_cost("motorrcycle", "motorcycle"), 0.5)
        self.assertEqual(spell.typing_cost("Hund", "Hind"), 1.0)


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

