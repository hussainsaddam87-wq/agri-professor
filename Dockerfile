FROM python:3.11-slim

LABEL maintainer="RurTech for Aryans LLP"
LABEL description="AGRI PROFESSOR — Multilingual Farming AI"

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ /app/app/
COPY static/ /app/static/
COPY data/ /app/data/

ENV PYTHONUNBUFFERED=1
ENV KB_PATH=/app/data/knowledge_base.json

EXPOSE 5000

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--timeout", "300", "--worker-class", "gthread", "--threads", "4", "app.server:app"]
