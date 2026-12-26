FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

# Install security updates and base dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source and seed datasets
COPY app/ ./app/
COPY data/seed/ ./data/seed/

# Create runtime state directory and non-root user
RUN useradd -m -u 1001 appuser && \
    mkdir -p data/state && \
    chown -R appuser:appuser /app

USER appuser

EXPOSE 8080

# Cloud Run dynamically injects $PORT; default to 8080
CMD exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}
