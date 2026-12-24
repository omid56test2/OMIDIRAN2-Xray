# OMIDIRAN2-Xray staging image.
# Python keeps the management plane; Xray Core handles VLESS/WebSocket parsing
# and outbound proxying. Both Xray listeners are private loopback sockets.

FROM python:3.11-slim

ARG TARGETARCH
ARG XRAY_VERSION=v26.12.22

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates curl tzdata unzip \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# Download the official Xray release and verify the immutable SHA-256 digest.
RUN set -eux; \
    case "${TARGETARCH:-amd64}" in \
      amd64) \
        XRAY_ARCH="64"; \
        XRAY_SHA256="70d9c5eaee8950b117c1a00ee118ae1e65d3bfd4217c7447a4b37b0cb9d7d34e" ;; \
      arm64) \
        XRAY_ARCH="arm64-v8a"; \
        XRAY_SHA256="8285bb6947cd549abdee391ec022860bdf1230a410b4fc57bd2ecbedbe9c4bd6" ;; \
      *) echo "Unsupported TARGETARCH: ${TARGETARCH}"; exit 1 ;; \
    esac; \
    XRAY_URL="https://github.com/XTLS/Xray-core/releases/download/${XRAY_VERSION}/Xray-linux-${XRAY_ARCH}.zip"; \
    curl --fail --show-error --location --retry 3 "${XRAY_URL}" -o /tmp/xray.zip; \
    echo "${XRAY_SHA256}  /tmp/xray.zip" | sha256sum --check --status; \
    mkdir -p /usr/local/share/xray; \
    unzip -q /tmp/xray.zip -d /usr/local/share/xray; \
    test -x /usr/local/share/xray/xray; \
    install -m 0755 /usr/local/share/xray/xray /usr/local/bin/xray; \
    chmod -R a+rX /usr/local/share/xray; \
    rm -f /tmp/xray.zip

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TZ=Asia/Tehran \
    DATA_DIR=/data \
    PORT=8000 \
    XRAY_ENABLED=1 \
    XRAY_BINARY=/usr/local/bin/xray \
    XRAY_API_ADDR=127.0.0.1:10085 \
    XRAY_LISTEN_HOST=127.0.0.1 \
    XRAY_LISTEN_PORT=10001 \
    XRAY_WS_PATH=/vless \
    XRAY_WS_URL=ws://127.0.0.1:10001/vless \
    XRAY_LOCATION_ASSET=/usr/local/share/xray

WORKDIR /app

COPY requirements.txt ./
RUN python -m pip install --upgrade pip \
    && python -m pip install -r requirements.txt

COPY . .

RUN mkdir -p /data /tmp/omid-xray \
    && chmod 755 /data /tmp/omid-xray

EXPOSE 8000

# Use the platform-provided PORT instead of assuming it is always 8000.
HEALTHCHECK --interval=30s --timeout=5s --start-period=25s --retries=3 \
    CMD python -c "import os, urllib.request; p=os.environ.get('PORT','8000'); r=urllib.request.urlopen('http://127.0.0.1:'+p+'/health',timeout=3); raise SystemExit(0 if r.status == 200 else 1)"

CMD ["python", "main.py"]
