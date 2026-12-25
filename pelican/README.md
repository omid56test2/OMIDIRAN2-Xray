# Pelican staging setup

This directory provides an importable Pelican Egg for a **separate staging server**.

## Import and create the staging server

1. In Pelican Admin, open **Eggs → Import** and import `egg-omidiran2-xray.json`.
2. Create a **new server** and select **OMID-IRAN Panel (Xray Staging)**. Do not modify or reuse the production server.
3. Select the **Pelican Python 3.11** Docker image and assign one primary allocation for the panel's HTTP port.
4. Run the installation, then start the new server.
5. The app's persistent state is stored in `/home/container/data`.

The install script clones branch `xray-migration`, creates a Python virtual environment, installs requirements, and downloads Xray Core v26.12.22 with an architecture-specific SHA-256 check.

## Network and safety

- Expose only the assigned HTTP allocation.
- Do **not** add public allocations for Xray API port `10085` or private WebSocket listener port `10001`; both bind to loopback.
- Keep this instance separate from production. Do not copy production `gateway_state.json`, `gateway_secret.key`, or bot tokens.
- Set a new staging admin password. Leave Telegram bot variables unset until the web panel and VLESS tests are complete.
- The staging Egg intentionally does not copy production runtime state.

## Source

The Egg installs the `xray-migration` branch from this repository. The generic Dockerfile remains unchanged for standard Docker/PaaS hosting.
