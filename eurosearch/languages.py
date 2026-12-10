"""Supported languages: translation model (OPUS-MT, X -> English) and spell-check dictionary per language.

Models are converted to CTranslate2 int8 by tools/build_models.py. Several languages share one
multi-source model (e.g. Croatian, Serbian, Bosnian and Slovene use the South Slavic model).
"""

# code: (English name, Hugging Face model, Hunspell dictionary or None)
LANGUAGES = {
    "fi": ("Finnish", "Helsinki-NLP/opus-mt-tc-big-fi-en", "voikko"),
    "sv": ("Swedish", "Helsinki-NLP/opus-mt-sv-en", "sv_SE"),
    "da": ("Danish", "Helsinki-NLP/opus-mt-da-en", "da_DK"),
    "no": ("Norwegian", "Helsinki-NLP/opus-mt-tc-big-gmq-en", "nb_NO"),
    "is": ("Icelandic", "Helsinki-NLP/opus-mt-is-en", "is_IS"),
    "de": ("German", "Helsinki-NLP/opus-mt-de-en", "de_DE"),
    "nl": ("Dutch", "Helsinki-NLP/opus-mt-nl-en", "nl"),
    "lb": ("Luxembourgish", "Helsinki-NLP/opus-mt-gmw-en", None),
    "fr": ("French", "Helsinki-NLP/opus-mt-tc-big-fr-en", "fr_FR"),
    "es": ("Spanish", "Helsinki-NLP/opus-mt-es-en", "es_ES"),
    "pt": ("Portuguese", "Helsinki-NLP/opus-mt-roa-en", "pt_PT"),
    "it": ("Italian", "Helsinki-NLP/opus-mt-tc-big-it-en", "it_IT"),
    "ro": ("Romanian", "Helsinki-NLP/opus-mt-roa-en", "ro_RO"),
    "ca": ("Catalan", "Helsinki-NLP/opus-mt-ca-en", "ca"),
    "gl": ("Galician", "Helsinki-NLP/opus-mt-gl-en", "gl_ES"),
    "eu": ("Basque", "Helsinki-NLP/opus-mt-eu-en", "eu"),
    "ga": ("Irish", "Helsinki-NLP/opus-mt-ga-en", None),
    "mt": ("Maltese", "Helsinki-NLP/opus-mt-mt-en", None),
    "et": ("Estonian", "Helsinki-NLP/opus-mt-tc-big-et-en", "et_EE"),
    "lv": ("Latvian", "Helsinki-NLP/opus-mt-tc-big-lv-en", "lv_LV"),
    "lt": ("Lithuanian", "Helsinki-NLP/opus-mt-tc-big-lt-en", "lt_LT"),
    "pl": ("Polish", "Helsinki-NLP/opus-mt-pl-en", "pl_PL"),
    "cs": ("Czech", "Helsinki-NLP/opus-mt-cs-en", "cs_CZ"),
    "sk": ("Slovak", "Helsinki-NLP/opus-mt-sk-en", "sk_SK"),
    "hu": ("Hungarian", "Helsinki-NLP/opus-mt-tc-big-hu-en", "hu_HU"),
    "sl": ("Slovene", "Helsinki-NLP/opus-mt-tc-big-zls-en", "sl_SI"),
    "hr": ("Croatian", "Helsinki-NLP/opus-mt-tc-big-zls-en", "hr_HR"),
    "bs": ("Bosnian", "Helsinki-NLP/opus-mt-tc-big-zls-en", "bs_BA"),
    "sr": ("Serbian", "Helsinki-NLP/opus-mt-tc-big-zls-en", "sr_Latn_RS"),
    "mk": ("Macedonian", "Helsinki-NLP/opus-mt-mk-en", None),
    "bg": ("Bulgarian", "Helsinki-NLP/opus-mt-tc-big-bg-en", "bg_BG"),
    "sq": ("Albanian", "Helsinki-NLP/opus-mt-sq-en", None),
    "el": ("Greek", "Helsinki-NLP/opus-mt-tc-big-el-en", "el_GR"),
    "uk": ("Ukrainian", "Helsinki-NLP/opus-mt-uk-en", "uk_UA"),
    "be": ("Belarusian", "Helsinki-NLP/opus-mt-tc-big-zle-en", "be_BY"),
    "ru": ("Russian", "Helsinki-NLP/opus-mt-ru-en", "ru_RU"),
    "tr": ("Turkish", "Helsinki-NLP/opus-mt-tc-big-tr-en", "tr_TR"),
}

# Locale codes Immich and browsers send that map onto a supported language.
ALIASES = {"nb": "no", "nn": "no", "sh": "sr", "sr-latn": "sr", "sr-cyrl": "sr", "pt-br": "pt", "pt-pt": "pt",
           "zh": None, "en-us": "en", "en-gb": "en"}


def normalize(code):
    """'pt-BR' -> 'pt', 'nb_NO' -> 'no', unknown -> None. English returns 'en'."""
    if not code:
        return None
    c = str(code).strip().lower().replace("_", "-")
    if c in ALIASES:
        return ALIASES[c]
    base = c.split("-")[0]
    base = ALIASES.get(base, base)
    if base == "en":
        return "en"
    return base if base in LANGUAGES else None


def model_dir_name(model_id):
    return model_id.split("/")[-1]
