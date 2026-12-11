#!/usr/bin/env python3
"""Markdown tables of P@5 / MRR: summary.py SET [TAG]. Without TAG reads the published results/final/,
with TAG a run from results/raw/ (e.g. summary.py validation "|v2")."""
import json
import os
import sys
from collections import defaultdict

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")


def load(split, model, conf, tag):
    p = (os.path.join(HERE, "raw", f"{split}|{model}|{conf}{tag}.json") if tag
         else os.path.join(HERE, "final", f"{split}_{model}_{conf}.json"))
    return json.load(open(p)) if os.path.exists(p) else None


def mean(rows, k):
    return sum(r[k] for r in rows) / len(rows) if rows else 0


def main():
    split, tag = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""
    models = ["ViT-B-16-SigLIP2__webli", "nllb-clip-large-siglip__mrl"]
    print(f"| Model | Immich P@5 | eurosearch P@5 | Immich MRR | eurosearch MRR | queries |\n|---|---|---|---|---|---|")
    data = {}
    for m in models:
        a, b = load(split, m, "immich", tag), load(split, m, "euro", tag)
        if not a or not b:
            continue
        data[m] = (a, b)
        print(f"| `{m}` | {mean(a, 'p5'):.3f} | **{mean(b, 'p5'):.3f}** | {mean(a, 'rr'):.3f} | **{mean(b, 'rr'):.3f}** | {len(b)} |")
    for key in ("group", "lang"):
        print(f"\nP@5 by {key}:\n")
        print("| " + key + " | " + " | ".join(f"{m.split('__')[0]} Immich | eurosearch" for m in data) + " |")
        print("|---" * (1 + 2 * len(data)) + "|")
        groups = sorted({r.get(key) for a, _ in data.values() for r in a})
        for g in groups:
            cells = []
            for a, b in data.values():
                cells += [f"{mean([r for r in a if r.get(key) == g], 'p5'):.2f}",
                          f"{mean([r for r in b if r.get(key) == g], 'p5'):.2f}"]
            print(f"| {g} | " + " | ".join(cells) + " |")


if __name__ == "__main__":
    main()
