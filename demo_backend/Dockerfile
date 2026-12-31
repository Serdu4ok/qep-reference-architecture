FROM python:3.15-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Run as an unprivileged user; the package lives at /app/demo_backend
# so `python -m demo_backend` works from /app.
RUN useradd --create-home --uid 10001 demo
COPY --chown=demo:demo . ./demo_backend
USER demo

ENV DEMO_PROFILE=fast \
    DEMO_PORT=8000 \
    PYTHONUNBUFFERED=1

EXPOSE 8000

CMD ["python", "-m", "demo_backend"]
