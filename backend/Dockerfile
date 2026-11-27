# syntax=docker/dockerfile:1.7
# ── Stage 1: build wheels (compilers stay out of the runtime image) ──
FROM python:3.12.8-slim-bookworm AS builder
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1
WORKDIR /build
COPY requirements.txt .
RUN pip wheel --wheel-dir /wheels -r requirements.txt

# ── Stage 2: minimal runtime ──
FROM python:3.12.8-slim-bookworm AS runtime
LABEL org.opencontainers.image.title="autoops-backend" \
      org.opencontainers.image.description="AutoOps AI API and background worker" \
      org.opencontainers.image.source="https://github.com/your-org/autoops-ai"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    FORWARDED_ALLOW_IPS=127.0.0.1
# FORWARDED_ALLOW_IPS: only trust X-Forwarded-For from these proxies (overridden per deployment).

RUN groupadd --system --gid 10001 autoops \
 && useradd --system --uid 10001 --gid autoops --home-dir /app --shell /usr/sbin/nologin autoops

WORKDIR /app
COPY --from=builder /wheels /wheels
RUN pip install --no-index --find-links=/wheels /wheels/* && rm -rf /wheels

COPY --chown=autoops:autoops alembic.ini ./
COPY --chown=autoops:autoops migrations ./migrations
COPY --chown=autoops:autoops app ./app

USER 10001:10001
EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4).status == 200 else 1)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2", "--proxy-headers"]
