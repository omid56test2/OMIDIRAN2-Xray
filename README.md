# OMIDIRAN2-Xray

A staging-first FastAPI control panel backed by Xray Core.

## Current Inbound model

The panel exposes exactly four system-managed, read-only WebSocket Inbounds:

- VLESS + WebSocket
- VMess + WebSocket
- Trojan + WebSocket
- Shadowsocks + WebSocket (classic AEAD)

One logical User may be assigned any combination of those profiles. Each profile keeps its own protocol credential, while the User shares a single Sub Token, subscription URL, quota, expiry, IP limit, speed limit and custom Xray Stats UID. The subscription URL returns all active profiles in one client-importable subscription.

The Groups management page is not part of the current dashboard. Legacy group data and API endpoints are retained for backward compatibility.

## Local Windows preview

Requirements: Windows 10/11, Docker Desktop running in Linux-container mode, PowerShell and internet access for the first image build.

From the repository root:

~~~powershell
.\scripts\run-local.ps1
~~~

On first run, the script asks for a local panel username and password. It writes them to the ignored `.env.local` file, builds `omidiran2-local:dev`, and starts a local container with its own persistent `data-local/` folder.

Open `http://127.0.0.1:8000` on this PC. The script also prints LAN IPv4 URLs so another device on the same Wi-Fi/LAN can view the panel. Windows Defender Firewall may need to allow Docker Desktop / TCP 8000 on Private networks.

Useful commands:

~~~powershell
docker logs -f omidiran2-local
.\scripts\run-local.ps1 -Stop
~~~

The stop command removes only the local test container. It keeps `data-local/` and `.env.local`, so test Users and settings survive restarts. To reset the local test data deliberately, stop the container and delete `data-local/`.

## Safety

This repository is a staging workspace. The local runner does not deploy to Altare and does not access Production state. Never commit `.env.local`, `data-local/`, Telegram bot tokens, credentials, private keys or generated runtime data.

Only the panel port is published. Xray's API and private WebSocket listeners remain inside the container on loopback.
