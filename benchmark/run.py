#!/usr/bin/env python3
"""Benchmark runner (runs next to a test Immich with the CC0 benchmark photos, see setup_photos.py).

    run.py SET MODEL CONFIG [CONFIG ...]
      SET     dev | validation
      MODEL   Immich CLIP model name, e.g. nllb-clip-large-siglip__mrl or ViT-B-16-SigLIP2__webli
      CONFIG  immich    = Immich directly, language = query language (what the app sends)
              euro      = through eurosearch (EURO_URL), same request
Switches Immich to MODEL, reindexes all photos (checks that every photo got an embedding), runs every
query and writes results/raw/SET|MODEL|CONFIG.json. Metrics: P@5 (relevant photos in the top 5,
divided by min(5, relevant photos available)) and reciprocal rank of the first relevant photo (top 10).
Env: IMMICH_URL (direct), EURO_URL, API_KEY_FILE (required), TOPICS (default photos.local.json),
PSQL (command that runs SQL in the Immich database), TAG (suffix for the result name).
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = open(os.environ["API_KEY_FILE"]).read().strip()
IMMICH = os.environ.get("IMMICH_URL", "http://127.0.0.1:2283") + "/api"
EURO = os.environ.get("EURO_URL", "http://127.0.0.1:3011") + "/api"
PSQL = os.environ.get("PSQL", "docker exec immich_postgres psql -U postgres -d immich -tAc").split()
OUT = os.path.join(HERE, "results", "raw")


def api(base, path, data=None, method=None):
    r = urllib.request.Request(base + path, data=json.dumps(data).encode() if data is not None else None,
                               headers={"x-api-key": KEY, "Content-Type": "application/json"},
                               method=method or ("POST" if data is not None else "GET"))
    for attempt in range(4):  # Immich -> ML keep-alive sockets drop now and then (EPIPE -> 500)
        try:
            b = urllib.request.urlopen(r, timeout=300).read()
            return json.loads(b) if b else None
        except urllib.error.HTTPError as e:
            if e.code < 500 or attempt == 3:
                raise
            print(f"{path}: HTTP {e.code}, retrying", flush=True)
            time.sleep(2 * (attempt + 1))


def wait_jobs():
    while True:
        c = api(IMMICH, "/jobs")["smartSearch"]["jobCounts"]
        if c["active"] == 0 and c["waiting"] == 0:
            return c
        time.sleep(10)


def sql(q):
    return int(subprocess.check_output(PSQL + [q]).decode().strip())


def ensure_model(model):
    cfg = api(IMMICH, "/system-config")
    if cfg["machineLearning"]["clip"]["modelName"] != model:
        cfg["machineLearning"]["clip"]["modelName"] = model
        api(IMMICH, "/system-config", cfg, method="PUT")
        time.sleep(5)
        api(IMMICH, "/jobs/smartSearch", {"command": "empty", "force": False}, method="PUT")
        wait_jobs()
        t = time.time()
        api(IMMICH, "/jobs/smartSearch", {"command": "start", "force": True}, method="PUT")
        time.sleep(20)
        c = wait_jobs()
        print(f"{model}: indexed in {time.time() - t:.0f}s, failed {c['failed']}", flush=True)
    for _ in range(5):
        n, total = sql("select count(*) from smart_search"), sql('select count(*) from asset where "deletedAt" is null')
        if n >= total:
            return
        print(f"indexed {n}/{total}, continuing", flush=True)
        api(IMMICH, "/jobs/smartSearch", {"command": "start", "force": False}, method="PUT")
        time.sleep(20)
        wait_jobs()
    sys.exit("indexing incomplete")


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    split, model, configs = sys.argv[1], sys.argv[2], sys.argv[3:]
    queries = json.load(open(os.path.join(HERE, "queries", f"{split}.json")))
    topic = json.load(open(os.environ.get("TOPICS", os.path.join(HERE, "photos.local.json"))))
    topic = {t["id"]: t.get("topic") or t["aihe"] for t in topic if "id" in t} if isinstance(topic, list) else topic
    have = Counter(topic.values())
    missing = sorted({r for q in queries for r in q["relevant"] if not have[r]})
    if missing:  # a query that cannot have a right answer is left out, not scored as a miss
        queries = [q for q in queries if any(have[r] for r in q["relevant"])]
        print(f"no photos for topics {missing}: those queries skipped, {len(queries)} left", flush=True)
    ensure_model(model)
    os.makedirs(OUT, exist_ok=True)
    tag = os.environ.get("TAG", "")
    for conf in configs:
        base = {"immich": IMMICH, "euro": EURO}[conf]
        rows, t0 = [], time.time()
        for q in queries:
            a = time.time()
            r = api(base, "/search/smart", {"query": q["query"], "size": 10, "language": q["lang"]})
            took = time.time() - a
            ids = [x["id"] for x in r["assets"]["items"]][:10]
            hits = [topic.get(i) in q["relevant"] for i in ids]
            first = next((k + 1 for k, h in enumerate(hits) if h), None)
            rows.append(dict(q, p5=sum(hits[:5]) / min(5, sum(have[x] for x in q["relevant"])),
                             rr=1 / first if first else 0, ms=round(took * 1000), top5=[topic.get(i) for i in ids[:5]]))
        name = f"{split}|{model}|{conf}{tag}"
        json.dump(rows, open(os.path.join(OUT, name + ".json"), "w"), ensure_ascii=False, indent=0)
        p5 = sum(r["p5"] for r in rows) / len(rows)
        mrr = sum(r["rr"] for r in rows) / len(rows)
        print(f"{name}: P@5 {p5:.3f}  MRR {mrr:.3f}  {len(rows)} queries in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
