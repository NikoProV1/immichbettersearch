# Benchmark

**Photos:** 256 photos in 45 topics ("dog in snow", "Ferrari F40", "sauna", "lighthouse", ...) from Wikimedia
Commons, all CC0 or public domain. Source page, licence and author of each one: [`photos.json`](photos.json).

**Queries:** [`queries/master.json`](queries/master.json) lists the English queries and which topics count as a
right answer; [`queries/translations.json`](queries/translations.json) has them in 38 languages.
[`make_sets.py`](make_sets.py) builds two locked sets from them, with typo variants made deterministically:

| Set | Per language | Total | Used for |
|---|---|---|---|
| `dev.json` | 8 basic + 4 phrase + 4 typo | 608 | tuning (weights, thresholds) |
| `validation.json` | 16 basic + 10 phrase + 3 model + 10 typo | 1482 | reported numbers; never used to choose weights or thresholds |

The sets were committed before the first measurement. "church interior" ended up with no photos (the download found no usable
CC0 or public-domain JPEG for it), so its queries are skipped: 1428 validation queries are scored.

Honesty note: the first validation run showed a bug (English queries with typos were detected as Ukrainian
and translated). It was fixed and validation was run again; the first-run numbers are kept in the main README.

**Metrics:** P@5 = right photos among the first 5, divided by min(5, right photos available);
MRR = mean of 1 / rank of the first right photo (top 10).

## Reproduce

Use an empty test Immich (the runner switches the CLIP model and reindexes everything), with an API key that has
all permissions.

```bash
IMMICH_URL=http://127.0.0.1:2283 API_KEY_FILE=key.txt python3 benchmark/setup_photos.py
# eurosearch running on port 3011 against the same Immich; PSQL must reach Immich's database
export IMMICH_URL=http://127.0.0.1:2283 EURO_URL=http://127.0.0.1:3011 API_KEY_FILE=key.txt
python3 benchmark/run.py dev ViT-B-16-SigLIP2__webli immich euro
python3 benchmark/run.py validation nllb-clip-large-siglip__mrl immich euro
```

Results go to `benchmark/results/raw/` (one JSON per run, with every query's top 5). The published runs are in
[`results/final/`](results/final/); `python3 benchmark/summary.py validation` prints the tables of the main README.
