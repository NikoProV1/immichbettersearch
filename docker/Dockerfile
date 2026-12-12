# immich-eurosearch: multilingual smart search proxy for Immich (runtime, no PyTorch)
FROM debian:trixie-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 python3-venv ca-certificates hunspell \
      hunspell-en-us hunspell-sv hunspell-da hunspell-no hunspell-is hunspell-de-de hunspell-nl hunspell-fr \
      myspell-es hunspell-pt-pt hunspell-it hunspell-ro hunspell-ca hunspell-gl hunspell-eu myspell-et \
      hunspell-lv hunspell-lt hunspell-pl hunspell-cs hunspell-sk hunspell-hu hunspell-sl hunspell-hr \
      hunspell-bs hunspell-sr hunspell-bg hunspell-el hunspell-uk hunspell-be hunspell-ru hunspell-tr \
      python3-libvoikko voikko-fi \
 && rm -rf /var/lib/apt/lists/* \
 && python3 -m venv --system-site-packages /venv \
 && /venv/bin/pip install --no-cache-dir "ctranslate2==4.9.2" "sentencepiece==0.2.3" \
 && useradd --system --uid 10001 --home /nonexistent eurosearch
COPY eurosearch /app/eurosearch
WORKDIR /app
ENV MODELS_DIR=/models \
    PORT=3011 \
    LISTEN=0.0.0.0 \
    PYTHONUNBUFFERED=1
USER eurosearch
EXPOSE 3011
HEALTHCHECK --interval=30s --timeout=5s --start-period=2m --retries=3 \
  CMD ["/venv/bin/python", "-c", "import os,urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"3011\")}/health', timeout=4)"]
CMD ["/venv/bin/python", "-m", "eurosearch.server"]
