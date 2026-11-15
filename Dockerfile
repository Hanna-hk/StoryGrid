# One image that runs the whole program: website + server + database.
#   docker build -t kleiner-bold .
#   docker run -p 8080:8000 -v kb-data:/data kleiner-bold      ->  http://localhost:8080

# ---- Stage 1: build the website ----
FROM node:20-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---- Stage 2: the server, with the website inside ----
FROM python:3.12-slim

# libgl1 + libglib2.0-0: needed by the OCR library. Fonts: used when drawing post images.
# FFmpeg is bundled in the imageio-ffmpeg Python package, so it is not installed here.
RUN apt-get update \
 && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 fonts-liberation fonts-dejavu-core \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/main.py ./
COPY backend/app ./app
COPY backend/scripts ./scripts
COPY --from=web /web/dist ./static

# Everything the program saves (database, uploads, generated posts) lives in /data.
ENV CONTENT_HUB_DB=/data/content_hub.db \
    CONTENT_HUB_STORAGE=/data/storage \
    PYTHONUNBUFFERED=1
VOLUME /data
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
