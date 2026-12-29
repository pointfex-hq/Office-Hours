# Office Hours

Team Argon is building a private assistant for one instructor and one course. It drafts answers to Gmail and WhatsApp Business questions using approved course material. The instructor controls what may be sent and can pause either channel.

**Start here** · [MVP issues](https://github.com/pointfex-hq/Office-Hours/milestone/1) · [Work breakdown](docs/planning/WBS.md) · [Schedule](docs/planning/Gantt.md) · [Contribution guide](CONTRIBUTING.md)

## First handoffs

[Kickoff and intake](https://github.com/pointfex-hq/Office-Hours/issues/1) are complete. The [backend foundation](https://github.com/pointfex-hq/Office-Hours/issues/9) includes a database readiness probe. Live integrations remain pending.

| Lead | First work | Handoff |
| --- | --- | --- |
| Shahariar | [A3 · Delegation](https://github.com/pointfex-hq/Office-Hours/issues/2) | Record permitted scope privately. Share redacted decisions before A11–A13. Own Gmail normalization after A9, A13 and the Day 2 checkpoint. |
| Rahid | [A4–A6 · Foundation](https://github.com/pointfex-hq/Office-Hours/issues/9) | Verify access, document local setup and prove migrations, health and CI. Agree on the intake schema with Alvi and Hafizur. |
| Alvi | [A7/A9 · Gmail](https://github.com/pointfex-hq/Office-Hours/issues/13) and [A8/A10 · WhatsApp](https://github.com/pointfex-hq/Office-Hours/issues/14) | Track sandbox access and authorized channel evidence separately. Hand Gmail to Shahariar after Day 2. |
| Hafizur | [A11 · Course evidence](https://github.com/pointfex-hq/Office-Hours/issues/19) and [A13 · Fixtures](https://github.com/pointfex-hq/Office-Hours/issues/20) | After A3, prepare approved sources and agree on synthetic payloads with Rahid and Alvi. |
| Abed | [A13 · Review cards](https://github.com/pointfex-hq/Office-Hours/issues/20) | Use the agreed fixture states for both channels after Hafizur’s payload handoff. D2 needs D1. |

## Shared references

- [Requirements and acceptance tests](docs/requirements/SRS.md)
- [System flow](docs/architecture/system-architecture.md) and [proposed message contracts](docs/architecture/api-contracts.md)
- [Kickoff and demonstration plan](docs/management/kickoff.md), [service inventory](docs/management/service-inventory.md) and [project decisions](docs/management/project-decisions.md)

Use fictional examples for parallel design. Keep all live credentials, contact lists, private correspondence, instructor records and evaluation keys outside this public repository.

Team Argon's one-instructor pilot supports reviewed and autopilot replies through Gmail and WhatsApp Business. Full-stack integration v2 delivers the complete application in one Django service (5.2 LTS on Python 3.12, Gunicorn, WhiteNoise, PostgreSQL 16):

- **Portal frontend** — React 19 and shadcn/ui components, built with Vite and served from the Django image; landing, JWT-backed authentication, package selection, connection onboarding, an owner dashboard with per-channel mode and pause controls, a 3-option AI review queue, and AI behavior settings.
- **Messaging platform** — WhatsApp and Gmail webhooks with signature verification, authenticated intake with once-only persistence, per-channel delegation, revision-bound approvals, one durable reservation per message and a pre-dispatch recheck with recovery.
- **Per-owner connections** — each signed-in account saves and tests its own Gmail or WhatsApp credentials; Gmail bootstraps 40 recent inbox messages and checks Gmail History on a configurable 15-second to 5-minute interval per connection.
- **Review controls** — Gmail replies can optionally include the original To/Cc recipients, and review drafts can be rephrased by tone and target length before approval.
- **AI drafting engine** — structured accept/reject/neutral options with extracted variables and reasoning, from OpenAI, Gemini, Groq or OpenRouter, with a deterministic fallback so local runs and tests never need API keys.
- **Deployment** — Dokploy-ready Docker image, operations runbook and release checklist in [DEPLOY.md](DEPLOY.md). Supabase Postgres is the requested hosted PostgreSQL provider; DevOps project provisioning and cost approval remain pending.

## Fresh clone

Use Docker with Compose v2, Node.js 24/npm and PowerShell 7. Run these commands from the application root containing this README. Docker supplies Python and pip and builds the frontend in a Node stage. Allow local image downloads only within the project's zero-spend budget.

1. On a new checkout, copy the template once with `Copy-Item .env.example .env`. Keep any existing local configuration. In your private local copy, replace the signing-key and database-password placeholders with separate local-only random values. Use a URL-safe database password and match it in both database fields. The container connects to the service named `postgres`.
2. For a new checkout, create a database-only runtime file from those local settings. Keep both files private. If a database-only file already exists, check it for consistency before proceeding.

```powershell
Push-Location office-hours
npm ci
npm run build
Pop-Location
Get-Content .env | Where-Object { $_ -match '^POSTGRES_' } | Set-Content .env.postgres -Encoding utf8NoBOM
docker compose --profile postgres up -d --wait
docker compose --profile postgres --profile fullstack build backend
docker compose --profile postgres --profile fullstack run --rm backend python manage.py migrate --noinput
docker compose --profile postgres --profile fullstack up -d --wait backend
```

3. Open `http://127.0.0.1:<PORT>/health` using the port in your local configuration. Expect HTTP 200 and a ready status. A database outage returns HTTP 503. The root path opens the marketing site; the portal lives at `/login`, `/register`, `/packages`, `/onboarding` and `/dashboard/*`. Integration intake accepts `POST /api/intake/inbound` with a per-account bearer token; webhooks live at `/api/webhooks/whatsapp` and `/api/webhooks/gmail`; review and dispatch endpoints require the instructor to be signed in. Endpoint contracts live in [docs/architecture/api-contracts.md](docs/architecture/api-contracts.md).
4. Run the test suite before opening a PR. From the host with a Python 3.12 environment and `requirements.txt` installed, use `python manage.py test`, or run it in Compose with `docker compose --profile postgres --profile fullstack run --rm backend python manage.py test`. `python scripts/test_webhooks.py` runs the webhook and dispatch suites specifically and prints a redacted summary. The suite proves the schema uniqueness rules, authenticated intake and replay behavior, webhook signatures and the 24-hour window, AI 3-option drafting, JWT/bcrypt auth, delegation defaults, revision-bound approvals, atomic reservations and dispatch recovery on both channels.

Use `docker compose --profile postgres --profile fullstack down` to stop the services and preserve the named database volume.

See [DEPLOY.md](DEPLOY.md) for the complete verification sequence, environment contract and operations notes. Use one feature branch from current `dev` per task. PRs target `dev` for CI and Team Lead review. Production promotion belongs to the PM or DevOps.

## Run the integrated demo

Use a disposable local database and run the migrations in the setup above. Create a
local account and seed fictional course material and two messages per channel.

```powershell
docker compose --profile postgres --profile fullstack run --rm backend python manage.py createsuperuser --username instructor-demo
docker compose --profile postgres --profile fullstack run --rm backend python manage.py seed_demo instructor-demo
```

Open the root URL and sign in. Approve each supported draft and select **Simulate
delivery**. Inspect the held extension requests, publish a DOCX rule and send a
new fictional format question, then pause one channel to show it blocks dispatch.
The demo uses the messaging backend’s revision, reservation and delivery records.
WhatsApp practice messages take the same normalization and persistence path as
provider events. The simulation uses a recording transport by default and can
exercise the n8n HTTP adapter against a local stub.

Use a fresh database when switching from the earlier review-only branch. This
branch uses the shared messaging schema and a separate course section migration.
It has no automatic conversion for data seeded by that separate prototype.
