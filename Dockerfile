# syntax=docker/dockerfile:1
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FINNIE_DATA_DIR=/app/.data \
    RAG_EMBEDDING_BACKEND=tfidf

WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 finnie \
    && useradd --uid 10001 --gid finnie --create-home finnie

COPY requirements-runtime.txt ./
RUN python -m pip install --no-cache-dir -r requirements-runtime.txt

COPY src/__init__.py src/__init__.py
COPY src/agents/ src/agents/
COPY src/core/ src/core/
COPY data/ data/
RUN mkdir -p /app/.data && chown -R finnie:finnie /app/.data

USER finnie
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"
CMD ["python", "-m", "uvicorn", "src.core.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
