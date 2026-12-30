# Pilot decisions · 19 December 2026

- **Scope.** One course, one instructor, Gmail and WhatsApp Business. Text entry only. Hold attachments. Default to review with empty allowlists pending instructor decisions.
- **Runtime.** Plan Python 3.12 and Django 5.2 with server-rendered templates, Gunicorn and WhiteNoise on one Render web service. No separate frontend deployment. PostgreSQL 16 via Compose locally and Neon with SSL for hosting. Use full-text retrieval over published versions.
- **Transport.** n8n Community runs on existing equipment with persistent SQLite. Use restricted HTTPS routing for demos. Keep the editor private. Track host availability and provider access as risks.
- **Drafting.** Proposed Groq model `openai/gpt-oss-20b`, subject to confirmed availability and data terms. Hold on quota exhaustion. No additional spend or paid fallback without PM approval.
- **Readiness.** A4–A6 own the actual setup and deployment guide. Once present, DEPLOY.md governs implemented configuration. Escalate discrepancies before changing stack choices. Controlled acceptance evidence is required before any release.
- **Pending requested change (29 Dec 2026).** The team requested Supabase Postgres and a React frontend using shadcn/ui. Supabase provisioning/free-tier approval and the frontend migration are not yet release-approved; reconcile the missing `OFFICE-HOURS-INTAKE.md`, update the intake record, and obtain DevOps/PM confirmation before deployment.
