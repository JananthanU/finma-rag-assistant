FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /bin/uv

WORKDIR /app
ENV UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    HF_HOME=/app/data/huggingface \
    PATH="/app/.venv/bin:$PATH"

# Pakete zuerst, damit Codeänderungen diese Schicht nicht neu bauen.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-cache

COPY src ./src

# Der Index kommt über das Volume data/. Das Embedding-Modell wird beim ersten Start dorthin geladen.
RUN useradd --create-home app && mkdir data && chown app data
USER app

EXPOSE 8000
CMD ["uvicorn", "src.api:app", "--host", "0.0.0.0", "--port", "8000"]
