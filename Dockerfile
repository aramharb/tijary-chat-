# The chatbot server for Google Cloud Run: server, laws, search model and its index.
# Guide: docs/hosting-guide.md. No key is needed to build it and none may ever be in it:
# keys come from Secret Manager when the server starts.
# Plain syntax on purpose: Google's builder may not have BuildKit.

FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2 AS packages
# The index of the CPU build of torch. The default one of pip brings gigabytes for graphics cards.
ARG TORCH_INDEX=https://download.pytorch.org/whl/cpu
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PATH=/opt/venv/bin:$PATH
RUN python -m venv /opt/venv
COPY server/requirements-hosted.txt /tmp/
RUN pip install --no-deps -r /tmp/requirements-hosted.txt \
 && pip install --index-url "$TORCH_INDEX" torch==2.16.0 \
 && pip check

FROM packages AS search
ENV HF_HOME=/opt/hf HF_HUB_DISABLE_XET=1 HF_HUB_DISABLE_TELEMETRY=1
WORKDIR /srv
COPY server/app/__init__.py server/app/config.py server/app/providers.py server/app/
COPY tool/fetch_model.py tool/
RUN python tool/fetch_model.py && chmod -R a+rX /opt/hf
COPY server/app/ server/app/
COPY data/ data/
COPY tool/build_index.py tool/
# Stops the build if the model does not load without a network or gives wrong vectors.
RUN HF_HUB_OFFLINE=1 python tool/build_index.py

FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin server
COPY --from=packages /opt/venv /opt/venv
COPY --from=search /opt/hf /opt/hf
WORKDIR /srv
COPY --from=search /srv/server/cache/ server/cache/
COPY data/ data/
COPY tool/build_index.py tool/
COPY server/run.py server/
COPY server/app/ server/app/

# One processor, 2 GiB: one calculation thread per question, and no spare memory pools.
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    HF_HOME=/opt/hf HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 \
    OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false MALLOC_ARENA_MAX=2

# The hosted settings, none of them secret. Cloud Run can replace each one (docs/hosting-guide.md).
# Search on this server only, and only the free AI providers, even if a paid one's key is set.
ENV EMBED_PROVIDERS=local,hash PRELOAD_LOCAL=1 \
    LLM_PROVIDERS=openrouter,groq,cerebras,gemini,mistral
# Questions: per phone, per internet address, and for everyone together.
ENV RATE_PER_MINUTE=10 RATE_PER_DAY=50 \
    RATE_ADDRESS_PER_MINUTE=30 RATE_ADDRESS_PER_DAY=200 \
    RATE_ALL_PER_DAY=400
# Answers being written at the same time for one address, out of the 16 (THREADS in server/run.py).
ENV RATE_ADDRESS_AT_ONCE=6
# Requests without AI (/api/search and /api/articles together), counted apart from questions.
ENV SEARCH_RATE_PER_MINUTE=20 SEARCH_RATE_PER_DAY=200 \
    SEARCH_RATE_ADDRESS_PER_MINUTE=60 SEARCH_RATE_ADDRESS_PER_DAY=600
# On a direct run.app address, the last entry of X-Forwarded-For is the caller's address, added
# by Cloud Run. Seen in tests, not documented by Google, so tool/check_online.py checks it at
# each launch: discuss.google.dev/t/cloud-run-which-client-ip-can-i-safely-use-for-rate-limiting/409611
# Set it to 0 to run this image anywhere else.
ENV FORWARDED_FOR_FROM_END=1

USER server
# Once more in the final image, as the user that runs it: files complete, model loads offline.
RUN python tool/build_index.py --check
ENV PORT=8080
EXPOSE 8080
CMD ["python", "server/run.py"]
