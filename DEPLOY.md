# Office Hours deployment guide

This guide is authoritative for implemented configuration. A4–A6 established
the baseline (issue #9), B1–B2 added the inbound data service (issue #10),
E1–E2 and E7–E8/E15/F5 added the dispatch authorization service (issue #11),
and F10/F12 document deployment and recovery (issue #12). Full-stack
integration v2 adds the owner portal frontend, JWT/bcrypt authentication,
packages and subscriptions, the AI 3-option drafting engine, the Gmail
webhook and the provider send adapters. The project budget is zero additional
service charges. PM approval is required before incurring costs.

> Note for reconciliation: the original target was Render. The team has moved
> deployment to **Dokploy**; this document follows Dokploy. Infrastructure
> ownership stays with DevOps.

## 1. Project overview

One Django service serves the entire application: the React + shadcn/ui portal
frontend (landing, authentication, packages, onboarding, dashboard, review
queue, settings), the JSON APIs behind it, and provider webhooks. Django
continues to own authentication, authorization, business logic and persistence.
`GET /health` reports readiness with a PostgreSQL probe. The platform
provides:

- **Authentication** — bcrypt password hashing, JWT access + refresh sessions,
  browser sessions for server-rendered pages, and strict guards on every
  dashboard, credential, AI config and send endpoint.
- **Inbound data service** — authenticated intake that persists each provider
  message exactly once per channel, account and provider message ID, plus
  WhatsApp and Gmail webhook endpoints with signature verification.
- **AI drafting** — three structured reply options per message (accept, reject,
  neutral) with extracted variables and a recommended option, from OpenAI,
  Gemini, Groq or OpenRouter — with a deterministic fallback when no key is set.
- **Dispatch authorization service** — per-channel delegation (Review or
  Autopilot), one durable reservation per inbound message, a state recheck
  immediately before dispatch, WhatsApp 24-hour window enforcement and
  reconciliation for uncertain outcomes.
- **Onboarding compiler** — saves valid credentials encrypted and returns a
  profile-specific automation script (webhook URL, events, dispatch profile).
- **Gmail polling** — fetches the latest 40 inbox messages for each newly
  connected mailbox, then uses Gmail History IDs for incremental updates every
  15 seconds by default. Owners can set each Gmail connection to 15, 30, 60,
  120 or 300 seconds; new accounts are picked up on the next poll.
- **Review controls** — Gmail Reply all is opt-in per reviewed send. In the
  review inbox, instructors can rephrase a draft in a selected tone and target
  length; generated text remains a draft until the instructor approves it.

Vite builds the React frontend into Django's static directory; WhiteNoise
serves it from the same image. Node is needed for the build stage only; there
is no separate frontend deployment. n8n owns the Gmail and
WhatsApp workflows and their provider credentials when used; the provider
adapters can also submit directly with `DRY_RUN=false`.

## 2. Requirements

- Docker with Compose v2 supporting profiles and `up --wait` (local and CI).
- The backend image uses Python 3.12 slim and pip; PostgreSQL uses the pinned
  16 Alpine image. `requirements.txt` pins Django 5.2 LTS, psycopg 3,
  dj-database-url 3, WhiteNoise 6 and Gunicorn 23.
- The frontend uses Node.js 24, npm, React 19, Vite 8, Tailwind CSS 4 and
  shadcn/ui components. `npm ci && npm run build` creates assets under
  `office_hours/static/build`; Docker builds them in a Node stage.
- Local instructions use PowerShell 7. Any POSIX shell works with the same
  commands.
- Hosted target: one Dokploy web service and a managed PostgreSQL (Supabase
  Postgres requested, with SSL). A separately provisioned persistent n8n instance is
  required for live channel traffic.

## 3. Local setup

From a fresh clone, enter the directory containing `docker-compose.yml`.
Follow [the local configuration steps](README.md#fresh-clone) to prepare `.env`
and `.env.postgres` privately. Keep the database file restricted to
`POSTGRES_` entries. Both files are ignored by git and excluded from the
Docker build context.

```powershell
docker compose --profile postgres up -d --wait
docker compose --profile postgres --profile fullstack build backend
docker compose --profile postgres --profile fullstack run --rm backend python manage.py migrate --noinput
docker compose --profile postgres --profile fullstack up -d --wait backend
```

For frontend changes, run `npm ci`, `npm run build` and `npm run lint` from
`office-hours`. The integrated Django image includes compiled assets
automatically.

The database-only profile supports native development through `localhost`
and the published database port. A native process must receive its own
environment with a host-accessible `DATABASE_URL`. The containerized backend
uses the Compose service hostname (`postgres`) and the internal database
port. The local health probe requires the loopback address in
`ALLOWED_HOSTS`. Inside a container, connect to the database using the
service name — never `localhost`.

## 4. Environment variables

These are server-side settings; there are no browser-exposed variables in
this release. Compose reads `.env` for interpolation and supplies the backend
runtime environment. DevOps supplies deployed settings separately. No values
are recorded here.

| Name | Purpose | Frontend / backend | Sensitivity | Required |
| --- | --- | --- | --- | --- |
| DJANGO_SECRET_KEY | Django signing | Backend | Secret | Yes |
| DATABASE_URL | PostgreSQL connection, including SSL settings | Backend | Secret | Yes |
| ALLOWED_HOSTS | Permitted hostnames, comma-separated | Backend | Public | Yes |
| DEBUG | Debug mode, disabled by default | Backend | Public | Optional |
| CSRF_TRUSTED_ORIGINS | Additional trusted browser origins | Backend | Public | Optional |
| PORT | Gunicorn binding and local HTTP probe | Backend | Public | Yes for server |
| AUTO_MIGRATE | Apply migrations and optional admin-account bootstrap at container start | Backend | Public | Optional |
| ADMIN_1_EMAIL | First optional boot-provisioned administrator | Backend | Internal | Optional |
| ADMIN_1_PASSWORD | First administrator password, only used with AUTO_MIGRATE | Backend | Secret | Optional |
| ADMIN_2_EMAIL | Second optional boot-provisioned administrator | Backend | Internal | Optional |
| ADMIN_2_PASSWORD | Second administrator password, only used with AUTO_MIGRATE | Backend | Secret | Optional |
| AUTO_POLL | Start a worker that syncs all connected owners' Gmail accounts; keep one app replica | Backend | Public | Yes for automatic Gmail sync |
| POLL_INTERVAL | Maximum worker sleep interval in seconds; worker wakes at least as often as the shortest Gmail connection schedule (default 15) | Backend | Public | Optional |
| OFFICE_HOURS_DEMO_DISPATCH_URL | Loopback HTTP stub for fictional portal dispatch | Backend | Internal | Optional, local demo only |
| N8N_DISPATCH_URL | n8n dispatch workflow endpoint for replies | Backend | Public | Optional at startup, required for live sends |
| N8N_DISPATCH_TOKEN | Bearer token authenticating Django to n8n | Backend | Secret | Optional at startup, required for live sends |
| WHATSAPP_APP_SECRET | Legacy shared fallback for root WhatsApp webhook; prefer each owner's per-connection secret | Backend | Secret | Optional |
| WHATSAPP_VERIFY_TOKEN | Legacy shared fallback for root WhatsApp challenge; prefer each owner's per-connection token | Backend | Secret | Optional |
| GMAIL_WEBHOOK_SECRET | Shared secret for the Gmail Pub/Sub push endpoint | Backend | Secret | Optional at startup, required for Gmail pushes |
| JWT_SECRET | JWT access/refresh signing (falls back to DJANGO_SECRET_KEY) | Backend | Secret | Optional |
| CREDENTIALS_ENCRYPTION_KEY | Fernet key encrypting provider secrets at rest | Backend | Secret | Required in production |
| REQUIRE_CREDENTIALS_ENCRYPTION_KEY | Fail startup when the explicit Fernet key is missing | Backend | Public | Set true in production |
| DRY_RUN | Simulate outbound provider sends while true | Backend | Public | Optional (default true) |
| PUBLIC_BASE_URL | Public origin used to compile webhook callback URLs | Backend | Public | Yes for onboarding |
| AI_PROVIDER | Drafting provider: openai, gemini, groq or openrouter | Backend | Public | Optional |
| AI_MODEL | Model ID override for the selected provider | Backend | Public | Optional |
| OPENAI_API_KEY | OpenAI drafting key | Backend | Secret | Optional |
| GEMINI_API_KEY | Gemini drafting key | Backend | Secret | Optional |
| GROQ_API_KEY | Groq drafting key | Backend | Secret | Optional |
| OPENROUTER_API_KEY | OpenRouter drafting key | Backend | Secret | Optional |
| AI_API_KEY | Generic adapter fallback key when no provider-specific key is set | Backend | Secret | Optional |
| POSTGRES_USER | Local database bootstrap role | Backend (local only) | Internal | Local only |
| POSTGRES_DB | Local database name | Backend (local only) | Internal | Local only |
| POSTGRES_PASSWORD | Local database bootstrap password | Backend (local only) | Secret | Local only |
| POSTGRES_PORT | Compose loopback port mapping | Backend (local only) | Public | Local only |

Django checks required configuration before serving and reports missing
names only (never values). Gunicorn requires `PORT` at startup. Without
`N8N_DISPATCH_URL`, dispatch submits through the provider adapters; with
`DRY_RUN=true` (the default) those submissions are recorded with synthetic
provider IDs and nothing leaves the machine. Unknown outcomes after a lost
acknowledgment are frozen until reconciled, never retried blindly.

Each signed-in owner enters their own Gmail or WhatsApp credentials in the
Connections page. Credentials are encrypted per channel account and never
returned to the browser. Integration intake tokens are generated per channel
account and stored only as one-way digests
(`messaging.models.ChannelAccount.issue_integration_token`).

## 5. Database

Local PostgreSQL data persists in the named volume `pg_data`. The requested
hosted provider is Supabase Postgres, connected by Django through the existing
`DATABASE_URL` setting with SSL required. Use a Supabase PostgreSQL connection
string (not a Supabase API key); no Supabase client or browser credentials are
needed. Provisioning and free-tier/cost approval remain with DevOps and the PM.
Schema lives in Django migrations: Django's bundled apps plus
`messaging.0001_initial` through `messaging.0004_connection_polling_and_reply_all`
(connections, per-connection Gmail poll schedules, contacts, conversations,
inbound messages, draft revisions, review actions, reservations, Reply all
preference and audit events).

**Migration command:** `python manage.py migrate --noinput`

Migration order for every release:

1. Apply migrations against the intended database before serving dependent
   code (`migrate --noinput`). The command is idempotent and safe to run
   twice; the second run reports "No migrations to apply".
2. Deploy the application that matches those migrations.
3. Verify with `python manage.py migrate --check` and `GET /health`.

Rules: additive-first changes, never edit a migration that has been applied
elsewhere, and flag destructive changes for DevOps and PM approval. Use a
fresh isolated Compose project with an empty volume for release verification.
Django tests require a local role able to create a test database.

Data records enforce: one provider message per channel/account/provider ID,
contacts scoped to channel accounts, one conversation per account thread, one
reservation per inbound message. Planned retention (30 days message bodies
and drafts, 90 days redacted audit events) is owned by WBS 1.5.6 and is not
yet enforced.

## 6. Build and verification

Use the local build from section 3. Run this sequence on an isolated test
database:

```powershell
Push-Location office-hours
npm ci
npm run build
npm run lint
Pop-Location
docker compose --profile postgres --profile fullstack run --rm backend python manage.py check
docker compose --profile postgres --profile fullstack run --rm backend python manage.py makemigrations --check --dry-run
docker compose --profile postgres --profile fullstack run --rm backend python manage.py migrate --noinput
docker compose --profile postgres --profile fullstack run --rm backend python manage.py migrate --noinput
docker compose --profile postgres --profile fullstack run --rm backend python manage.py migrate --check
docker compose --profile postgres --profile fullstack run --rm backend python manage.py test
docker compose --profile postgres --profile fullstack up -d --wait backend
docker compose --profile postgres --profile fullstack ps
```

Confirm both services report healthy and the backend probe returns HTTP 200
from `/health`. The test suite covers the schema uniqueness rules, authenticated
intake and replay, per-channel delegation, revision-bound approvals, atomic
reservations including concurrent claims, the pre-dispatch recheck, dispatch
races, restart recovery and the AT-06 recovery round on both channels. The
Linux workflow repeats this sequence with disposable resources on PRs to
`dev` or `main`.

## 7. Deployment (Dokploy)

Target: one Dokploy application service built from this repository's root
`Dockerfile`, plus a managed or compose-provisioned PostgreSQL 16 database.
The image starts `gunicorn office_hours.wsgi:application --bind 0.0.0.0:$PORT`
and serves the portal frontend, the JSON APIs and the provider webhooks from
one origin.

### 7.1 Dokploy service settings

| Setting | Value |
| --- | --- |
| Source | Git repository `pointfex-hq/Office-Hours`, branch `dev` or the approved release tag |
| Build pack | Dockerfile (root of the repository) |
| Dockerfile path | `./Dockerfile` |
| Port | `$PORT` (default 8000), internal port 8000 |
| Health check path | `/health` |
| Environment | All variables from section 4, set in Dokploy (never in the image) |
| Volumes | None required on the app; PostgreSQL keeps its managed storage |
| Restart policy | `unless-stopped` |

Steps:

1. Create a Dokploy project and add an **App → Dockerfile** service for the
   repository. Set the branch to the tested `dev` commit or a release tag.
2. Provision the approved Supabase PostgreSQL project and a dedicated database
   role. Keep its connection string in Dokploy secrets. Do not enable
   Supabase Auth or expose any database credential to the browser.
3. Enter the server variables from section 4 in the service environment.
   Generate `DJANGO_SECRET_KEY`, `JWT_SECRET`, and
   `CREDENTIALS_ENCRYPTION_KEY` with independent random values. Owners enter
   their individual Gmail and WhatsApp credentials after signing in.
4. Set `ALLOWED_HOSTS=office.pointfex.com`,
   `CSRF_TRUSTED_ORIGINS=https://office.pointfex.com`, and
   `PUBLIC_BASE_URL=https://office.pointfex.com`.
5. Bind the approved production hostname in Dokploy and confirm its `/health`
    endpoint returns 200. Set `AUTO_POLL=true` and `POLL_INTERVAL=15` (worker
    sweep cadence); owners can choose a Gmail connection interval from 15
    seconds to 5 minutes in the portal. Keep one application replica while
    this in-container poller is enabled.
6. Run the migration step from section 5 **before** serving traffic:
   `python manage.py migrate --noinput` in a one-off container or terminal
   against the production database. The image does not migrate automatically.
7. Register the provider webhooks (section 7.2) and verify with
   `python scripts/test_webhooks.py` in a staging deployment before the
   pilot.

### 7.2 Provider webhook callback URLs

| Provider | Callback URL to register | Verification |
| --- | --- | --- |
| Meta WhatsApp Cloud | `https://office.pointfex.com/api/webhooks/whatsapp/<phone_number_id>` | Per-connection GET verify token and POST app secret; POST verified via `X-Hub-Signature-256` |
| Gmail Pub/Sub push | `https://office.pointfex.com/api/webhooks/gmail` | Shared secret header `X-Webhook-Secret` matched against `GMAIL_WEBHOOK_SECRET` |
| Gmail polled/synced mail | `https://office.pointfex.com/api/webhooks/gmail/sync` | Integration bearer token per channel connection |
| n8n dispatch (optional) | `N8N_DISPATCH_URL` points at the workflow | `N8N_DISPATCH_TOKEN` bearer |

The onboarding wizard in the portal displays these URLs with one-click copy.

### 7.3 Rollback and recovery

Follow the operations runbook in section 10: pause channels, reconcile pending
attempts, redeploy the previous image (schema is additive-first), then verify
`/health` and `migrate --check`. Never reverse-apply migrations on
production data.

## 8. External services

| Service | Purpose | Status |
| --- | --- | --- |
| PostgreSQL (Supabase requested) | Durable state, evidence and reservations | Local Compose baseline ready; hosted provisioning and project/cost approval with DevOps |
| n8n Community (persistent) | Optional dispatch workflows | Endpoint contract in `docs/architecture/api-contracts.md`; set `N8N_DISPATCH_URL` and `N8N_DISPATCH_TOKEN` when provisioned. Dispatch payloads include the approved Gmail Reply all flag and preserved To/Cc recipients. |
| Gmail API and OAuth | Threaded one-to-one replies | Integration owner: Alvi, then Shahariar after Day 2 |
| WhatsApp Business Cloud | One-to-one chat replies within the service window | Integration owner: Alvi |
| Groq (proposed `openai/gpt-oss-20b`) | Drafting behind a Python adapter | Hafizur; confirm availability, data terms and quota |
| ngrok (development) | Restricted HTTPS callbacks for demos | Alvi; keep the n8n editor private |

Confirm free allowances, webhook ownership and data terms before integration.
Hold work on quota exhaustion; paid fallback requires prior PM approval. Add
each integration's actual settings to `.env.example` and this guide when
implemented. Never commit credentials, callback secrets, contact lists or raw
message content.

## 9. Troubleshooting

- **Missing variable or placeholder** — check the named fields in the private
  runtime files. Startup reports missing names only. Keep values out of
  tickets and screenshots.
- **Unhealthy database** — inspect the Compose service state, local port
  conflicts and whether the initial volume used matching database settings.
  Preserve existing data while diagnosing.
- **HTTP 400** — check the request hostname against `ALLOWED_HOSTS`. For the
  local probe, allow the loopback address.
- **HTTP 503** — check connectivity from the backend, the database service
  hostname (`postgres` in Compose) and the SSL mode on hosted connections.
- **Intake returns 401** — the workflow token does not match the channel
  account digest. Reissue the token with
  `ChannelAccount.set_integration_token(...)`; never log the raw token.
- **Intake returns 409** — the channel account is disconnected; reconnect it
  before intake resumes. A replayed message returns HTTP 200 with the
  existing `inbound_id` and `replayed: true`; that is expected, not an error.
- **Dispatch held** — read `OutboundReservation.hold_reason` and the
  `dispatch.hold` audit event. Holds include `paused`, `disconnected`,
  `outside_service_window`, `new_inbound`, `manual_response`,
  `evidence_superseded`, `stale_approval`, `policy_changed` and allowlist
  reasons. Re-review the draft to rebind the reservation.
- **Gmail replies omit other recipients** — Reply all is opt-in in Review
  mode. If `N8N_DISPATCH_URL` is configured, update that workflow to honor the
  `reply_all` and `reply_all_recipients` fields in the dispatch payload.
- **Gmail arrives later than the selected interval** — confirm `AUTO_POLL`
  is enabled and the connection is tested/connected. `POLL_INTERVAL` is the
  worker's maximum sleep interval; it wakes faster when a connection has a
  shorter schedule. The in-container worker requires one app replica.
- **Rephrase is unavailable** — confirm the configured AI provider/key is
  available in the backend runtime. Rephrase failures leave the existing
  review draft unchanged; never put AI provider keys in browser variables.
- **Dispatch stuck on `unknown`** — do not retry. Run the reconciliation
  procedure in the runbook below.
- **Missing CI checks** — verify the workflow is under the repository root and
  the PR targets `dev` or `main`. Record the first redacted error and
  reproduce it locally on the feature branch.

## 10. Operations runbook (F10)

**Escalation contact:** release coordination is owned by the PM
(Md. Shahariar Mahmud, `shahariarreign`); DevOps owns hosted resources,
production secrets and rollback authorization. The on-call integration owner
and unresolved-send reviewer are named in the operations handover record
(WBS 1.7.4). Never paste credentials into tickets; redact provider IDs in
shared evidence.

### 10.1 Pause sends

1. In the portal, set the affected channel to pause (or run the snippet
   below). Pausing one channel leaves the other available.
2. Queued reservations stay durable and are held at dispatch with reason
   `paused`; nothing is dropped.

```powershell
docker compose --profile postgres --profile fullstack run --rm backend python manage.py shell -c `
  "from messaging.models import ChannelAccount; from messaging.services import delegation; `
   [delegation.pause_channel(a, a.owner) for a in ChannelAccount.objects.filter(paused=False)]; print('paused')"
```

### 10.2 Reconcile pending attempts

1. List uncertain sends: reservations with `delivery='unknown'` (frozen after
   a lost acknowledgment) and `delivery='queued'` with a non-empty
   `hold_reason`.
2. For each `unknown` reservation, confirm the true outcome in the n8n
   execution log or provider dashboard (redact IDs when sharing).
3. Resolve with `POST /api/dispatch/reconcile/<reservation_id>` and body
   `{"outcome": "accepted" | "delivered" | "failed", "outbound_id": "..."}`,
   or via `manage.py shell` using
   `messaging.services.dispatch.reconcile(reservation, outcome=..., provider_id=..., actor=...)`.
4. Only a `failed` outcome becomes eligible for controlled retry. Never retry
   an `unknown` outcome blindly; at most one submission per inbound message is
   guaranteed by the reservation.

### 10.3 Compatible rollback

1. Record the current release: tested commit SHA, migration state
   (`python manage.py migrate --check`), and open hold reasons.
2. Pause both channels (10.1) and reconcile pending attempts (10.2) so no
   submission is in flight.
3. Redeploy the previous application build. Schema changes are
   additive-first, so the previous code runs against the newer schema; do
   **not** reverse-apply migrations on production data.
4. Verify `GET /health` returns 200 and `migrate --check` reports no missing
   migrations against the deployed code.
5. Rehearse this sequence on the staging deployment before the pilot and
   record the rehearsal evidence on issue #12.

### 10.4 Verify health

```powershell
curl.exe --fail --silent --show-error "https://<service-host>/health"
```

Expect HTTP 200 with `{"status": "ready"}`. A database outage returns 503
with `{"status": "unavailable"}` and no database details.

## 11. Release promotion checklist (F12)

Promotion of tested `dev` to `main` happens only for an approved release and
only by the PM or DevOps. On a hold decision, record the blocker instead.

1. **Approval** — PM go/hold decision per channel (WBS 1.7.3) with the tested
   commit SHA and redacted acceptance results attached to the release record.
2. **Migration** — run `python manage.py migrate --noinput` against the
   production database first, then deploy the matching build.
3. **Deployed build** — the running image serves the approved SHA;
   `GET /health` returns 200 and the database probe succeeds.
4. **Authorized channel settings** — each channel starts in review mode with
   empty allowlists; only the instructor's recorded permissions enable
   auto-send. Confirm pause state and connection status per channel.
5. **Records** — attach provider IDs with personal details removed, expected
   and actual results, dispatch counts and open issue IDs. A failed live round
   trip leaves that channel pending rather than enabled.

## Local simulation

Use the README demo instructions with disposable data. Keep OFFICE_HOURS_DEMO_DISPATCH_URL empty outside a local demo. With it blank the simulated portal dispatch uses an in-process recorder. The regular n8n adapter and Meta webhook settings are separate. Simulated channel accounts cannot use the live dispatch endpoint.
