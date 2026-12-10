FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1
ENV TESSERACT_CMD=/usr/bin/tesseract

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-eng \
    libgomp1 && \
    rm -rf /var/lib/apt/lists/*

COPY requirements/ingestion.txt /app/requirements.txt

RUN pip install --no-cache-dir -r requirements.txt

COPY services/ingestion /app/services/ingestion
COPY common /app/common

RUN mkdir -p /app/data/documents /app/data/processed

CMD ["python", "services/ingestion/index_documents.py"]