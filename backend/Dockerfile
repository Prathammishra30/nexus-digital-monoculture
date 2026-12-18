FROM python:3.14-slim
WORKDIR /app
COPY requirements-phase4a.lock .
RUN pip install --no-cache-dir -r requirements-phase4a.lock
COPY backend backend
COPY nexus_domain nexus_domain
COPY discovery_engine discovery_engine
COPY ai_engine ai_engine
COPY risk_engine risk_engine
COPY graph graph
COPY datasets/samples datasets/samples
COPY config config
COPY research/oracle/results research/oracle/results
ENV PYTHONDONTWRITEBYTECODE=1 APP_ENV=demo EXECUTION_MODE=PUBLIC_DEMO NEXUS_PLANNER=offline NEXUS_STATE_DIR=/tmp/nexus
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--no-proxy-headers"]
