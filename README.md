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

## Local Windows preview (without Docker)

Requirements: Windows 10/11, Python 3.11 or newer, PowerShell and internet access for the first dependency installation.

Install Python 3.11 if it is missing:

~~~powershell
winget install -e --id Python.Python.3.11
~~~

After installation, close and reopen PowerShell. You can verify it with `py -3.11 --version`.

From the repository root:

~~~powershell
.\scripts\run-local.ps1
~~~

On first run, the script creates an isolated .venv-local environment, installs requirements.txt, and asks for a local panel username and password. It stores credentials in the ignored .env.local file and panel state under data-local/.

Open http://127.0.0.1:8000 on this PC. The script also prints LAN IPv4 URLs so another device on the same Wi-Fi/LAN can view the panel. Windows Defender Firewall may need to allow Python / TCP 8000 on Private networks.

Useful commands:

~~~powershell
# View application output
Get-Content .\.local-run\server.out.log -Wait

# View errors
Get-Content .\.local-run\server.err.log -Wait

# Stop the local panel
.\scripts\run-local.ps1 -Stop
~~~

The stop command ends only the local panel process. It keeps data-local/ and .env.local, so test Users and settings survive restarts. To reset the local test data deliberately, stop the panel and delete data-local/.

This desktop preview intentionally sets XRAY_ENABLED=0: the dashboard, account management and subscription UI can be tested locally, but it does not start Xray or accept real proxy traffic. Public TLS/WebSocket ingress must be validated separately in the deployment environment.

## Safety

This repository is a staging workspace. The local runner does not deploy to Altare and does not access Production state. Never commit .env.local, data-local/, .venv-local/, .local-run/, Telegram bot tokens, credentials, private keys or generated runtime data.
