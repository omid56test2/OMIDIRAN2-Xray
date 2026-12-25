#!/usr/bin/env bash
set -euo pipefail

APP_REPO="https://github.com/omid56test2/OMIDIRAN2-Xray.git"
APP_BRANCH="xray-migration"
XRAY_VERSION="v26.12.22"

echo "[install] Preparing OMIDIRAN2-Xray for Pelican..."
apt-get update
apt-get install -y --no-install-recommends ca-certificates curl git unzip
rm -rf /var/lib/apt/lists/*

mkdir -p /mnt/server
cd /mnt/server

# Never overwrite an existing server installation or its data.
if [[ -e /mnt/server/main.py || -e /mnt/server/.git ]]; then
  echo "[install] An existing app is already present in /mnt/server; refusing to overwrite it."
  exit 10
fi

git clone --depth 1 --single-branch --branch "${APP_BRANCH}" "${APP_REPO}" /mnt/server
cd /mnt/server

python -m venv /mnt/server/.venv
/mnt/server/.venv/bin/python -m pip install --upgrade pip
/mnt/server/.venv/bin/python -m pip install --no-cache-dir -r /mnt/server/requirements.txt

case "$(uname -m)" in
  x86_64|amd64)
    XRAY_ARCH="64"
    XRAY_SHA256="70d9c5eaee8950b117c1a00ee118ae1e65d3bfd4217c7447a4b37b0cb9d7d34e"
    ;;
  aarch64|arm64)
    XRAY_ARCH="arm64-v8a"
    XRAY_SHA256="8285bb6947cd549abdee391ec022860bdf1230a410b4fc57bd2ecbedbe9c4bd6"
    ;;
  *)
    echo "[install] Unsupported CPU architecture: $(uname -m)"
    exit 11
    ;;
esac

XRAY_URL="https://github.com/XTLS/Xray-core/releases/download/${XRAY_VERSION}/Xray-linux-${XRAY_ARCH}.zip"
mkdir -p /mnt/server/bin /mnt/server/data /tmp/omid-xray
curl --fail --show-error --location --retry 3 "${XRAY_URL}" -o /tmp/xray.zip
echo "${XRAY_SHA256}  /tmp/xray.zip" | sha256sum --check
unzip -q /tmp/xray.zip -d /mnt/server/bin
test -x /mnt/server/bin/xray
chmod 0755 /mnt/server/bin/xray
chmod 0755 /mnt/server/pelican/start.sh
rm -f /tmp/xray.zip

echo "[install] Python dependencies and verified Xray Core are ready."
echo "[install] Application branch: ${APP_BRANCH}; Xray: ${XRAY_VERSION}"
exit 0
