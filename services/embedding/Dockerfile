FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1
ENV FASTEMBED_CACHE_PATH=/app/model_cache
ENV MODEL_THREADS=2

RUN apt-get update && \
    apt-get install -y --no-install-recommends libgomp1 && \
    rm -rf /var/lib/apt/lists/*

COPY requirements/embedding.txt /app/requirements.txt

RUN pip install --no-cache-dir -r requirements.txt

COPY services/embedding /app/services/embedding
COPY common /app/common

RUN mkdir -p /app/model_cache

EXPOSE 8001

CMD ["python", "-m", "uvicorn", "services.embedding.main:app", "--host", "0.0.0.0", "--port", "8001"]