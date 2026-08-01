FROM python:3.11-slim

# Security: non-root user
RUN groupadd -r krushi && useradd -r -g krushi -d /app -s /sbin/nologin krushi

WORKDIR /app
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# Install dependencies first (cached layer)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Change ownership to non-root user
RUN chown -R krushi:krushi /app

USER krushi

EXPOSE 8080

# Health check that does NOT load the model
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/health')" || exit 1

# Use server_hardened.py (not the old server.py)
CMD ["sh", "-c", "uvicorn factory.server_hardened:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1 --timeout-keep-alive 30"]
