# Why: python:3.12-slim keeps the image small. We use psycopg[binary] (psycopg3)
# which bundles libpq, so no system build tooling is required at all — faster,
# leaner builds. The same image runs in dev and prod; behaviour is driven purely
# by environment variables (12-factor).
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install dependencies first so this layer is cached across code changes.
COPY requirements.txt .
RUN pip install --no-cache-dir --retries 8 --timeout 180 -r requirements.txt

COPY . .

# Run as a non-root user — defence in depth.
RUN chmod +x entrypoint.sh \
    && adduser --disabled-password --gecos "" appuser \
    && chown -R appuser /app
USER appuser

EXPOSE 8000

ENTRYPOINT ["./entrypoint.sh"]
# Default (prod-shaped) command; dev compose overrides this to add --reload.
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3"]
