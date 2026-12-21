# Multi-stage production Dockerfile for Cadence FastAPI backend
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build
RUN apt-get update && apt-get install -y --no-install-recommends gcc libpq-dev && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip wheel --wheel-dir /wheels -r requirements.txt

FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/home/cadence/.local/bin:$PATH"

RUN groupadd --system cadence && useradd --system --gid cadence --create-home cadence \
    && mkdir -p /app/uploads/avatars && chown -R cadence:cadence /app

WORKDIR /app
COPY --from=builder /wheels /wheels
COPY requirements.txt .
RUN pip install --no-cache-dir --no-index --find-links=/wheels -r requirements.txt && rm -rf /wheels

COPY --chown=cadence:cadence app ./app
COPY --chown=cadence:cadence migrations ./migrations
COPY --chown=cadence:cadence alembic.ini ./alembic.ini
COPY --chown=cadence:cadence start.sh ./start.sh
RUN sed -i 's/\r$//' /app/start.sh && chown cadence:cadence /app/start.sh && chmod 755 /app/start.sh

USER cadence
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import os, urllib.request; port = os.environ.get('PORT', '8000'); urllib.request.urlopen(f'http://127.0.0.1:{port}/api/v1/health/live', timeout=3)"

CMD ["/app/start.sh"]
