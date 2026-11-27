# Installation & Configuration Guide

Commands are given for **PowerShell (Windows)** and **bash (Linux/macOS/WSL)** where they differ.

## 1. Prerequisites

| Tool | Version | Needed for |
|---|---|---|
| Docker Desktop / Docker Engine + Compose v2 | 24+ | everything (allocate ≥ 4 GB RAM to Docker) |
| Git | any | cloning |
| Python | 3.12+ | backend development & tests (optional) |
| Node.js | 22 LTS (24 works) | frontend development & tests (optional) |

## 2. Get the code and configure

```bash
git clone https://github.com/abhaygandotrx/capstone-project.git
cd capstone-project
cp .env.example .env                     # PowerShell: Copy-Item .env.example .env
```

Generate secrets and put them in `.env`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"                                  # JWT_SECRET_KEY
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"      # TOKEN_ENCRYPTION_KEY
```

Also change `BOOTSTRAP_ADMIN_PASSWORD` — that account is created on first start.

## 3. Start the core stack

```bash
docker compose up -d --build
docker compose ps            # all services should become "healthy"
```

| URL | |
|---|---|
| http://localhost:8080 | Dashboard |
| http://localhost:8000/docs | API (OpenAPI/Swagger) |

## 4. GitHub integration

### 4.1 Connect a repository

Dashboard → **Repositories → Connect repository** → enter `owner/name` or the GitHub URL.

- **Public repositories** work without a token (GitHub allows 60 unauthenticated API calls/hour per IP;
  responses are cached for 60 s).
- **Private repositories** need a token. Create a *fine-grained personal access token* at
  GitHub → Settings → Developer settings → Fine-grained tokens:
  - Repository access: *only the repositories you connect*
  - Permissions: **Contents: Read**, **Metadata: Read**, and **Webhooks: Read and write** if you want AutoOps
    to register the webhook for you.
  - Paste it into the token field. It is validated against GitHub, encrypted with `TOKEN_ENCRYPTION_KEY`
    and never returned by the API or written to logs.
- Alternatively set `GITHUB_TOKEN` in `.env` as a platform-wide fallback.

After connecting, AutoOps shows the **webhook payload URL and secret once**. Copy the secret then — it is
stored encrypted and can only be replaced (Repository page → *Rotate secret*), not displayed again.

### 4.2 Receive webhooks on a local machine

GitHub cannot call `localhost`. Use the bundled [smee.io](https://smee.io) relay:

1. Open https://smee.io/new and copy the channel URL.
2. In `.env` set `SMEE_URL=<channel URL>` and `PUBLIC_API_URL=<channel URL>` (so the UI shows the URL GitHub must call).
3. Start the relay:
   ```bash
   docker compose up -d backend                     # if not running
   docker compose --profile webhooks up -d smee
   ```
4. In GitHub → repository → Settings → Webhooks → *Add webhook*:
   payload URL = channel URL, content type `application/json`, secret = the AutoOps secret,
   events = *Just the push event*. GitHub immediately sends a `ping`; the repository page shows **Webhook active**.

With a token that has *Webhooks: read and write*, click **Register on GitHub** instead of step 4.

### 4.3 What a push does

1. `POST /api/v1/webhooks/github` verifies `X-Hub-Signature-256` (HMAC-SHA256 of the raw body, constant-time
   compare). Invalid signatures → `401`, audited.
2. The `X-GitHub-Delivery` ID is stored with a unique constraint — retries and *Redeliver* never run twice.
3. Every application tracking the pushed branch with *trigger on push* enabled gets a pipeline run.
   A unique `application:commit` key prevents a second run for the same commit even across different deliveries.
4. The run is dispatched to the Celery worker, which starts it in Jenkins (CI/CD milestone). If Jenkins is not
   configured the run is marked **Not run** (`error`) with the reason — it is never reported as a success or a
   failed build.

## 5. Running the tests

See [README › Running tests](../README.md#running-tests). On Windows use `127.0.0.1` rather than `localhost`
in database URLs from the host.

## 6. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `Repository or branch not found (private repositories need an access token)` | Add a token with *Contents: read* for that repository |
| `GitHub API rate limit reached` | Unauthenticated limit (60/h). Configure a token |
| Webhook deliveries show `401` in GitHub | Secret mismatch — rotate the secret in AutoOps and paste the new one into GitHub |
| Webhook delivered but "No application tracks branch" | The application's deployment branch differs from the pushed branch |
| Dashboard shows `502` after restarting the backend | Fixed: nginx re-resolves the backend through Docker DNS every 10 s |
| `Too many requests` on sign-in | 10 *failed* sign-ins per minute per IP; wait a minute |
