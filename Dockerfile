FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir /app/data && chown 10001:10001 /app/data
USER 10001:10001

HEALTHCHECK --interval=5s --timeout=3s \
    CMD python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/health')"