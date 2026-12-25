# Deploy OMIDIRAN2-Xray to Altare as a Docker App

This project is deployed to Altare through a built Docker image, not through Altare's GitHub-source App Hosting runtime.

## Image build and publishing

The GitHub Actions workflow runs the Python tests, builds the Docker image for `linux/amd64`, tests Xray API add/remove, tests VLESS WebSocket end-to-end, and starts the full panel container. Only after all checks pass on a push to `xray-migration` does it publish:

- `ghcr.io/omid56test2/omidiran2-xray:staging` (mutable staging tag)
- `ghcr.io/omid56test2/omidiran2-xray:sha-<commit>` (immutable commit tag)

Altare Docker Apps currently run `linux/amd64` images. Keep the image platform set to `linux/amd64`.

## First-time GitHub Container Registry access

GitHub Container Registry packages are private by default on first publish. The publishing workflow uses a repository Actions secret named `GHCR_PAT`.

Before the first image publish:

1. On the GitHub account that owns the image namespace (`omid56test2`), create a **Personal Access Token (classic)** with only the `write:packages` scope. GitHub documents that classic tokens are used for GHCR authentication.
2. In this repository, open **Settings → Secrets and variables → Actions → New repository secret**. Name it `GHCR_PAT` and paste the token value there. Never commit it or send it in chat.
3. Re-run the latest `Xray migration CI` workflow after saving the secret.

Choose one of these image visibility approaches:

1. **Public image:** after the first successful publish, open the `omidiran2-xray` package in GitHub → Package settings → Change visibility → Public. A public GHCR image can be pulled anonymously.
2. **Private image:** leave it private. In Altare's Docker App form, enable Private registry and enter GitHub username `omid56test2` plus a GitHub Personal Access Token (classic) with only `read:packages`. Enter the token directly into Altare; do not put it in this repository or send it in chat.

## Create the Altare Docker App

In `https://console.altare.gg`:

1. Open **Apps → New app → Docker image**.
2. Image: `ghcr.io/omid56test2/omidiran2-xray:staging`.
3. If the package is private, enable **Private registry** and configure the read-only registry login described above.
4. Select the exposed app port **8000**.
5. Set **Data folder** to **`/data`** so the panel state and generated secret survive image updates.
6. Leave **Start command** empty to use the image's own `CMD ["python", "main.py"]`.
7. Do not create additional public ports for Xray's internal API `10085` or private WebSocket listener `10001`; both bind to loopback inside the container.
8. Keep Telegram bot variables unset for the initial staging test. Do not copy production `gateway_state.json` or `gateway_secret.key` into staging.
9. Create the app in the required region and choose an appropriate size.

The image already sets `PORT=8000`, `DATA_DIR=/data`, `XRAY_ENABLED=1`, the Xray binary path, and the loopback-only Xray listeners. The panel's public HTTP/WebSocket entry point is port 8000.

## Updates

After a successful CI run publishes a new `staging` image, Altare can check the tag and redeploy automatically when **Update automatically** is enabled. Otherwise use **Redeploy** in the Docker App after a new image is published.

For a reproducible rollback, use the immutable `sha-<commit>` image tag instead of `staging`.

## Safety boundary

This creates a new staging Docker App only. It does not modify, restart, or migrate the existing production app. Do not direct production traffic to the staging app until the real Altare deployment has passed panel-login, persistence-across-redeploy, WebSocket client, quota, expiry, IP-limit, concurrency, and resource-load tests.
