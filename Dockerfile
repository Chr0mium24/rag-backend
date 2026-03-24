FROM ghcr.io/astral-sh/uv:latest AS uvbin

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    UV_LINK_MODE=copy

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY --from=uvbin /uv /uvx /bin/

COPY pyproject.toml uv.lock README.md /app/
RUN uv sync --frozen --no-dev

COPY adapters /app/adapters
COPY app /app/app
COPY config /app/config
COPY frontend /app/frontend
COPY memory /app/memory
COPY scripts /app/scripts
COPY main.py /app/main.py
COPY MCP.md /app/MCP.md
COPY Makefile /app/Makefile

ENV PATH="/app/.venv/bin:${PATH}"

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "app.server:app", "--host", "0.0.0.0", "--port", "8000"]
