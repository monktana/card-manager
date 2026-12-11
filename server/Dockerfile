FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.12 /uv /bin/uv

ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PYTHONUNBUFFERED=1
WORKDIR /app

COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-dev --no-install-project
COPY src ./src
RUN uv sync --locked --no-dev --no-editable

# Ein benanntes Volume auf /data übernimmt diesen Besitzer.
RUN useradd --uid 10001 --no-create-home app && mkdir /data && chown app:app /data
USER app

ENV PATH="/app/.venv/bin:$PATH" DB_PATH=/data/card-manager.db
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"]
CMD ["uvicorn", "card_manager.app:from_env", "--factory", "--host", "0.0.0.0", "--port", "8000"]
