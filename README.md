# Immich eurosearch — smart search in 38 European languages

[![tests](https://github.com/NikoProV1/immichbettersearch/actions/workflows/test.yml/badge.svg)](https://github.com/NikoProV1/immichbettersearch/actions/workflows/test.yml) [![release](https://img.shields.io/github/v/release/NikoProV1/immichbettersearch)](https://github.com/NikoProV1/immichbettersearch/releases) [![license: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE) [![listed on awesome.immich.app](https://img.shields.io/badge/awesome-immich-4250af)](https://awesome.immich.app)

**🇬🇧 English** · [🇫🇮 Suomeksi](README.fi.md)

![immichbettersearch: typo fix, translation and date/place filters for Immich smart search, +15 pts P@5](docs/social-preview.png)

An add-on for self-hosted [Immich](https://immich.app) that makes **smart search work in your own language**. It sits in front of Immich, fixes typos, translates the query to English with a small local model and turns dates and places into filters. The Immich apps need no changes.
Everything runs on your own server. No photos or queries leave it.

> Not affiliated with the Immich project. Immich is a trademark of its respective owners.

**Languages (38):** Albanian, Basque, Belarusian, Bosnian, Bulgarian, Catalan, Croatian, Czech, Danish, Dutch, English, Estonian, Finnish, French, Galician, German, Greek, Hungarian, Icelandic, Irish, Italian, Latvian, Lithuanian, Luxembourgish\*, Macedonian, Maltese, Norwegian, Polish, Portuguese, Romanian, Russian, Serbian (Latin and Cyrillic), Slovak, Slovene, Spanish, Swedish, Turkish, Ukrainian.
\* Luxembourgish is passed to Immich untranslated (no good translation model exists).

## Why?

Immich's CLIP models understand English far better than other languages, and a single typo makes it worse. Immich's multilingual models help, but are large and slow to index. This add-on rewrites each smart-search query into something the model understands:

| Step | Example |
|---|---|
| Typo correction (Hunspell / Voikko, 32 languages + English) | `Hnud am Stradn` → Hund am Strand, `motorrcycle` → motorcycle |
| Translation to English ([OPUS-MT](https://github.com/Helsinki-NLP/Opus-MT), CTranslate2, CPU) | `собака играет в снегу` → the dog plays in the snow |
| Ambiguous short queries: the 2–3 likeliest translations are all searched | `φάρος` → beacon · lighthouse |
| Hallucination guard | a translation that shares no word with the word-by-word translation, or is far longer than the query, is not used |
| Dates and seasons (after translation) | `koira pariisissa talvella` → "dog in Paris" + Dec–Feb filter |
| Places from your own library | `dog in Paris` → city filter, if Paris is in your photos' GPS data |
| Search with the original text too, merged (reciprocal rank fusion) | helps when the translation loses a nuance |
| Language detection when the app is in English | `perro en la playa` typed in an English app → Spanish; `hund på stranden` (Swedish, Danish and Norwegian tie) is used because all three translate it the same way |

- Works in the **mobile app, web UI and API**, because it runs in front of Immich.
- Every search runs with the user's own session: each user only sees their own photos.
- If anything in the add-on fails, the original query goes to Immich unchanged. Search never breaks because of it.

## Benchmark

Locked set of **1428 queries in 38 languages** (basic words, phrases, typos, car models) against 256 CC0 photos
in 45 topics. P@5 = share of right photos in the top 5; MRR = 1 / rank of the first right photo. Weights were tuned
only on a separate dev set (608 queries). Details and how to reproduce: [`benchmark/`](benchmark/).

| Model | Immich P@5 | eurosearch P@5 | Immich MRR | eurosearch MRR | queries |
|---|---|---|---|---|---|
| `ViT-B-16-SigLIP2__webli` | 0.664 | **0.817** | 0.743 | **0.886** | 1428 |
| `nllb-clip-large-siglip__mrl` | 0.732 | **0.829** | 0.814 | **0.898** | 1428 |

By query type (P@5):

| group | ViT-B-16-SigLIP2 Immich | eurosearch | nllb-clip-large-siglip Immich | eurosearch |
|---|---|---|---|---|
| basic | 0.68 | 0.82 | 0.74 | 0.84 |
| model | 0.89 | 0.85 | 0.87 | 0.85 |
| phrase | 0.72 | 0.88 | 0.79 | 0.87 |
| typo | 0.52 | 0.74 | 0.62 | 0.75 |

<details><summary>By language (P@5)</summary>

| lang | ViT-B-16-SigLIP2 Immich | eurosearch | nllb-clip-large-siglip Immich | eurosearch |
|---|---|---|---|---|
| be | 0.47 | 0.71 | 0.85 | 0.78 |
| bg | 0.81 | 0.87 | 0.89 | 0.88 |
| bs | 0.72 | 0.83 | 0.49 | 0.82 |
| ca | 0.76 | 0.80 | 0.82 | 0.78 |
| cs | 0.73 | 0.86 | 0.80 | 0.83 |
| da | 0.72 | 0.81 | 0.82 | 0.83 |
| de | 0.81 | 0.88 | 0.85 | 0.86 |
| el | 0.77 | 0.79 | 0.80 | 0.79 |
| en | 0.88 | 0.90 | 0.88 | 0.89 |
| es | 0.83 | 0.87 | 0.85 | 0.87 |
| et | 0.54 | 0.76 | 0.78 | 0.82 |
| eu | 0.27 | 0.81 | 0.37 | 0.86 |
| fi | 0.65 | 0.82 | 0.72 | 0.86 |
| fr | 0.78 | 0.84 | 0.81 | 0.85 |
| ga | 0.13 | 0.73 | 0.25 | 0.69 |
| gl | 0.67 | 0.71 | 0.66 | 0.65 |
| hr | 0.75 | 0.87 | 0.87 | 0.87 |
| hu | 0.74 | 0.85 | 0.77 | 0.83 |
| is | 0.32 | 0.76 | 0.51 | 0.76 |
| it | 0.78 | 0.88 | 0.84 | 0.89 |
| lb | 0.52 | 0.52 | 0.80 | 0.80 |
| lt | 0.64 | 0.80 | 0.71 | 0.81 |
| lv | 0.54 | 0.77 | 0.34 | 0.80 |
| mk | 0.71 | 0.80 | 0.83 | 0.80 |
| mt | 0.24 | 0.61 | 0.40 | 0.68 |
| nl | 0.81 | 0.88 | 0.85 | 0.88 |
| no | 0.73 | 0.83 | 0.61 | 0.83 |
| pl | 0.83 | 0.87 | 0.85 | 0.88 |
| pt | 0.79 | 0.86 | 0.86 | 0.84 |
| ro | 0.73 | 0.88 | 0.85 | 0.90 |
| ru | 0.79 | 0.88 | 0.79 | 0.87 |
| sk | 0.77 | 0.87 | 0.88 | 0.88 |
| sl | 0.70 | 0.88 | 0.87 | 0.86 |
| sq | 0.47 | 0.83 | 0.49 | 0.81 |
| sr | 0.60 | 0.84 | 0.72 | 0.88 |
| sv | 0.74 | 0.87 | 0.81 | 0.89 |
| tr | 0.83 | 0.87 | 0.83 | 0.85 |
| uk | 0.69 | 0.85 | 0.74 | 0.85 |
</details>

Honestly: with the multilingual NLLB model a few languages get slightly worse (Belarusian .85 → .78, Catalan .82 → .78,
Macedonian .83 → .80), and so do car-model queries ("Ferrari F40", .87 → .85). The biggest gains are for languages
CLIP barely knows: Irish .25 → .69, Basque .37 → .86, Maltese .40 → .68, Icelandic .51 → .76, and for typos
(.62 → .75). The first validation run (before an English typo bug was fixed) gave .810 / .819 P@5.

## Install (Docker)

Requirements: Immich with Docker Compose 2.24+, about 1 GB RAM and 0.1–0.3 GB disk per language.

```bash
cd /path/to/immich            # the folder with Immich's docker-compose.yml
git clone https://github.com/NikoProV1/immichbettersearch eurosearch
# optional: only the languages you need (default: all)
echo "EUROSEARCH_LANGUAGES=fi,sv,de" >> .env
docker compose -f docker-compose.yml -f eurosearch/docker/docker-compose.eurosearch.yml up -d
docker logs -f eurosearch_models      # first start: downloads and converts the models, then exits
docker logs -f eurosearch             # "eurosearch on 0.0.0.0:3011 ... languages: fi,sv,de"
```

This pulls prebuilt images for amd64 and arm64 from GitHub. Add `--build` to build them from the cloned folder instead. To update: `git -C eurosearch pull`, then run the same command with `pull` instead of `up -d`, and then `up -d`.

Port 2283 now belongs to a small Caddy proxy that sends `POST /api/search/smart` to eurosearch and everything else straight to Immich. While eurosearch is not running (for example during the first model build), smart search goes straight to Immich, so Immich stays usable. If you already run a reverse proxy, route only that one path to `eurosearch:3011` instead and skip the Caddy service.

**Recommended model:** in Immich, *Administration → Settings → Machine Learning → Smart Search*, choose `ViT-B-16-SigLIP2__webli` and run the Smart Search job for all photos. It is accurate and fast to index. If you use `nllb-clip-large-siglip__mrl`, set `EUROSEARCH_FUSE_WEIGHT=0` and `EUROSEARCH_ALT_WEIGHT=0` (tuned on the dev set).

### Settings

Put them in Immich's `.env` with the prefix `EUROSEARCH_` (e.g. `EUROSEARCH_FUSE_WEIGHT=0`), then run the `docker compose ... up -d` command again.

| Variable | Default | Meaning |
|---|---|---|
| `LANGUAGES` | all | comma-separated language codes to translate |
| `DEFAULT_LANGUAGE` | – | language assumed when the app sends none |
| `FUSE_WEIGHT` | 0.5 | weight of the extra search with the untranslated text (0 = off) |
| `ALT_WEIGHT` | 0.5 | weight of alternative translations of 1–2 word queries (0 = off) |
| `SPELL`, `DETECT`, `PLACES` | 1 | set to 0 to turn typo correction, language detection or place filters off |
| `MAX_TIED` | 3 | when up to this many languages tie in detection, all are translated and the query is used if they agree (0 = off) |
| `DELEGATE` | – | languages handed unchanged to another search proxy, e.g. `fi=http://my-finnish-search:2295`; if it is down, Immich gets the query |
| `VERSION` | `0.1` | image version to pull (`0.1` follows 0.1.x fixes, `latest` follows every release) |
| `MAX_LOADED_MODELS` | 8 | translation models kept in memory (about 100–300 MB each) |

## Limitations

- Translations are machine translations of very short texts. Single words are the hardest; that is why alternatives are searched too.
- The query lists in the benchmark were written by an AI assistant, not native speakers. Corrections are very welcome.
- Season and month words become filters on the month the photo was taken; "summer cottage" or "autumn colours" are left alone.

## Development

```bash
python3 -m unittest discover -s tests -v
python3 -m eurosearch.server --try de "Hnud am Stradn" "Bäume im Herbst"   # needs models in $MODELS_DIR
```

Benchmark scripts and locked query sets: [`benchmark/`](benchmark/). Models: `tools/build_models.py`.
See [CONTRIBUTING.md](CONTRIBUTING.md) for how to help, and [SECURITY.md](SECURITY.md) for reporting vulnerabilities.

## License

MIT. Translation models: OPUS-MT (CC-BY 4.0, University of Helsinki). Dictionaries: Hunspell/Voikko packages of your Linux distribution, each under its own licence.
