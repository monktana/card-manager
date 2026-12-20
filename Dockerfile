# Baut Server und Weboberfläche zusammen. Der Build-Ordner ist das ganze Repo, nicht `server/`.

FROM node:26-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web ./
RUN npm run build

FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.12 /uv /bin/uv

ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PYTHONUNBUFFERED=1
WORKDIR /app

COPY server/pyproject.toml server/uv.lock server/.python-version ./
RUN uv sync --locked --no-dev --no-install-project
COPY server/src ./src
RUN uv sync --locked --no-dev --no-editable

COPY --from=web /web/dist ./web

# Ein benanntes Volume auf /data übernimmt diesen Besitzer.
RUN useradd --uid 10001 --no-create-home app && mkdir /data && chown app:app /data
USER app

ENV PATH="/app/.venv/bin:$PATH" DB_PATH=/data/card-manager.db WEB_DIR=/app/web
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"]
CMD ["uvicorn", "card_manager.app:from_env", "--factory", "--host", "0.0.0.0", "--port", "8000"]
