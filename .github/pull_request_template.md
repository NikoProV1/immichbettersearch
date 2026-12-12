**What and why**

**Checklist**
- [ ] `python3 -m unittest discover -s tests -v` passes
- [ ] Test added for the fixed bug / new rule
- [ ] Fallback kept: if the add-on fails, the original query still reaches Immich
- [ ] Benchmark numbers before/after (if search behaviour changed), tuned on the dev set only
- [ ] No personal data (tokens, photos, private queries) in the diff
