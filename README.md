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

Team Argon's one-instructor pilot will support reviewed and delegated replies through Gmail and WhatsApp Business. This foundation provides Django 5.2 LTS on Python 3.12, Gunicorn, WhiteNoise, PostgreSQL 16 and a database readiness endpoint. The instructor portal includes a local simulation with fictional messages. Live channel delivery and hosted model integration are pending.

## Fresh clone

Use Docker with Compose v2 and PowerShell 7. Run these commands from the application root containing this README. Docker supplies Python and pip. Allow local image downloads only within the project's zero-spend budget.

1. On a new checkout, copy the template once with `Copy-Item .env.example .env`. Keep any existing local configuration. In your private local copy, replace the signing-key and database-password placeholders with separate local-only random values. Use a URL-safe database password and match it in both database fields. The container connects to the service named `postgres`.
2. For a new checkout, create a database-only runtime file from those local settings. Keep both files private. If a database-only file already exists, check it for consistency before proceeding.

```powershell
Get-Content .env | Where-Object { $_ -match '^POSTGRES_' } | Set-Content .env.postgres -Encoding utf8NoBOM
docker compose --profile postgres up -d --wait
docker compose --profile postgres --profile fullstack build backend
docker compose --profile postgres --profile fullstack run --rm backend python manage.py migrate --noinput
docker compose --profile postgres --profile fullstack up -d --wait backend
```

3. Open `http://127.0.0.1:<PORT>/health` using the port in your local configuration. Expect HTTP 200 and a ready status. A database outage returns HTTP 503. The root path opens the instructor sign-in.

Use `docker compose --profile postgres --profile fullstack down` to stop the services and preserve the named database volume.

See [DEPLOY.md](DEPLOY.md) for the complete verification sequence, environment contract and operations notes. Use one feature branch from current `dev` per task. PRs target `dev` for CI and Team Lead review. Production promotion belongs to the PM or DevOps.

## Run the instructor demo

Create a local sign-in after migrating the disposable demo database. Choose a
password at the prompt.

```powershell
docker compose --profile postgres --profile fullstack run --rm backend python manage.py createsuperuser --username instructor-demo
docker compose --profile postgres --profile fullstack run --rm backend python manage.py seed_demo instructor-demo
```

Open the root URL at the local port from `.env` and sign in as
`instructor-demo`. The seed adds two routine drafts and two held requests.

1. Open the Gmail draft and inspect its published PDF evidence. Save an edit,
   choose **Approve saved draft**, then choose **Simulate delivery**.
2. Compare the shorter WhatsApp draft. In **Try a student question**, choose
   WhatsApp, enter `W-01` and ask “What file format? Can I submit late?”
   Check that the portal holds the whole message.
3. Publish a new format rule for DOCX and add “What is the report format?”
   from `G-01` in Gmail. Inspect the DOCX draft and its new source version.
4. Queue that draft and pause Gmail. Check that its reservation is cancelled
   while WhatsApp stays available. Use **Take over** on a held conversation.

The simulation uses local course rules and sample messages. Provider delivery,
OAuth, webhook verification, n8n, hosted model calls and live acceptance remain
subject to the [SRS](docs/requirements/SRS.md) and [WBS](docs/planning/WBS.md).
