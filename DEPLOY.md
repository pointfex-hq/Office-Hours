# DEPLOY.md — Office Hours (Pointfex Deployment & Operations Guide)

## 1. Project Overview
- **Name**: Office Hours (Personal AI Work Clone — WhatsApp & Email Automation)
- **Team**: Team Argon
- **Backend Stack**: Django 5.1, Django REST Framework 3.15, Gunicorn, PyJWT, bcrypt, cryptography (Fernet)
- **Database**: PostgreSQL 16

## 2. Requirements
- Python `3.12+` (local dev tested on `3.14.5`, Docker image uses `python:3.12-slim`)
- `pip`
- Docker & Docker Compose v2 (`postgres:16-alpine`)

## 3. Local Setup
```bash
cp .env.example .env
docker compose --profile postgres up -d
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 0.0.0.0:8000
```

## 4. Environment Variables
| Name | Purpose | Scope | Visibility | Required |
| --- | --- | --- | --- | --- |
| `DJANGO_SECRET_KEY` | Django cryptographic signing key | Backend | Secret | Yes |
| `DJANGO_DEBUG` | Enable debug mode (`False` in prod) | Backend | Public | No (default `False`) |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated allowed hostnames | Backend | Public | Yes (in prod) |
| `PORT` | HTTP listen port | Backend | Public | Yes (default `8000`) |
| `DATABASE_URL` | PostgreSQL 16 connection URI | Backend | Secret | Yes |
| `POSTGRES_DB` | Local Compose DB name | Local Docker | Public | Local only |
| `POSTGRES_USER` | Local Compose DB user | Local Docker | Public | Local only |
| `POSTGRES_PASSWORD` | Local Compose DB password | Local Docker | Secret | Local only |
| `FRONTEND_URL` | Allowed CORS origin(s) for frontend | Backend | Public | Yes |
| `JWT_SECRET_KEY` | HMAC secret for JWT access/refresh tokens | Backend | Secret | Yes |
| `JWT_ACCESS_TOKEN_LIFETIME_MINUTES` | Access token TTL in minutes | Backend | Public | No (default `60`) |
| `JWT_REFRESH_TOKEN_LIFETIME_DAYS` | Refresh token TTL in days | Backend | Public | No (default `7`) |
| `CREDENTIAL_ENCRYPTION_KEY` | 32-byte URL-safe base64 Fernet key | Backend | Secret | Yes |
| `WHATSAPP_VERIFY_TOKEN` | Meta webhook GET verification token | Backend | Secret | Yes (for WA) |
| `WHATSAPP_APP_SECRET` | Meta App Secret for `X-Hub-Signature-256` | Backend | Secret | Yes (for WA) |
| `GMAIL_WEBHOOK_SECRET` | Shared secret for Gmail webhook push | Backend | Secret | Yes (for Gmail) |

## 5. Database
- **Provider**: PostgreSQL 16 (Render Managed PostgreSQL in prod; `postgres:16-alpine` locally)
- **Local Setup**: `docker compose --profile postgres up -d`
- **Migration Command (idempotent)**: `python manage.py migrate` (run twice to verify idempotency)
- **Reset Local Volume**: `docker compose down -v`

## 6. Build and Test Commands
- **Run Backend Tests**: `cd backend && DJANGO_DEBUG=True python manage.py test`
- **Check Migrations**: `cd backend && python manage.py makemigrations --check --dry-run`
- **Docker Build**: `docker compose --profile fullstack build`

## 7. Deployment
- **Backend Platform**: Render (Docker Web Service)
- **Root Directory**: `backend`
- **Dockerfile**: `backend/Dockerfile`
- **Start Command**: `python manage.py migrate --noinput && gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 2`
- **Health Check Path**: `/health` (returns HTTP `200` with DB ping)
- **Frontend Platform**: Vercel (to be integrated by WS-INT)

## 8. External Services
- **Meta WhatsApp Business Cloud API**: Webhook verification (`GET /api/webhooks/whatsapp`) and inbound message events (`POST /api/webhooks/whatsapp`). Requires Meta App, WABA, test number, and `WHATSAPP_VERIFY_TOKEN` / `WHATSAPP_APP_SECRET`.
- **Gmail / Google OAuth**: Inbound email push/webhook (`POST /api/webhooks/gmail`) and user OAuth credentials. Requires Google Cloud OAuth client & callback URLs.
- **LLM API (Planned — WS-INT)**: Hosted LLM adapter for 3-option Accept/Reject/Neutral reply drafting.

## 9. Troubleshooting
- **`Missing env vars: ...` on startup**: Ensure `.env` exists and all required variables are populated (or `DJANGO_DEBUG=True` for local dev).
- **Database connection refused**: Verify `docker compose --profile postgres up -d` is running and healthy (`docker compose ps`). Inside containers, `DATABASE_URL` must use host `postgres:5432`, never `localhost`.
- **WhatsApp webhook 403**: Confirm `WHATSAPP_APP_SECRET` matches Meta App Secret and `X-Hub-Signature-256` header is forwarded unmodified.
