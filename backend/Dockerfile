FROM python:3.13-slim-trixie AS nfs-client
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates cmake gcc libc6-dev make
# The trixie libnfs package still lacks the upstream decoder bound checks.
WORKDIR /build
RUN python -c "from urllib.request import urlretrieve; urlretrieve('https://codeload.github.com/sahlberg/libnfs/tar.gz/7306d5f9b8d3f3e7841628453132386812ca0ef3', 'libnfs.tar.gz')" \
    && echo '5d70f7f6a5ffe040f095b3fed2eab254793c78d3967ce2fd38863ff562fb6e8f  libnfs.tar.gz' | sha256sum -c - \
    && mkdir src && tar -xzf libnfs.tar.gz -C src --strip-components=1 \
    && cmake -S src -B build -DCMAKE_BUILD_TYPE=Release -DENABLE_TLS=OFF -DENABLE_NFS4_2=OFF \
       -DCMAKE_INSTALL_PREFIX=/opt/nfs -DCMAKE_INSTALL_LIBDIR=lib \
    && cmake --build build --parallel 2 && cmake --install build

FROM python:3.13-slim-trixie
LABEL org.opencontainers.image.version="1.16.2"
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
COPY --from=nfs-client /opt/nfs/lib/libnfs.so.18.1.0 /usr/local/lib/klm-libnfs.so
COPY --from=nfs-client /build/src/COPYING* /usr/local/share/licenses/libnfs/
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
RUN python -c "from app.services.audio_nfs import library; library()"
RUN mkdir -p /app/storage/sqlite /app/storage/logs /app/storage/images
EXPOSE 8000
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
