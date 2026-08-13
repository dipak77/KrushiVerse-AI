FROM python:3.11-slim

# MWF Phase 6: hardened infer image for Cloud Run (internal ingress recommended)
# Security: non-root user
RUN groupadd -r krushi && useradd -r -g krushi -d /app -s /sbin/nologin krushi

WORKDIR /app
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONPATH=/app
# Fail closed when ENV=production and secrets are still changeme-*
ENV ENV=production
ENV MINI_MODEL_VERSION=production
ENV MINI_MODEL_STAGE=sft

# Install dependencies first (cached layer)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code (exclude large data via .dockerignore when present)
COPY . .

# Change ownership to non-root user
RUN chown -R krushi:krushi /app

USER krushi

EXPOSE 8080

# Health check that does NOT load the model
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/health')" || exit 1

# Hardened internal service only — set INTERNAL_KEY + ADMIN_SECRET at runtime
# serve.infer.app is an alias of factory.server_hardened (same routes)
CMD ["sh", "-c", "uvicorn serve.infer.app:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1 --timeout-keep-alive 30"]
