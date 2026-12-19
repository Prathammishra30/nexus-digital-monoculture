# Hardened multi-stage image for NEXUS API (non-root, minimal runtime)
FROM python:3.14-slim AS builder
WORKDIR /build
COPY requirements-phase4a.lock .
RUN python -m pip install --no-cache-dir --prefix=/install -r requirements-phase4a.lock

FROM python:3.14-slim AS runtime
LABEL org.opencontainers.image.title="nexus-backend" \
      org.opencontainers.image.description="NEXUS for Co-operative Banks API (synthetic default)" \
      org.opencontainers.image.licenses="MIT"
RUN groupadd -g 10001 nexus && useradd -u 10001 -g nexus -s /usr/sbin/nologin -M nexus
WORKDIR /app
COPY --from=builder /install /usr/local
COPY --chown=nexus:nexus backend backend
COPY --chown=nexus:nexus nexus_domain nexus_domain
COPY --chown=nexus:nexus discovery_engine discovery_engine
COPY --chown=nexus:nexus ai_engine ai_engine
COPY --chown=nexus:nexus risk_engine risk_engine
COPY --chown=nexus:nexus graph graph
COPY --chown=nexus:nexus datasets/samples datasets/samples
COPY --chown=nexus:nexus config config
COPY --chown=nexus:nexus research/oracle/results research/oracle/results
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=demo \
    EXECUTION_MODE=PUBLIC_DEMO \
    AUTH_MODE=demo \
    NEXUS_PLANNER=offline \
    NEXUS_STATE_DIR=/tmp/nexus
USER 10001:10001
STOPSIGNAL SIGTERM
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=3)"]
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log", "--no-proxy-headers"]
