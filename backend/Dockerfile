FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/backend

RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates curl libgomp1 tesseract-ocr tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY backend/requirements.txt /app/backend/requirements.txt
RUN python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu "torch>=2.2" \
    && python -m pip install --no-cache-dir -r /app/backend/requirements.txt

RUN mkdir -p /tmp/spacy-models \
    && curl --fail --location --retry 4 --retry-all-errors \
      --output /tmp/spacy-models/en_core_web_sm-3.8.0-py3-none-any.whl \
      https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl \
    && echo "1932429db727d4bff3deed6b34cfc05df17794f4a52eeb26cf8928f7c1a0fb85  /tmp/spacy-models/en_core_web_sm-3.8.0-py3-none-any.whl" | sha256sum --check --strict \
    && python -m pip install --no-cache-dir /tmp/spacy-models/en_core_web_sm-3.8.0-py3-none-any.whl \
    && rm -rf /tmp/spacy-models

COPY backend/ /app/backend/
RUN groupadd --system app \
    && useradd --system --gid app --create-home app \
    && mkdir -p /app/backend/uploads/resumes \
    && chown -R app:app /app/backend/uploads

WORKDIR /app/backend
USER app

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3)" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
