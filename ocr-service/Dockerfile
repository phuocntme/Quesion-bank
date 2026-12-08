FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    OMP_NUM_THREADS=2 \
    ORT_INTRA_OP_NUM_THREADS=2 \
    OCR_MODELS_DIR=/root/.cache/ocr_models

RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-vie \
    tesseract-ocr-eng \
    libgl1 \
    libglib2.0-0 \
    libgomp1 \
    curl \
    && curl -fsSL -o /usr/share/tesseract-ocr/5/tessdata/vie.traineddata \
       https://github.com/tesseract-ocr/tessdata_best/raw/main/vie.traineddata \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --upgrade pip \
    && pip install -r /app/requirements.txt

COPY pyproject.toml /app/pyproject.toml
COPY app /app/app
COPY static /app/static
COPY tests /app/tests

RUN mkdir -p /app/runs /root/.cache/ocr_models

EXPOSE 8090

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8090"]
