# Office Hours deployment guide

## 1. Project overview

The Django service exposes GET /health and uses PostgreSQL for readiness. Django templates and WhiteNoise share this service. A4 covers configuration, A5 covers the bootstrap and A6 covers fresh-clone verification. The project budget is zero additional service charges. PM approval is required before incurring costs.

## 2. Requirements

Use Docker with Compose v2 supporting profiles and `up --wait`. The local instructions use PowerShell 7. The backend image uses Python 3.12 slim and pip. PostgreSQL uses the 16 Alpine image. requirements.txt specifies Django 5.2 LTS, psycopg 3, dj-database-url 3, WhiteNoise 6 and Gunicorn 23. Direct dependency versions are pinned in requirements.txt.

## 3. Local setup

From a fresh clone of the application repository, enter the directory containing docker-compose.yml. Follow [the local configuration steps](README.md#fresh-clone) to prepare .env and .env.postgres privately. Keep the database file restricted to POSTGRES_ entries. Both files are ignored. The Docker build allows only the application source, manage.py and requirements.txt.

```powershell
docker compose --profile postgres up -d --wait
docker compose --profile postgres --profile fullstack build backend
docker compose --profile postgres --profile fullstack run --rm backend python manage.py migrate --noinput
docker compose --profile postgres --profile fullstack up -d --wait backend
```

The database-only profile supports native development through localhost and the published database port. A native process must receive its own environment with a host-accessible DATABASE_URL. The containerized backend uses the Compose service hostname and internal database port. The local health probe requires the loopback address in ALLOWED_HOSTS.

## 4. Environment variables

These are server-side settings. Compose reads .env for interpolation and supplies the backend runtime environment. DevOps supplies deployed settings separately.

| Name | Consumer and purpose | Sensitivity | Required |
| --- | --- | --- | --- |
| DJANGO_SECRET_KEY | Django signing | Secret | Yes |
| DATABASE_URL | Django PostgreSQL connection, including SSL settings | Secret | Yes |
| ALLOWED_HOSTS | Django permitted hostnames, comma-separated | Public | Yes |
| DEBUG | Django debugging, disabled by default | Public | Optional |
| CSRF_TRUSTED_ORIGINS | Django additional trusted browser origins | Public | Optional |
| N8N_SHARED_SECRET | Django intake bearer secret | Secret | Optional for simulation. Required to enable callback intake. |
| PORT | Gunicorn binding and local HTTP probe | Public | Yes for server |
| POSTGRES_USER | Local database bootstrap role | Internal | Local only |
| POSTGRES_DB | Local database name | Internal | Local only |
| POSTGRES_PASSWORD | Local database bootstrap password | Secret | Local only |
| POSTGRES_PORT | Compose loopback port mapping | Public | Local only |

Django checks required configuration before serving and reports missing names. Gunicorn requires PORT at startup. No browser variables or cross-origin API are required for this same-origin application.

## 5. Database

Local PostgreSQL data persists in pg_data. The planned deployment uses Neon PostgreSQL Free Tier with SSL required in the provider URL. The initial schema uses Django's bundled migrations for authentication, content types and sessions. The portal migrations add course sections, channel policies, conversations, messages, reservations and audit history. Seed a fictional course only on a local database using the [demo instructions](README.md#run-the-instructor-demo). Run `python manage.py expire_records` as a scheduled task only after retention policy approval. The command clears aged message bodies and drafts and removes aged audit events.

The migration command is `python manage.py migrate --noinput`. Use a fresh isolated Compose project with an empty volume for release verification. Run it twice and verify the second pass has no pending migrations. Use additive migrations and preserve previously applied migration files. Notify DevOps before schema changes.

## 6. Build and verification

Use the local build from section 3. Run this sequence on an isolated test database. Django tests require a local role able to create a test database.

```powershell
docker compose --profile postgres --profile fullstack run --rm backend python manage.py check
docker compose --profile postgres --profile fullstack run --rm backend python manage.py makemigrations --check --dry-run
docker compose --profile postgres --profile fullstack run --rm backend python manage.py migrate --noinput
docker compose --profile postgres --profile fullstack run --rm backend python manage.py migrate --noinput
docker compose --profile postgres --profile fullstack run --rm backend python manage.py test office_hours
docker compose --profile postgres --profile fullstack up -d --wait backend
docker compose --profile postgres --profile fullstack ps
```

Confirm both services report healthy. The backend probe requires HTTP 200 from /health. The Django tests exercise a real query and a simulated database outage. The Linux workflow uses disposable resources on PRs to dev or main. The workflow verifies the Compose build and the published health endpoint on a disposable runner.

## 7. Deployment

The planned target is a single Render Free web service using the application root and Dockerfile. The image starts Gunicorn with `gunicorn office_hours.wsgi:application --bind 0.0.0.0:$PORT`. Set the Render health path to /health. DevOps must arrange a controlled migration step against the intended database before serving dependent features. The image does not run migrations automatically. Compose is for local work and CI. Django renders the portal with templates and embedded styles. Run static collection if packaged assets are introduced.

## 8. External services

Only PostgreSQL is needed for the local simulation. The authenticated `POST /api/intake/` endpoint accepts the normalized intake fields described in the [draft message contracts](docs/architecture/api-contracts.md). Keep the bearer secret empty for the demo. The endpoint is for trusted workflow intake. Provider verification and real dispatch remain separate work. The intake reserves Gmail OAuth and API for threaded replies, Meta WhatsApp Business Cloud for inbound service replies, Groq Free for drafting, self-hosted n8n with persistent local SQLite for transport, and ngrok for development callbacks. Confirm free allowances, webhook ownership and data terms before integration. Keep the n8n editor private. Add each integration's actual settings to the template and this guide when implemented. Hold work on quota exhaustion. Paid fallback requires prior PM approval.

## 9. Troubleshooting

- **Missing variable or placeholder** — check the named fields in the private runtime files. Keep values out of tickets and screenshots.
- **Unhealthy database** — inspect the Compose service state, local port conflicts and whether the initial volume used matching database settings. Preserve existing data while diagnosing.
- **HTTP 400** — check the request hostname against ALLOWED_HOSTS. For the local probe, allow the loopback address.
- **HTTP 503** — check connectivity from the backend, the database service hostname and the SSL mode on hosted connections.
- **Missing CI checks** — verify the workflow is under the repository root and the PR targets dev or main. Record the first redacted error and reproduce it locally on the feature branch.
