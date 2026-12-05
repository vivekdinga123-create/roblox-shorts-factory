FROM python:3.11-slim-bookworm
ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 BLENDER_VERSION=4.5.17 BLENDER_BIN=/opt/blender/blender
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl xz-utils libx11-6 libxxf86vm1 libxfixes3 libxrender1 libxi6 libxkbcommon0 libsm6 libgl1 libegl1 libdbus-1-3 libfontconfig1 libfreetype6 libopenal1 libsndfile1 ffmpeg && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL "https://download.blender.org/release/Blender4.5/blender-${BLENDER_VERSION}-linux-x64.tar.xz" -o /tmp/blender.tar.xz \
 && mkdir -p /opt/blender-unpack /opt/blender \
 && tar -xJf /tmp/blender.tar.xz -C /opt/blender-unpack --strip-components=1 \
 && ln -s /opt/blender-unpack/blender /opt/blender/blender \
 && rm /tmp/blender.tar.xz
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY blender ./blender
RUN mkdir -p /app/outputs
ENV OUTPUT_DIR=/app/outputs RENDER_TIMEOUT=1800
EXPOSE 8080
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
