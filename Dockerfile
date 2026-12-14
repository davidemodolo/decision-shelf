# decision-shelf: voice cataloguing app (Whisper + rules + pplx-decider + SQLite).
# Models, database and caches are NOT in the image: see compose.yaml volumes.
FROM python:3.12-slim

# gcc: Triton (flash-linear-attention) compiles a small C launcher at first use
RUN apt-get update \
 && apt-get install -y --no-install-recommends gcc libc6-dev \
 && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv

ENV UV_SYSTEM_PYTHON=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/hf \
    HOME=/tmp \
    COLLECTION_DATA=/data \
    TRITON_CACHE_DIR=/data/.cache/triton

WORKDIR /app

# heavy layer first (torch, CUDA libs): rebuilt only when the lock changes
COPY requirements.lock .
RUN --mount=type=cache,target=/root/.cache/uv uv pip install -r requirements.lock

# pplx-decider inference code ships with the checkpoint (models/ is mounted at runtime)
COPY models/pplx-decider-flash-v1.3/source /tmp/pplx-decider
RUN --mount=type=cache,target=/root/.cache/uv uv pip install --no-deps /tmp/pplx-decider \
 && rm -rf /tmp/pplx-decider

COPY collection ./collection

EXPOSE 8765
CMD ["python", "-m", "collection", "serve", "--host", "0.0.0.0", "--port", "8765"]
