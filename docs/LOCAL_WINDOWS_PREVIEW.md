# Local Windows Preview (Native Python)

This preview is for checking the dashboard and account-management UI on the developer's Windows PC. It does not deploy to Altare and does not access Production state. Docker Desktop is not required.

## Requirements

- Windows 10/11.
- Python 3.11 or newer (Python 3.11 is recommended), with the Python Launcher or python on PATH.
- PowerShell and internet access for the first Python dependency installation.

Install Python 3.11 if no runtime is available:

~~~powershell
winget install -e --id Python.Python.3.11
~~~

Close and reopen PowerShell after installation. Verify with `py -3.11 --version`.

## Start

Open PowerShell in the repository root and run:

~~~powershell
.\scripts\run-local.ps1
~~~

The script creates .venv-local/, installs the pinned Python dependencies, prompts for a local panel username and password, and creates the ignored .env.local file. Runtime state and the generated session secret are stored in data-local/.

Open http://127.0.0.1:8000 on this PC. The script also prints the PC's LAN IPv4 URLs, for example http://192.168.1.25:8000. Open one of those addresses from another device on the same Wi-Fi/LAN. Windows Defender Firewall may need to allow Python / TCP 8000 on Private networks.

To use another port:

~~~powershell
.\scripts\run-local.ps1 -Port 8080
~~~

## Logs and stop

~~~powershell
Get-Content .\.local-run\server.out.log -Wait
Get-Content .\.local-run\server.err.log -Wait
.\scripts\run-local.ps1 -Stop
~~~

The stop operation ends only the local Python panel process. It keeps data-local/ and .env.local, so Users, Sub Tokens and settings survive restarts.

To reset local test data deliberately, stop the panel and delete data-local/. Never point this preview at Production data.

## Important: preview-only mode

The native Windows runner sets XRAY_ENABLED=0, so no Xray Core binary is installed or started. The dashboard, Inbound cards, Users, editing, and subscription UI can be reviewed. Actual VLESS/VMess/Trojan/Shadowsocks traffic and public TLS/WebSocket ingress are not tested by this local preview; validate those separately in the deployment environment.
