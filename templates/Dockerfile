FROM python:3.12-slim

WORKDIR /app

# curl is only needed for the docker-compose healthcheck.
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Run as an unprivileged user.
RUN useradd --create-home --uid 10001 qep
COPY --chown=qep:qep . .
USER qep

ENV ROOT_PATH=/app \
    ENV=dev \
    QEP_SERVICE_PORT=5000 \
    LOG_LEVEL=INFO \
    PYTHONUNBUFFERED=1

EXPOSE 5000

CMD ["python", "app.py"]
