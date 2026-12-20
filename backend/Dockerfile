# The Readout backend for Cloud Run: locked runtime dependencies, the app, a non-root user.
# No .env, key or credentials go in (see .dockerignore); Cloud Run passes settings as env vars.
FROM python:3.12-slim

# uv pinned exactly, so a rebuild installs the same way; the base image floats for security fixes.
COPY --from=ghcr.io/astral-sh/uv:0.13.17 /uv /bin/uv

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

# Dependencies first, so a code change doesn't reinstall them.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

# The user before the app, so a code change doesn't rerun this either.
RUN useradd --create-home --uid 10001 readout

COPY app ./app

USER readout
# /app is read-only for this user: the disk store (STORE=disk) writes to /tmp instead.
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 STORE_DIR=/tmp/audio-cache
# Cloud Run sets PORT (8080 by default).
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
