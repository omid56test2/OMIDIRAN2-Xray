# OMIDIRAN2-Xray image.
# Python manages users and panel state; Xray handles the four existing
# WebSocket inbounds. Telegram WEB proxy supports both the legacy official Go
# relay and the opt-in in-process FastAPI relay, each using a private official
# MTProxy backend. Both modes are selected by WEBPROXY_NATIVE_RELAY.

# Build the Telegram WEB relay from a pinned upstream revision. The relay is
# pure Go, so it can be cross-compiled for the target Linux architecture.
FROM --platform=$BUILDPLATFORM golang:1.26.5-bookworm AS tproxy-builder
ARG TARGETARCH
ARG TPROXY_COMMIT=c8adb8b7c6b7fc46c12ae3acb68be9070c26a8e8

RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /src/tproxy-server
RUN set -eux; \
    git init .; \
    git remote add origin https://github.com/telegramdesktop/tproxy-server.git; \
    git fetch --depth 1 origin "${TPROXY_COMMIT}"; \
    git checkout --detach FETCH_HEAD; \
    go test ./...; \
    mkdir -p /out; \
    CGO_ENABLED=0 GOOS=linux GOARCH="${TARGETARCH}" \
      go build -trimpath -ldflags="-s -w" -o /out/tproxy-server ./cmd/tproxy-server

# The upstream MTProxy Makefile currently targets x86_64. Keep the application
# image buildable on other architectures, but install an explicit fail-fast
# stub there so WEB proxy mode cannot silently start without its backend.
FROM --platform=$TARGETPLATFORM debian:bookworm-slim AS mtproxy-builder
ARG TARGETARCH
ARG MTPROXY_COMMIT=f36d8af769ffaeac36978d38c2c0f6d1104c2137
ARG MTPROXY_SHA256=919795c416b870670841a21d1930ad97a24c7b84b9eb8c6f9e3de32f2fdf4655

RUN set -eux; \
    mkdir -p /out; \
    if [ "${TARGETARCH}" = "amd64" ]; then \
      apt-get update; \
      apt-get install -y --no-install-recommends ca-certificates curl build-essential util-linux libssl-dev zlib1g-dev; \
      useradd --system --no-create-home --shell /usr/sbin/nologin mtproxy; \
      curl --fail --show-error --location --retry 3 --proto '=https' --proto-redir '=https' --tlsv1.2 \
        "https://github.com/TelegramMessenger/MTProxy/archive/${MTPROXY_COMMIT}.tar.gz" -o /tmp/MTProxy.tar.gz; \
      echo "${MTPROXY_SHA256}  /tmp/MTProxy.tar.gz" | sha256sum --check --status; \
      mkdir -p /src/MTProxy; \
      tar -C /src/MTProxy --strip-components=1 -xzf /tmp/MTProxy.tar.gz; \
      chown -R mtproxy:mtproxy /src/MTProxy; \
      runuser -u mtproxy -- make -C /src/MTProxy -j"$(nproc)"; \
      test -x /src/MTProxy/objs/bin/mtproto-proxy; \
      install -m 0755 /src/MTProxy/objs/bin/mtproto-proxy /out/mtproto-proxy; \
      rm -rf /var/lib/apt/lists/* /tmp/MTProxy.tar.gz /src/MTProxy; \
    else \
      printf '%s\\n' '#!/bin/sh' 'echo "Telegram WEB proxy requires an x86_64 runtime for the official MTProxy backend." >&2' 'exit 127' > /out/mtproto-proxy; \
      chmod 0755 /out/mtproto-proxy; \
    fi

FROM python:3.11-slim-bookworm

ARG TARGETARCH
ARG XRAY_VERSION=v26.12.22

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates curl tzdata unzip nginx bash iproute2 libssl3 zlib1g \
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

COPY --from=tproxy-builder /out/tproxy-server /usr/local/bin/tproxy-server
COPY --from=mtproxy-builder /out/mtproto-proxy /usr/local/bin/mtproto-proxy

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
    XRAY_LOCATION_ASSET=/usr/local/share/xray \
    WEBPROXY_ENABLED=1

WORKDIR /app

COPY requirements.txt ./
RUN python -m pip install --upgrade pip \
    && python -m pip install -r requirements.txt

COPY . .
COPY scripts/run-container.sh /usr/local/bin/run-container.sh

RUN chmod 0755 /usr/local/bin/tproxy-server /usr/local/bin/mtproto-proxy \
    && chmod 0755 /usr/local/bin/run-container.sh \
    && mkdir -p /data /tmp/omid-xray /run/nginx \
    && chmod 755 /data /tmp/omid-xray

EXPOSE 8000

# The public health check goes through the same gateway path users reach.
HEALTHCHECK --interval=30s --timeout=5s --start-period=45s --retries=3 \
    CMD python -c "import os, urllib.request; p=os.environ.get('PORT','8000'); r=urllib.request.urlopen('http://127.0.0.1:'+p+'/health',timeout=3); raise SystemExit(0 if r.status == 200 else 1)"

CMD ["/usr/local/bin/run-container.sh"]
