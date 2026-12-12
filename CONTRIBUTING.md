# Contributing

Thanks for helping! The most useful contributions, roughly in order:

1. **Bad search results.** Open a [search quality issue](../../issues/new?template=search_quality.md) with the query, the language and what you expected. Each one becomes a benchmark or test case.
2. **Query fixes from native speakers.** The benchmark queries in [`benchmark/`](benchmark/) were written by an AI assistant. Corrections to unnatural or wrong queries are very welcome.
3. **Bug reports** with logs and your setup, using the [bug report](../../issues/new?template=bug_report.md) template.
4. **Code.** Small, focused pull requests are easiest to review.

## Development

```bash
python3 -m unittest discover -s tests -v
python3 -m eurosearch.server --try de "Hnud am Stradn"   # needs models in $MODELS_DIR
```

The unit tests need Hunspell dictionaries and Voikko (see [`.github/workflows/test.yml`](.github/workflows/test.yml) for the Debian/Ubuntu packages).
Models are built with `tools/build_models.py`.

## Rules for changes

- **Search must never break.** If the add-on fails, the original query goes to Immich unchanged. Keep that fallback in every code path.
- **Fully local.** No calls to outside services; only the Immich API on your own server.
- **Benchmark honestly.** Weights and thresholds are tuned only on the dev set. Do not tune against the locked test set; report its numbers before and after your change.
- Add a test in `tests/` for every fixed bug or new rule.
- No personal data (photos, queries, tokens, phone numbers) in commits, issues or logs.

## License

By contributing you agree that your contribution is licensed under the MIT License of this project.
