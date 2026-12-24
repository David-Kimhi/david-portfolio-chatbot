FROM python:3.11-slim

# System deps (optional but useful)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app
ENV CHROMA_DIR=/app/data/chroma_store

# Install deps
COPY requirements-backend.txt .
RUN pip install --no-cache-dir -r requirements-backend.txt

# Copy backend code (and anything else you need under /app)
COPY backend ./backend

# The privacy page's text: the bot answers privacy questions from the same file
COPY web/src/privacy/en.md ./public/privacy.md

# Run backend tests during image build so build failures stop the pipeline early.
RUN pytest backend/tests

# Ensure the persistent Chroma and logs directories exist and are writable
RUN mkdir -p /app/data/chroma_store /app/logs && chmod -R 777 /app/data /app/logs || true

ENV LOG_DIR=/app/logs

EXPOSE 8000

# --proxy-headers: read the visitor's real IP from the reverse proxy (Caddy), so rate limits
# and analytics count each visitor separately instead of seeing one proxy IP.
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
