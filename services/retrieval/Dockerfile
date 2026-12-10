FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1

COPY requirements/retrieval.txt /app/requirements.txt

RUN pip install --no-cache-dir -r requirements.txt

COPY services/retrieval /app/services/retrieval
COPY common /app/common

EXPOSE 8002

CMD ["python", "-m", "uvicorn", "services.retrieval.main:app", "--host", "0.0.0.0", "--port", "8002"]