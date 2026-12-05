# Python 3.12 — same minor as every deployed Django project (parity over novelty).
# The patch level comes from this tag: docker-library builds CPython, so
# `apt upgrade` cannot bump it. Re-pull the base on patch days.
FROM python:3.12-slim

# Debian security updates — the floating base tag lags behind *-security.
RUN apt-get update && apt-get upgrade -y \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY . /app/

RUN chmod +x /app/start.sh

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev gcc \
    && rm -rf /var/lib/apt/lists/*

# Pinned in requirements.txt — do not upgrade pip/setuptools/wheel here.
RUN pip install --no-cache-dir -r requirements.txt

# collectstatic must run as production (DEBUG=False). No storage ARGs: v1 has no
# S3 and Whitenoise compiles static files into the image.
RUN SECRET_KEY=change-me-build-only-000000000000000000000000000000 \
    DEBUG=False \
    python manage.py collectstatic --noinput

EXPOSE 80

CMD ["./start.sh"]
