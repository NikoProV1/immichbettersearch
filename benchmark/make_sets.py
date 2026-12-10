#!/usr/bin/env python3
"""Builds benchmark/queries/{dev,validation}.json from master.json + translations.json.

Typo variants are generated deterministically (md5 of language+item), so anyone gets the same set:
one word of 5+ letters gets one edit (swap two neighbouring letters, drop a letter, or double a letter).
validation: per language 16 basic + 10 phrase + 3 model + 10 typo = 39 queries
dev:        per language  8 basic +  4 phrase + 4 typo = 16 queries
"""
import hashlib
import json
import os
import re
import sys

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "queries")
WORD = re.compile(r"[^\W\d_]{5,}")


def h(*parts):
    return int(hashlib.md5("|".join(parts).encode()).hexdigest(), 16)


def typo(text, seed):
    words = list(WORD.finditer(text))
    if not words:
        return None
    m = max(words, key=lambda w: (len(w.group(0)), -w.start()))  # longest word
    w = m.group(0)
    op = seed % 3
    i = 1 + (seed // 3) % (len(w) - 2)  # never the first letter
    if op == 0:
        new = w[:i] + w[i + 1] + w[i] + w[i + 2:] if w[i] != w[i + 1] else w[:i] + w[i + 1:]
    elif op == 1:
        new = w[:i] + w[i + 1:]
    else:
        new = w[:i] + w[i] + w[i:]
    return text[:m.start()] + new + text[m.end():]


def main():
    master = json.load(open(os.path.join(D, "master.json")))["items"]
    tr = {k: v for k, v in json.load(open(os.path.join(D, "translations.json"))).items() if k != "about"}
    bad = {l: len(v) for l, v in tr.items() if len(v) != len(master)}
    if bad:
        sys.exit(f"wrong number of queries: {bad} (expected {len(master)})")
    sets = {"dev": [], "validation": []}
    for lang, qs in tr.items():
        items = [dict(it, query=q) for it, q in zip(master, qs)]
        for split, src_split, n_typos in (("validation", "val", 10), ("dev", "dev", 4)):
            mine = [it for it in items if it["split"] == src_split]
            for it in mine:
                sets[split].append({"lang": lang, "id": it["id"], "group": it["group"], "query": it["query"],
                                    "relevant": it["relevant"]})
            pool = sorted([it for it in mine if it["group"] in ("basic", "phrase")], key=lambda it: h(lang, it["id"]))
            made = 0
            for it in pool:
                t = typo(it["query"], h(lang, it["id"], "typo"))
                if t and t != it["query"]:
                    sets[split].append({"lang": lang, "id": it["id"] + "t", "group": "typo", "query": t,
                                        "relevant": it["relevant"]})
                    made += 1
                if made == n_typos:
                    break
    for name, rows in sets.items():
        with open(os.path.join(D, f"{name}.json"), "w") as f:
            json.dump(rows, f, ensure_ascii=False, indent=0)
        print(name, len(rows), "queries,", len({r["lang"] for r in rows}), "languages")


if __name__ == "__main__":
    main()
