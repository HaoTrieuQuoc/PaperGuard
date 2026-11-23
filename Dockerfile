# Stage 1: Build React frontend static bundle
FROM node:20-alpine AS web-builder
WORKDIR /web
COPY platform/web/package.json platform/web/package-lock.json ./
RUN npm ci
COPY platform/web/ ./
RUN npm run build

# Stage 2: Python backend + static UI runtime
FROM python:3.11-slim AS runtime

ARG TORCH_INDEX=https://download.pytorch.org/whl/cpu
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PAPERGUARD_HOST=0.0.0.0 \
    PAPERGUARD_PORT=8000 \
    PAPERGUARD_DATA_DIR=/data \
    PAPERGUARD_DEVICE=cpu \
    HF_HOME=/data/hf_cache

RUN apt-get update && apt-get install -y --no-install-recommends curl libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Heavy dependency layer (cached across code-only updates)
COPY platform/backend/requirements.txt ./platform/backend/requirements.txt
RUN pip install --no-cache-dir torch --index-url "${TORCH_INDEX}" \
    && pip install --no-cache-dir -r platform/backend/requirements.txt

# Lightweight application layer (rebuilds in seconds when code changes)
COPY platform/backend/configs ./platform/backend/configs
COPY platform/backend/src ./platform/backend/src
COPY platform/backend/scripts ./platform/backend/scripts
COPY platform/backend/run.py ./platform/backend/run.py
COPY --from=web-builder /web/dist ./platform/web/dist

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/api/health || exit 1

CMD ["python", "platform/backend/run.py"]
