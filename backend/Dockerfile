FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Copy source first so `pip install -e .` can find the `app` and `seeds` packages
COPY pyproject.toml ./
COPY app ./app
COPY seeds ./seeds

RUN pip install --upgrade pip && pip install .

# Railway / generic PaaS: bind to $PORT if provided, fallback to 8000 locally
ENV PORT=8000
EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
