# Local Windows Preview

This preview is only for visual and interaction checks on the developer's Windows PC. It does not deploy to Altare and does not touch Production.

## Requirements

- Windows 10/11 with Docker Desktop installed and running in Linux-container mode.
- PowerShell.
- Internet access during the first Docker build (the Dockerfile installs Python dependencies and downloads the pinned Xray Core release).

## Start

Open PowerShell in the repository root and run:

~~~powershell
.\scripts\run-local.ps1
~~~

On first run, the script asks for a local panel username and password. It creates an ignored .env.local file and stores the panel state under data-local/. Both are local-only and must not be committed.

The script builds the Docker image locally, starts the panel on port 8000 and waits for /health before opening the browser.

Open http://127.0.0.1:8000 on the same PC. The script also prints the PC's LAN IPv4 URLs, for example http://192.168.1.25:8000. Open one of those addresses from another device on the same Wi-Fi/LAN. Windows Defender Firewall may need to allow Docker Desktop / TCP 8000 on Private networks.

Only the panel port is published. Xray's API and private WebSocket listeners stay inside the container on loopback. Local Inbound cards use the request host but the preview itself is HTTP; use it for panel layout and account-management testing, not as a substitute for public TLS/WebSocket ingress validation.

## Logs and stop

~~~powershell
docker logs -f omidiran2-local
.\scripts\run-local.ps1 -Stop
~~~

The stop operation removes only the local test container. It keeps data-local/ and .env.local, so Users, Sub Tokens and settings survive rebuilds and restarts.

To reset the local test data deliberately, stop the container and delete data-local/. Never point this script at Production data.
