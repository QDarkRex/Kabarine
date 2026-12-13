FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /bot

# ffmpeg/ffprobe: compress oversized videos. gosu: drop root after fixing volume perms.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg gosu \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 1000 appuser

# install deps first for layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Shorts use a separate extractor so the TikTok pin stays independent.
COPY --from=denoland/deno:bin-2.9.8@sha256:b507583d3c68ba69f3ed2ce5969ae5b8b70f43421c781279c7aea06435263543 /deno /usr/local/bin/deno
COPY requirements-youtube.txt .
RUN python -m venv --without-pip /opt/kabarine-youtube \
    && python -m pip --python /opt/kabarine-youtube install --no-cache-dir -r requirements-youtube.txt
ENV KABARINE_YOUTUBE_PYTHON=/opt/kabarine-youtube/bin/python

COPY bot.py ./
COPY src/ ./src/
COPY cogs/ ./cogs/

# Container starts as root ONLY to make the mounted ./data writable, then immediately
# drops to the unprivileged 'appuser' for the actual bot process.
ENTRYPOINT ["/bin/sh", "-c", "mkdir -p /bot/data/downloads; chown -R appuser:appuser /bot/data 2>/dev/null || true; exec gosu appuser \"$@\"", "sh"]
CMD ["python", "bot.py"]
