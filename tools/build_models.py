#!/usr/bin/env python3
"""Download OPUS-MT models from Hugging Face and convert them to CTranslate2 int8.

Usage: build_models.py OUTPUT_DIR [LANG ...]      (no languages = all supported)
Needs: torch (CPU), transformers, sentencepiece, ctranslate2. The runtime needs only ctranslate2 + sentencepiece.
Each model is downloaded, converted and its download cache deleted before the next one, so disk use stays small.
"""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from eurosearch.languages import LANGUAGES, model_dir_name  # noqa: E402


def build(model_id, out_root):
    out = os.path.join(out_root, model_dir_name(model_id))
    if os.path.exists(os.path.join(out, "model.bin")) and os.path.exists(os.path.join(out, "source.spm")):
        print(f"{model_id}: already built", flush=True)
        return
    import ctranslate2
    from huggingface_hub import snapshot_download

    cache = tempfile.mkdtemp(prefix="hf-")
    try:
        src = snapshot_download(model_id, cache_dir=cache,
                                allow_patterns=["*.json", "*.spm", "*.bin", "*.safetensors", "*.txt", "*.model"])
        tmp = out + ".tmp"
        shutil.rmtree(tmp, ignore_errors=True)
        ctranslate2.converters.TransformersConverter(src).convert(tmp, quantization="int8", force=True)
        for f in ("source.spm", "target.spm"):
            shutil.copy(os.path.join(src, f), tmp)
        shutil.rmtree(out, ignore_errors=True)
        os.rename(tmp, out)
        size = sum(os.path.getsize(os.path.join(out, f)) for f in os.listdir(out)) / 1e6
        print(f"{model_id}: built ({size:.0f} MB)", flush=True)
    finally:
        shutil.rmtree(cache, ignore_errors=True)


def make_readable(root):
    """The proxy runs as an unprivileged user; Hugging Face downloads can be 0600 and shutil.copy keeps that."""
    for d, _, files in os.walk(root):
        os.chmod(d, 0o755)
        for f in files:
            os.chmod(os.path.join(d, f), 0o644)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    out_root, langs = sys.argv[1], sys.argv[2:] or list(LANGUAGES)
    os.makedirs(out_root, exist_ok=True)
    unknown = [l for l in langs if l not in LANGUAGES]
    if unknown:
        sys.exit(f"unknown languages: {unknown}")
    failed = []
    for model_id in dict.fromkeys(LANGUAGES[l][1] for l in langs):
        try:
            build(model_id, out_root)
        except Exception as e:  # keep going: one broken model must not stop the others
            print(f"{model_id}: FAILED {e}", flush=True)
            failed.append(model_id)
    make_readable(out_root)
    if failed:
        sys.exit(f"failed: {failed}")


if __name__ == "__main__":
    main()
