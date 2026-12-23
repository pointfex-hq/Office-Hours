# Office Hours — Personal AI Work Clone (WhatsApp & Gmail Automation)

Built by **Team Argon** following the Office Hours SRS (v2.0) and Pointfex Rule Book v2.0.

## Stack
- **Backend Core**: Python 3.12+ / Django 5.1 + Django REST Framework
- **Authentication**: JWT Session Tokens (`PyJWT`) + `bcrypt` password hashing
- **Database**: PostgreSQL 16 (via `DATABASE_URL` / Docker Compose)
- **Credential Security**: Fernet symmetric encryption (`cryptography`)
- **Webhooks & MVP Runner**: WhatsApp Business Cloud API (`X-Hub-Signature-256`) & Gmail intake with deduplication, bounce/list suppression, and 24-hour WhatsApp service window enforcement

## Prerequisites
- Python 3.12+
- Docker & Docker Compose v2

## Local Setup (Fresh Clone)

1. **Create your local environment file:**
   ```bash
   cp .env.example .env
   ```
   Update `.env` with local development secrets (never commit `.env`).

2. **Start PostgreSQL 16 via Docker Compose:**
   ```bash
   docker compose --profile postgres up -d
   ```

3. **Install backend dependencies & run idempotent migrations:**
   ```bash
   cd backend
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   python manage.py migrate
   python manage.py migrate
   ```

4. **Start the backend server (binds to `0.0.0.0:$PORT`):**
   ```bash
   python manage.py runserver 0.0.0.0:8000
   ```
   Verify readiness at `GET http://localhost:8000/health` (returns HTTP `200`).

5. **Run the full-stack backend container (optional parity check):**
   ```bash
   docker compose --profile fullstack up --build -d
   ```

## Running Tests
```bash
cd backend
DJANGO_DEBUG=True .venv/bin/python manage.py test
```
