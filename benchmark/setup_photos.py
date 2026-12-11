#!/usr/bin/env python3
"""Downloads the 256 CC0 / public-domain benchmark photos (benchmark/photos.json) from Wikimedia Commons
and uploads them to a TEST Immich. Writes benchmark/photos.local.json (photo list + Immich asset ids),
which run.py reads.

    IMMICH_URL=http://127.0.0.1:2283 API_KEY_FILE=key.txt setup_photos.py [download-dir]

Use an empty test instance: run.py switches the CLIP model and reindexes every photo of the instance.
Photos are downloaded as 960 px wide JPEGs, the same size the published results were measured with.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
UA = {"User-Agent": "immich-eurosearch-benchmark/1.0"}
IMMICH = os.environ.get("IMMICH_URL", "http://127.0.0.1:2283") + "/api"


def fetch(url, tries=8):
    for k in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or k == tries - 1:
                raise
            time.sleep(15 * (k + 1))


def thumb_url(title):
    q = urllib.parse.urlencode({"action": "query", "format": "json", "titles": title, "prop": "imageinfo",
                                "iiprop": "url", "iiurlwidth": 960})
    page = next(iter(json.loads(fetch("https://commons.wikimedia.org/w/api.php?" + q))["query"]["pages"].values()))
    ii = page["imageinfo"][0]
    return ii.get("thumburl") or ii["url"]


def upload(key, name, data):
    b = "----x" + uuid.uuid4().hex
    now = "2020-06-15T12:00:00.000Z"
    fields = {"deviceAssetId": name, "deviceId": "bench", "fileCreatedAt": now, "fileModifiedAt": now, "filename": name}
    body = b"".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields.items())
    body += (f'--{b}\r\nContent-Disposition: form-data; name="assetData"; filename="{name}"\r\n'
             f"Content-Type: image/jpeg\r\n\r\n").encode() + data + f"\r\n--{b}--\r\n".encode()
    r = urllib.request.Request(IMMICH + "/assets", data=body, method="POST",
                               headers={"x-api-key": key, "Content-Type": f"multipart/form-data; boundary={b}"})
    return json.loads(urllib.request.urlopen(r, timeout=120).read())["id"]


def main():
    key = open(os.environ["API_KEY_FILE"]).read().strip()
    folder = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "photos")
    os.makedirs(folder, exist_ok=True)
    out_path = os.path.join(HERE, "photos.local.json")
    photos = json.load(open(out_path if os.path.exists(out_path) else os.path.join(HERE, "photos.json")))
    for n, p in enumerate(photos, 1):
        path = os.path.join(folder, p["file"])
        if not os.path.exists(path):
            data = fetch(thumb_url(p["title"]))
            open(path, "wb").write(data)
            time.sleep(1)
        if "id" not in p:
            p["id"] = upload(key, p["file"], open(path, "rb").read())
            json.dump(photos, open(out_path, "w"), ensure_ascii=False, indent=1)
        print(f"{n}/{len(photos)} {p['file']}", flush=True)
    print(f"done: {len(photos)} photos, {len({p['topic'] for p in photos})} topics -> {out_path}")


if __name__ == "__main__":
    main()
