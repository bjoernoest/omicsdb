FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential pkg-config default-libmysqlclient-dev \
        ncbi-blast+ \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /omicsdb

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY . .

RUN useradd --system --no-create-home app && mkdir -p /appdata && chown app /appdata
USER app

EXPOSE 5000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/robots.txt', timeout=4)"

# WEB_CONCURRENCY (read by gunicorn) sets the worker count.
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--threads", "4", "--timeout", "120", \
     "--access-logfile", "-", "base_wsgi:application"]
