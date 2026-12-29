FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PG02_DB_PATH=/app/storage/pg_onboarding.db \
    LLM_MODEL="" \
    LANGFUSE_TRACING_ENABLED=false \
    LANGSMITH_TRACING=false \
    LANGCHAIN_TRACING_V2=false

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --create-home --uid 10001 appuser \
    && mkdir /app/storage \
    && chown appuser:appuser /app/storage

COPY --chown=appuser:appuser app ./app
COPY --chown=appuser:appuser config ./config
COPY --chown=appuser:appuser knowledge_base ./knowledge_base
COPY --chown=appuser:appuser knowledge_base_second ./knowledge_base_second
COPY --chown=appuser:appuser data/*.csv ./data/

USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os; from urllib.request import urlopen; urlopen('http://127.0.0.1:' + os.getenv('PORT', '8000') + '/health', timeout=3).read()" || exit 1
CMD ["python", "-m", "app.container_start"]
