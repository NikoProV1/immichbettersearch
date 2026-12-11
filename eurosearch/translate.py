"""Query translation to English with OPUS-MT models running in CTranslate2 (CPU, int8).

Short search queries are where MT models hallucinate ("luminen metsä" -> "Common fisheries policy").
Every multi-word translation is cross-checked against word-by-word translations; if the two share no
content word, the word-by-word version is used instead.
"""
import collections
import os
import re
import threading

from .languages import LANGUAGES, model_dir_name

MODELS_DIR = os.environ.get("MODELS_DIR", "/models")
MAX_LOADED = int(os.environ.get("MAX_LOADED_MODELS", "8"))
THREADS = int(os.environ.get("TRANSLATE_THREADS", "4"))

STOP = set("""a an the of on in at with and or to from for by is are be was were this that it its as into onto over
under near some any very his her their my your our there here photo picture image""".split())
PUNCT = re.compile(r"[\"“”„«»]|[.!?;:]+$")


def runaway(out, n_in):
    """A broken or hallucinating model returns far more words than it was given."""
    return len(out.split()) > 3 * n_in + 3


def content_words(s):
    return {w for w in re.findall(r"[a-z]+", s.lower()) if w not in STOP and len(w) > 2}


class Models:
    def __init__(self, root=MODELS_DIR):
        self.root, self.loaded, self.lock = root, collections.OrderedDict(), threading.Lock()
        self.cache, self.clock = {}, threading.Lock()

    def available(self, lang):
        mid = LANGUAGES.get(lang, (None, None))[1]
        return bool(mid) and os.path.exists(os.path.join(self.root, model_dir_name(mid), "model.bin"))

    def _get(self, lang):
        import ctranslate2
        import sentencepiece as spm

        path = os.path.join(self.root, model_dir_name(LANGUAGES[lang][1]))
        with self.lock:
            if path in self.loaded:
                self.loaded.move_to_end(path)
                return self.loaded[path]
            m = (ctranslate2.Translator(path, device="cpu", compute_type="int8", inter_threads=1, intra_threads=THREADS),
                 spm.SentencePieceProcessor(model_file=os.path.join(path, "source.spm")),
                 spm.SentencePieceProcessor(model_file=os.path.join(path, "target.spm")),
                 threading.Lock())
            self.loaded[path] = m
            while len(self.loaded) > MAX_LOADED:
                self.loaded.popitem(last=False)
            return m

    def raw(self, texts, lang):
        """Translate a batch of short texts, with a cache."""
        out, todo = {}, []
        for t in texts:
            k = (lang, t)
            if k in self.cache:
                out[t] = self.cache[k]
            else:
                todo.append(t)
        if todo:
            tr, src, tgt, lock = self._get(lang)
            toks = [src.encode(t, out_type=str) + ["</s>"] for t in todo]
            with lock:
                res = tr.translate_batch(toks, beam_size=4, max_decoding_length=48, repetition_penalty=1.2)
            with self.clock:
                if len(self.cache) > 50000:
                    self.cache.clear()
                for t, r in zip(todo, res):
                    s = PUNCT.sub("", tgt.decode(r.hypotheses[0])).strip()
                    self.cache[(lang, t)] = out[t] = s
        return [out[t] for t in texts]

    def translate(self, text, lang):
        """Returns (english, how) where how is 'model' or 'words' (word-by-word fallback)."""
        text = " ".join(text.split())
        if not text:
            return text, "empty"
        words = text.split()
        if len(words) == 1:
            out = self.raw([text], lang)[0]
            return (text, "untranslated") if runaway(out, 1) else (out, "model")
        whole, *parts = self.raw([text] + words, lang)
        parts = [w if runaway(p, 1) else p for w, p in zip(words, parts)]
        suspicious = runaway(whole, len(words))
        if not suspicious:
            cw = content_words(whole)
            cp = set().union(*(content_words(p) for p in parts))
            suspicious = bool(cp) and not (cw & cp)
        if suspicious:
            return " ".join(p for p in parts if p), "words"
        return whole, "model"
