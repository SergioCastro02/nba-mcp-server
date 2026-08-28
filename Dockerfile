# syntax=docker/dockerfile:1
FROM python:3.12-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install deps first for layer caching
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

# Non-root
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000

# Default to HTTP transport in a container; override for stdio.
ENTRYPOINT ["nba-mcp-server"]
CMD ["--http", "--port", "8000"]
