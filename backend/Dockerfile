FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# "." for SQLite; ".[postgres]" for the Postgres override.
ARG INSTALL_SPEC=.

COPY pyproject.toml alembic.ini ./
COPY app/ ./app/
COPY alembic/ ./alembic/
RUN pip install --no-cache-dir "$INSTALL_SPEC"

COPY docker-entrypoint.sh ./

RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /data \
    && chown -R appuser:appuser /data /app
USER appuser

ENV DATABASE_URL=sqlite:////data/app.db \
    EVIDENCE_STORAGE_DIR=/data/evidence
VOLUME ["/data"]

EXPOSE 9000
ENTRYPOINT ["sh", "./docker-entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "9000"]
