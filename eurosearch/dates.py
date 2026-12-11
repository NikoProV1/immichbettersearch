"""Date expressions in the English translation -> filters ("in winter", "in May 2023", "in 2019").

Working on the English side makes this language-independent: "talvella", "im Winter", "en hiver" and
"зимой" all become "in winter". Only time expressions are matched; adjectives ("winter forest",
"summer dress") stay in the query because they describe the picture.
"""
import re

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december"]
SEASONS = {"winter": {12, 1, 2}, "spring": {3, 4, 5}, "summer": {6, 7, 8}, "autumn": {9, 10, 11}, "fall": {9, 10, 11}}
PREP = r"(?:in|during|from|on|at|of)"
M = "|".join(MONTHS)
S = "|".join(SEASONS)
YEAR = r"(?:19[5-9]\d|20[0-4]\d)"

RE_MONTH_YEAR = re.compile(rf"\b(?:{PREP}\s+)?({M})(?:\s+of)?\s+({YEAR})\b", re.I)
RE_MONTH = re.compile(rf"\b{PREP}\s+(?:the\s+month\s+of\s+)?({M})\b", re.I)
RE_SEASON_YEAR = re.compile(rf"\b(?:{PREP}\s+)?(?:the\s+)?({S})(?:time)?\s+(?:of\s+)?({YEAR})\b", re.I)
# "in winter" only when nothing descriptive follows: "trees in autumn colours" is not a date
RE_SEASON = re.compile(rf"\b(?:{PREP}|for)\s+(?:the\s+)?({S})(?:time)?\b(?=\s*$|\s*[,;]|\s+(?:and|or|with|at|in|on|near)\b)", re.I)
RE_YEAR = re.compile(rf"\b{PREP}\s+(?:the\s+year\s+)?({YEAR})\b", re.I)
RE_YEAR_END = re.compile(rf"(?:^|\s)({YEAR})\s*$")
RE_CHRISTMAS = re.compile(r"\b(?:at|on|during|over)\s+christmas\b", re.I)


def parse(text, after_brand=lambda t: False):
    """Returns (text_without_dates, years:set, months:set).
    `after_brand(prefix)` tells whether a bare trailing number follows a brand ("Peugeot 2008")."""
    years, months = set(), set()

    def take(rx, fn):
        nonlocal text
        m = rx.search(text)
        while m:
            fn(m)
            text = (text[:m.start()] + " " + text[m.end():]).strip()
            m = rx.search(text)

    take(RE_MONTH_YEAR, lambda m: (months.add(MONTHS.index(m.group(1).lower()) + 1), years.add(int(m.group(2)))))
    take(RE_SEASON_YEAR, lambda m: (months.update(SEASONS[m.group(1).lower()]), years.add(int(m.group(2)))))
    take(RE_MONTH, lambda m: months.add(MONTHS.index(m.group(1).lower()) + 1))
    take(RE_SEASON, lambda m: months.update(SEASONS[m.group(1).lower()]))
    take(RE_CHRISTMAS, lambda m: months.add(12))
    take(RE_YEAR, lambda m: years.add(int(m.group(1))))
    m = RE_YEAR_END.search(text)
    if m and not after_brand(text[:m.start()]):
        years.add(int(m.group(1)))
        text = text[:m.start()].strip()
    text = re.sub(r"\s+", " ", text).strip(" ,")
    return text, years, months


def time_range(years, months):
    """(takenAfter, takenBefore) ISO strings for the years; winter spans the new year."""
    if not years:
        return None, None
    wraps = 12 in months and 1 in months
    start = f"{min(years) - (1 if wraps else 0)}-{'12' if wraps else '01'}-01T00:00:00.000Z"
    end = f"{max(years) + 1}-{'03' if wraps else '01'}-01T00:00:00.000Z"
    return start, end
